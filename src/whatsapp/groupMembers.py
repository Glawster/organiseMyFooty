"""Collect current group membership through WhatsApp Web, without reading polls."""

from __future__ import annotations

import re
import json

from attendanceConfig import RuntimeConfig
from whatsapp.contactDirectory import WhatsAppContactDirectory
from whatsapp.contactStore import ContactStore
from whatsapp.selectors import DEFAULT_SELECTORS


class WhatsAppGroupMembers(WhatsAppContactDirectory):
    """Read the full participants panel and resolve each member's phone in place."""

    def membersCollect(self, page, groupName: str) -> list[tuple[str, str]]:
        self.membersGroupOpen(page, groupName)
        panel, expectedCount = self.membersOpen(page)
        selfMember = self.memberSelfRead(page)
        members: dict[str, tuple[str, str]] = {}
        stalled = 0
        # Virtualised lists require overlapping scrolls. Require an independently
        # displayed member count before publishing a replacement snapshot.
        for _ in range(500):
            rows = self.membersRows(panel)
            self.logger.value("visible member row candidates", rows.count())
            before = len(members)
            for index in range(rows.count()):
                row = rows.nth(index)
                if not row.is_visible():
                    continue
                data = row.evaluate(
                    """node => ({
                        text: node.innerText,
                        position: node.style.transform || '',
                        name: node.querySelector('span[title]')?.getAttribute('title') || '',
                        metadata: [node, ...node.querySelectorAll('[data-id], [href]')]
                            .map(el => [el.getAttribute('data-id'), el.getAttribute('href')]
                                .filter(Boolean).join(' ')).join(' ')
                    })"""
                )
                name = data.get("name", "").strip() or self.memberName(data["text"])
                if not name:
                    continue
                # Captured virtual rows expose a stable translateY position,
                # while their list-item-N test IDs are recycled on every scroll.
                # Position keeps distinct members sharing a display name apart.
                key = (
                    data.get("position", "").strip()
                    or data.get("metadata", "").strip()
                    or name
                )
                if key in members:
                    continue
                phone = self.memberPhone(f"{data['text']} {data['metadata']}")
                # Enumerate without opening profiles: doing so can reset the
                # virtual list mid-pass and skip the next participant.
                members[key] = (name, phone)
            moved = panel.evaluate(
                """panel => {
                    const targets = [panel, ...panel.querySelectorAll('*')]
                        .filter(el => el.scrollHeight > el.clientHeight + 5 &&
                            /(auto|scroll)/.test(getComputedStyle(el).overflowY));
                    const target = targets.sort((a,b) => b.clientHeight-a.clientHeight)[0];
                    if (!target) return false;
                    const before = target.scrollTop;
                    target.scrollTop += Math.max(100, target.clientHeight * 0.65);
                    return target.scrollTop > before;
                }"""
            )
            stalled = stalled + 1 if not moved and len(members) == before else 0
            if stalled >= (5 if not members else 2):
                break
            page.wait_for_timeout(400)
        else:
            raise RuntimeError(
                "Member list exceeded the scroll limit; snapshot preserved"
            )
        # The Search members modal can omit the signed-in account, while the
        # group-info participant section explicitly lists it as You. Include
        # that observed member once; never infer it from a one-person deficit.
        if selfMember is not None and not any(
            name.casefold() == "you" for name, _ in members.values()
        ):
            members["self:you"] = selfMember
        if len(members) != expectedCount:
            self.membersDiagnostics(panel)
            self.membersScanDiagnostics(list(members.values()))
            raise RuntimeError(
                f"Incomplete member list for {groupName}: captured {len(members)} "
                f"of {expectedCount}; previous snapshot preserved"
            )
        resolved = self.membersPhonesResolve(page, list(members.values()))
        self.dismissPanels(page)
        unresolved = sum(not phone for _, phone in resolved)
        self.logger.value("members with unresolved phone numbers", unresolved)
        if unresolved:
            self.membersScanDiagnostics(resolved)
            raise RuntimeError(
                f"Phone extraction incomplete for {groupName}: {unresolved} of "
                f"{len(resolved)} numbers unresolved; previous snapshot preserved"
            )
        return resolved

    def membersScanDiagnostics(self, members: list[tuple[str, str]]) -> None:
        """Retain partial enumeration for private comparison, never as a snapshot."""
        path = self.config.outputDir / "group-members-incomplete.json"
        try:
            path.write_text(
                json.dumps(members, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            self.logger.value("private incomplete enumeration", path)
        except OSError as exc:
            self.logger.warning("Unable to save incomplete enumeration: %s", exc)

    def membersPhonesResolve(
        self, page, members: list[tuple[str, str]]
    ) -> list[tuple[str, str]]:
        """Resolve missing numbers only after the complete list has been verified."""
        resolved = []
        for name, phone in members:
            if phone:
                resolved.append((name, phone))
                continue
            panel = page.locator('[role="dialog"][aria-label="Search members"]').last
            if not panel.is_visible():
                panel, _ = self.membersOpen(page)
            search = panel.locator('input[aria-label="Search contacts"]')
            if search.count() and search.is_visible():
                search.fill(name, timeout=self.config.timeoutMs)
                page.wait_for_timeout(400)
            # Small groups expose all members directly in group info, without
            # the Search members modal or its search input. Match in that list.
            # Exact names avoid opening a different member returned by a partial
            # match. Ambiguous names stay unresolved rather than borrowing phones.
            rows = self.membersRows(panel).filter(
                has=page.get_by_text(name, exact=True)
            )
            if rows.count() == 0 and name.casefold() == "you":
                rows = page.locator(
                    '[data-testid="group-info-participants-section"] '
                    '[data-testid^="list-item-"]:has(span[title="You"])'
                )
            if rows.count() == 1:
                phone = self.memberProfilePhone(page, panel, rows.first)
            if not phone:
                self.membersProfileDiagnostics(page)
            resolved.append((name, phone))
        return resolved

    def membersDiagnostics(self, panel) -> None:
        """Keep failed-panel evidence private under ignored generated output."""
        path = self.config.outputDir / "group-members-panel.html"
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(panel.evaluate("node => node.outerHTML"), encoding="utf-8")
            self.logger.value("private member panel diagnostic", path)
        except Exception as exc:
            self.logger.warning("Unable to save member panel diagnostic: %s", exc)

    def membersProfileDiagnostics(self, page) -> None:
        """Capture the first unresolved profile state per run for actual UI evidence."""
        if getattr(self, "_profileDiagnosticSaved", False):
            return
        path = self.config.outputDir / "group-members-profile.html"
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(page.content(), encoding="utf-8")
            self._profileDiagnosticSaved = True
            self.logger.value("private unresolved profile diagnostic", path)
        except Exception as exc:
            self.logger.warning("Unable to save member profile diagnostic: %s", exc)

    def membersPageDiagnostics(self, page) -> None:
        """Capture the rendered UI when opening or reading a panel fails."""
        path = self.config.outputDir / "group-members-open.html"
        try:
            # Panel lookup itself can fail, so it cannot be used as the capture
            # boundary. Keep full rendered evidence private in ignored output.
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(page.content(), encoding="utf-8")
            self.logger.value("private member opening diagnostic", path)
        except Exception as exc:
            self.logger.warning("Unable to save member opening diagnostic: %s", exc)

    def membersRows(self, panel):
        """Support semantic lists and WhatsApp's button-based participant rows."""
        # WhatsApp versions expose participant cells with different semantics.
        # Select a single row family, avoiding nested duplicate representations.
        for selector in (
            '[role="listitem"]:not(:has([data-testid="section-header"])), [role="row"]',
            '[data-testid="cell-frame-container"]',
            '[data-testid="participant-cell"], [data-testid="participant"]',
            '[role="button"]:has(span[title])',
        ):
            rows = panel.locator(selector)
            if rows.count():
                self.logger.value("member row selector", selector)
                return rows
        return panel.locator('[role="listitem"]')

    def memberSelfRead(self, page) -> tuple[str, str] | None:
        """Read the explicit self entry left in group info behind the modal."""
        row = page.locator(
            '[data-testid="group-info-participants-section"] '
            '[data-testid^="list-item-"]:has(span[title="You"])'
        ).first
        if not row.count():
            return None
        # Self phone numbers are not always exposed in group info. Preserve the
        # visible label and leave the number unavailable rather than guessing.
        return "You", self.memberPhone(row.inner_text())

    def memberName(self, text: str) -> str:
        """Use the member label, including number-only and self entries."""
        ignored = {"group admin", "admin", "group owner"}
        return next(
            (
                line.strip()
                for line in text.splitlines()
                if line.strip() and line.strip().casefold() not in ignored
            ),
            "",
        )

    def memberPhone(self, value: str) -> str:
        """Read explicit international numbers or phone JIDs, never opaque LIDs."""
        jid = re.search(r"(?<!\d)(\d{7,15})(?:@|%40)(?:c\.us|s\.whatsapp\.net)", value)
        if jid:
            return self.normalisePhoneNumber(jid.group(1))
        explicit = re.search(r"(?<!\w)\+\d[\d ().-]{5,}\d", value)
        if explicit:
            digits = self.normalisePhoneNumber(explicit.group(0))
            if 7 <= len(digits) <= 15:
                return digits
        return self.extractPhoneNumber(value)

    def memberProfilePhone(self, page, panel, row) -> str:
        """Inspect only the clicked participant's info; never search saved contacts."""
        positions = panel.evaluate(
            "panel => [panel, ...panel.querySelectorAll('*')].map(el => el.scrollTop)"
        )
        # Clicking a row centre can hit its avatar and open a media gallery.
        # Target the displayed name instead of the avatar or surrounding cell.
        nameControl = row.locator("span[title]").first
        if nameControl.is_visible():
            nameControl.click(timeout=self.config.timeoutMs)
        else:
            row.click(timeout=self.config.timeoutMs)
        page.wait_for_timeout(400)
        info = page.get_by_text(
            re.compile(r"^(View contact|Contact info|View info)$")
        ).last
        try:
            if not info.is_visible(timeout=1000):
                self.membersProfileDiagnostics(page)
                return ""
            info.click(timeout=self.config.timeoutMs)
            # Require a positively identified contact drawer. Reading arbitrary
            # dialogs risks assigning another group participant's phone number.
            profile = (
                page.locator(
                    '[data-testid="contact-info-drawer"], [data-testid="drawer-right"], '
                    '[role="dialog"]'
                )
                .filter(has=page.get_by_text("Contact info", exact=True))
                .last
            )
            profile.wait_for(state="visible", timeout=self.config.timeoutMs)
            return self.memberPhone(profile.inner_text())
        finally:
            page.keyboard.press("Escape")
            # Escape closes asynchronously. Testing visibility immediately can
            # see the old modal just before it disappears on the next pass.
            page.wait_for_timeout(500)
            if not panel.is_visible():
                panel, _ = self.membersOpen(page)
            # Opening profiles can replace or reset the participant dialog.
            # Restore its previous position before continuing virtualised rows.
            panel.evaluate(
                """(panel, positions) => {
                    [panel, ...panel.querySelectorAll('*')].forEach((el, index) => {
                        if (positions[index]) el.scrollTop = positions[index];
                    });
                }""",
                positions,
            )
            page.wait_for_timeout(300)

    def membersSection(self, page, countLabel):
        """Find the participants section anchored by its independently read count."""
        found = countLabel.evaluate(
            r"""label => {
                document.querySelectorAll('[data-omf-members-section]')
                    .forEach(el => el.removeAttribute('data-omf-members-section'));
                let section = label.parentElement;
                while (section && section !== document.body) {
                    const text = section.innerText || '';
                    const expands = Array.from(section.querySelectorAll('*'))
                        .filter(el => el.children.length === 0 &&
                            /^(View all|See all)( \(.*\))?$/i.test((el.innerText || '').trim()) &&
                            (label.compareDocumentPosition(el) & Node.DOCUMENT_POSITION_FOLLOWING));
                    const hasRows = section.querySelector(
                        '[role="listitem"], [role="row"], ' +
                        '[data-testid="cell-frame-container"], [role="button"] span[title]'
                    );
                    // The first section with member rows and at most one expand
                    // control avoids the surrounding media/documents sections.
                    if (hasRows && expands.length <= 1 &&
                        !/Media, links and docs/i.test(text) &&
                        !section.querySelector('[data-testid="media-gallery"]')) {
                        section.setAttribute('data-omf-members-section', 'true');
                        return true;
                    }
                    section = section.parentElement;
                }
                return false;
            }"""
        )
        if not found:
            # Save the surrounding section, not an unrelated currently open dialog.
            self.membersDiagnostics(countLabel.locator("xpath=../../.."))
            raise RuntimeError(
                "Unable to identify the group members section; snapshot preserved"
            )
        return page.locator('[data-omf-members-section="true"]')

    def membersGroupOpen(self, page, groupName: str) -> None:
        """Close the previous group's UI before navigating to another group."""
        self.dismissPanels(page)
        close = page.locator(
            '[data-testid="drawer-right"] button[aria-label="Close"]'
        ).last
        if close.is_visible():
            close.click(timeout=self.config.timeoutMs)
            page.locator('[data-testid="group-info-drawer-body"]').wait_for(
                state="hidden", timeout=self.config.timeoutMs
            )
        self.navigation.openGroup(page, groupName)
        self._currentGroupName = groupName
        # Search results can be clicked before the conversation finishes changing.
        # Do not inspect the old group's participant controls during that interval.
        page.locator("#main header").get_by_text(groupName, exact=True).wait_for(
            state="visible", timeout=self.config.timeoutMs
        )

    def membersPanelWait(self, page, modal, section, expectedCount: int):
        """Expansion may open Search members or reveal all rows inline."""
        for _ in range(max(1, self.config.timeoutMs // 200)):
            if modal.is_visible():
                return modal
            if self.membersRows(section).count() == expectedCount:
                return section
            page.wait_for_timeout(200)
        raise RuntimeError(
            f"Member expansion did not expose a modal or all {expectedCount} inline rows; "
            "previous snapshot preserved"
        )

    def membersOpen(self, page):
        """Open group info, record its count, then expand the complete member list."""
        participants = page.locator('[data-testid="group-info-participants-section"]')
        if not participants.is_visible():
            page.locator("#main header").click(timeout=self.config.timeoutMs)
        currentGroup = getattr(self, "_currentGroupName", None)
        if currentGroup:
            # The new conversation header can appear while the previous group's
            # drawer is still being replaced. Wait for the drawer's own identity.
            page.locator(
                '[data-testid^="group-info-drawer-subject-input-read-only"]'
            ).filter(
                has_text=re.compile(r"^" + re.escape(currentGroup) + r"$")
            ).wait_for(
                state="visible", timeout=self.config.timeoutMs
            )
            page.wait_for_timeout(400)
        countLabel = page.get_by_text(
            re.compile(r"^\d[\d,]* (members|participants)$", re.I)
        ).last
        countLabel.wait_for(state="visible", timeout=self.config.timeoutMs)
        expectedCount = int(
            re.search(r"[\d,]+", countLabel.inner_text()).group().replace(",", "")
        )
        section = (
            participants
            if participants.is_visible()
            else self.membersSection(page, countLabel)
        )
        # These controls are present in captured production markup. Text-based
        # View all selection can reopen the media gallery during profile return.
        expand = page.locator('[data-testid="group-info-participants-view-all"]').last
        directRows = self.membersRows(section)
        directCount = directRows.count()
        if directCount == expectedCount:
            panel = section
        elif expand.is_visible(timeout=1000):
            expand.click(timeout=self.config.timeoutMs)
            page.wait_for_timeout(500)
            # A generic dialog with listitems may be a media gallery. Require
            # a member heading and explicitly exclude gallery content.
            panel = (
                page.locator('[role="dialog"][aria-label="Search members"]')
                .filter(has_not=page.locator('[data-testid="media-gallery"]'))
                .last
            )
            panel = self.membersPanelWait(page, panel, section, expectedCount)
        else:
            # Small groups may expose the whole list directly in this section.
            panel = section
        panel.wait_for(state="visible", timeout=self.config.timeoutMs)
        return panel, expectedCount

    def membersRefresh(self) -> int:
        """Refresh selected groups, committing only a complete member enumeration."""
        if self.config.dryRun:
            self.logger.info(
                "dry run: current group members will not be collected or written"
            )
            return 0
        from playwright.sync_api import sync_playwright

        total = 0
        with sync_playwright() as playwright:
            context = playwright.chromium.launch_persistent_context(
                user_data_dir=str(self.config.userDataDir),
                headless=self.config.headless,
                channel=self.config.browserChannel,
                viewport={"width": 1440, "height": 1100},
            )
            try:
                page = context.new_page()
                page.goto(self.selectors.webUrl)
                self.navigation.waitForWhatsAppReady(page)
                for groupName in self.config.effectiveGroupNames:
                    try:
                        members = self.membersCollect(page, groupName)
                    except Exception as exc:
                        self.logger.error("Group member collection failed: %s", exc)
                        self.membersPageDiagnostics(page)
                        raise
                    self.store.membersReplace(groupName, members)
                    self.logger.value("current group members captured", len(members))
                    total += len(members)
            finally:
                context.close()
        return total


def groupMembersRefresh(config: RuntimeConfig) -> int:
    """Run the member-only workflow without constructing a poll scraper."""
    if not all(name.strip() for name in config.effectiveGroupNames):
        raise ValueError("At least one group is required to collect current members")
    # A preview must not create a database or touch existing persistent state.
    if config.dryRun:
        return 0
    store = ContactStore(config.outputDir / "contacts.sqlite3").open()
    try:
        return WhatsAppGroupMembers(config, DEFAULT_SELECTORS, store).membersRefresh()
    finally:
        store.close()
