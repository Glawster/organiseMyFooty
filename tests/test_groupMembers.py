"""Member-only workflow, completeness guards and SQLite snapshot integration."""

from dataclasses import replace
from types import SimpleNamespace

import pytest

from test_contactDirectory import _makeConfig
from whatsapp.contactStore import ContactStore
from whatsapp.groupMembers import WhatsAppGroupMembers, groupMembersRefresh
from whatsapp.selectors import DEFAULT_SELECTORS


def _directory(tmpPath):
    return WhatsAppGroupMembers(
        _makeConfig(tmpPath),
        DEFAULT_SELECTORS,
        ContactStore(tmpPath / "contacts.sqlite3").open(),
    )


@pytest.mark.parametrize(
    "text, expected",
    [
        ("+44 7700 900123", "07700900123"),
        ("15555550123@s.whatsapp.net", "15555550123"),
        ("+353 85 123 4567", "353851234567"),
        ("123456789012345@lid", ""),
        ("Group admin", ""),
    ],
)
def testMemberPhoneUsesOnlyPhoneEvidence(tmp_path, text, expected):
    directory = _directory(tmp_path)
    try:
        assert directory.memberPhone(text) == expected
    finally:
        directory.store.close()


def testSnapshotsReplaceDepartedMembersAndPreserveOtherGroups(tmp_path):
    path = tmp_path / "contacts.sqlite3"
    store = ContactStore(path).open()
    store.membersReplace("Example FC", [("Departed", "07700900121")])
    store.membersReplace("Other FC", [("Other", "07700900122")])
    # Duplicate display names are separate members, and missing phones stay visible.
    current = [("Alex", "07700900123"), ("Alex", "07700900124"), ("You", "")]
    store.membersReplace("Example FC", current)
    store.close()
    store = ContactStore(path).open()
    try:
        assert store.membersRead("Example FC") == current
        assert store.membersRead("Other FC") == [("Other", "07700900122")]
        assert store.phoneLookup()["departed"] == "07700900121"
    finally:
        store.close()


def testEmptySnapshotCannotErasePreviousMembers(tmp_path):
    directory = _directory(tmp_path)
    try:
        directory.store.membersReplace("Example FC", [("Alex", "07700900123")])
        with pytest.raises(ValueError):
            directory.store.membersReplace("Example FC", [])
        assert directory.store.membersRead("Example FC") == [("Alex", "07700900123")]
    finally:
        directory.store.close()


def testDryRunDoesNotCreateDatabaseOrLaunchBrowser(tmp_path, monkeypatch):
    def actionUnexpected(*args, **kwargs):
        pytest.fail("Dry run touched database or browser")

    monkeypatch.setattr(ContactStore, "open", actionUnexpected)
    monkeypatch.setattr(WhatsAppGroupMembers, "membersRefresh", actionUnexpected)
    assert groupMembersRefresh(_makeConfig(tmp_path)) == 0
    assert not (tmp_path / "contacts.sqlite3").exists()


class _Row:
    def is_visible(self):
        return True

    def evaluate(self, script):
        return {"name": "Alex", "text": "Alex\n+44 7700 900123", "metadata": ""}


class _Rows:
    def count(self):
        return 1

    def nth(self, index):
        return _Row()


class _Panel:
    def locator(self, selector):
        return _Rows()

    def evaluate(self, script):
        return False


def testIncompleteEnumerationCannotPublishSnapshot(tmp_path, monkeypatch):
    directory = _directory(tmp_path)
    try:
        directory.store.membersReplace("Example FC", [("Previous", "07700900121")])
        monkeypatch.setattr(directory, "membersGroupOpen", lambda *args: None)
        monkeypatch.setattr(directory, "membersOpen", lambda page: (_Panel(), 2))
        monkeypatch.setattr(directory, "memberSelfRead", lambda page: None)
        page = SimpleNamespace(wait_for_timeout=lambda value: None)
        with pytest.raises(RuntimeError, match="captured 1 of 2"):
            directory.membersCollect(page, "Example FC")
        assert directory.store.membersRead("Example FC") == [
            ("Previous", "07700900121")
        ]
    finally:
        directory.store.close()


def testMemberWorkflowComposesExtractionAndPersistentSnapshot(tmp_path, monkeypatch):
    """Only the external WhatsApp/browser boundary is substituted."""
    directory = _directory(tmp_path)
    monkeypatch.setattr(directory, "membersGroupOpen", lambda *args: None)
    monkeypatch.setattr(directory, "membersOpen", lambda page: (_Panel(), 1))
    monkeypatch.setattr(directory, "memberSelfRead", lambda page: None)
    monkeypatch.setattr(directory, "dismissPanels", lambda page: None)
    monkeypatch.setattr(
        directory, "membersPhonesResolve", lambda page, members: members
    )
    page = SimpleNamespace(wait_for_timeout=lambda value: None)
    try:
        members = directory.membersCollect(page, "Example FC")
        directory.store.membersReplace("Example FC", members)
        assert directory.store.membersRead("Example FC") == [("Alex", "07700900123")]
    finally:
        directory.store.close()


@pytest.mark.parametrize("moduleName", ["main", "organiseMyFooty.cli"])
def testCliRoutesOnlyToMembersWithoutPolls(tmp_path, monkeypatch, moduleName):
    import importlib

    module = importlib.import_module(moduleName)
    monkeypatch.setattr("sys.argv", ["omf", "--get-contacts", "-g", "Example FC", "-y"])
    monkeypatch.setattr(module, "loadState", lambda: {})
    config = replace(_makeConfig(tmp_path), dryRun=False)
    monkeypatch.setattr(
        module, "buildConfig", lambda *args: SimpleNamespace(runtime=config)
    )
    calls = []
    monkeypatch.setattr(
        module, "groupMembersRefresh", lambda runtime: calls.append(runtime) or 1
    )

    def actionUnexpected(*args, **kwargs):
        pytest.fail("Member collection invoked attendance or modified preferences")

    monkeypatch.setattr(module, "run", actionUnexpected)
    monkeypatch.setattr(module, "saveState", actionUnexpected)
    module.main()
    assert calls == [config]


@pytest.mark.parametrize("moduleName", ["main", "organiseMyFooty.cli"])
def testMemberCliRequiresGroupSelection(monkeypatch, moduleName):
    import importlib

    module = importlib.import_module(moduleName)
    monkeypatch.setattr("sys.argv", ["omf", "--get-contacts"])
    monkeypatch.setattr(module, "loadState", lambda: {})
    with pytest.raises(SystemExit) as error:
        module.main()
    assert error.value.code == 2


def testMemberRowsSupportsButtonBasedParticipantPanel(tmp_path):
    directory = _directory(tmp_path)
    selectors = []

    class EmptyRows:
        def count(self):
            return 0

    class ButtonPanel:
        def locator(self, selector):
            selectors.append(selector)
            return (
                _Rows()
                if selector == '[role="button"]:has(span[title])'
                else EmptyRows()
            )

    try:
        assert directory.membersRows(ButtonPanel()).count() == 1
        assert selectors[-1] == '[role="button"]:has(span[title])'
    finally:
        directory.store.close()


def testFailedEnumerationSavesPrivatePanelEvidence(tmp_path):
    directory = _directory(tmp_path)
    panel = SimpleNamespace(
        evaluate=lambda script: '<div role="button"><span title="Alex">Alex</span></div>'
    )
    try:
        directory.membersDiagnostics(panel)
        assert 'role="button"' in (tmp_path / "group-members-panel.html").read_text()
    finally:
        directory.store.close()


@pytest.mark.parametrize("completeDirect", [False, True])
def testMembersOpenScopesViewAllToMemberSection(tmp_path, monkeypatch, completeDirect):
    directory = _directory(tmp_path)
    clicks = []
    panelSelectors = []
    directory._currentGroupName = "Example FC"
    monkeypatch.setattr(
        directory,
        "membersRows",
        lambda panel: SimpleNamespace(count=lambda: 62 if completeDirect else 1),
    )

    class Control:
        @property
        def last(self):
            return self

        def click(self, **kwargs):
            clicks.append(self)

        def stateWait(self, **kwargs):
            pass

        def inner_text(self):
            return "62 members"

        def is_visible(self, **kwargs):
            return True

        def filterApply(self, **kwargs):
            return self

    Control.wait_for = Control.stateWait
    Control.filter = Control.filterApply
    count = Control()
    expand = Control()
    panel = Control()
    section = SimpleNamespace(get_by_text=lambda *args: expand)

    # A global View all lookup would select media, and must never occur.
    def textLocate(pattern):
        assert "View all" not in pattern.pattern
        return count

    def panelLocate(selector):
        panelSelectors.append(selector)
        if selector == '[data-testid="group-info-participants-view-all"]':
            return expand
        return panel

    page = SimpleNamespace(
        locator=panelLocate,
        get_by_text=textLocate,
        wait_for_timeout=lambda delay: None,
    )
    monkeypatch.setattr(directory, "membersSection", lambda *args: section)
    try:
        actualPanel, expected = directory.membersOpen(page)
        assert expected == 62
        assert actualPanel is panel
        assert (expand in clicks) is not completeDirect
        assert '[data-testid="group-info-participants-view-all"]' in panelSelectors
        if not completeDirect:
            assert '[role="dialog"][aria-label="Search members"]' in panelSelectors
        assert "#main header" not in panelSelectors
        assert (
            '[data-testid^="group-info-drawer-subject-input-read-only"]'
            in panelSelectors
        )
    finally:
        directory.store.close()


def testPanelOpeningFailureCanCaptureEvidenceWithoutMatchedPanel(tmp_path):
    directory = _directory(tmp_path)
    page = SimpleNamespace(
        content=lambda: "<html><body>Example members panel</body></html>"
    )
    try:
        directory.membersPageDiagnostics(page)
        assert (
            "Example members panel"
            in (tmp_path / "group-members-open.html").read_text()
        )
    finally:
        directory.store.close()


def testSearchSkipsMissingCandidatesWithoutClickTimeout(tmp_path):
    directory = _directory(tmp_path)
    calls = []
    missing = SimpleNamespace(is_visible=lambda: False)
    present = SimpleNamespace(
        is_visible=lambda: True,
        is_editable=lambda: True,
        click=lambda **kwargs: calls.append(("click", kwargs)),
        fill=lambda text, **kwargs: calls.append(("fill", text)),
    )
    directory.navigation.selectors = SimpleNamespace(
        iterSearchSelectors=lambda: ["missing", "present"]
    )
    page = SimpleNamespace(
        locator=lambda selector: SimpleNamespace(
            first=missing if selector == "missing" else present
        )
    )
    try:
        directory.navigation.typeInSearchBox(page, "Example FC")
        assert calls == [("click", {"timeout": 2000}), ("fill", "Example FC")]
    finally:
        directory.store.close()


def testProfileReturnWaitsForClosingAnimationBeforeRestoringMembers(
    tmp_path, monkeypatch
):
    directory = _directory(tmp_path)
    state = {"visible": True, "closing": False, "restores": 0, "nameClicks": 0}

    def animationWait(delay):
        if state["closing"]:
            state["visible"] = False
            state["closing"] = False

    def keyPress(key):
        state["closing"] = True

    panel = SimpleNamespace(
        evaluate=lambda *args: [], is_visible=lambda: state["visible"]
    )

    def membersRestore(page):
        state["restores"] += 1
        state["visible"] = True
        return panel, 1

    def nameClick(**kwargs):
        state["nameClicks"] += 1

    name = SimpleNamespace(is_visible=lambda: True, click=nameClick)
    row = SimpleNamespace(locator=lambda selector: SimpleNamespace(first=name))
    info = SimpleNamespace(is_visible=lambda **kwargs: False)
    page = SimpleNamespace(
        keyboard=SimpleNamespace(press=keyPress),
        wait_for_timeout=animationWait,
        get_by_text=lambda *args: SimpleNamespace(last=info),
    )
    monkeypatch.setattr(directory, "membersOpen", membersRestore)
    try:
        assert directory.memberProfilePhone(page, panel, row) == ""
        assert state["nameClicks"] == 1
        assert state["restores"] == 1
        assert state["visible"] is True
    finally:
        directory.store.close()


def testExplicitSelfEntryCompletesModalWhichOmitsSignedInMember(tmp_path, monkeypatch):
    directory = _directory(tmp_path)
    monkeypatch.setattr(directory, "membersGroupOpen", lambda *args: None)
    monkeypatch.setattr(directory, "membersOpen", lambda page: (_Panel(), 2))
    monkeypatch.setattr(directory, "memberSelfRead", lambda page: ("You", ""))
    monkeypatch.setattr(directory, "dismissPanels", lambda page: None)
    monkeypatch.setattr(
        directory,
        "membersPhonesResolve",
        lambda page, members: [
            (name, phone or "07700900124") for name, phone in members
        ],
    )
    page = SimpleNamespace(wait_for_timeout=lambda delay: None)
    try:
        members = directory.membersCollect(page, "Example FC")
        assert members == [("Alex", "07700900123"), ("You", "07700900124")]
        directory.store.membersReplace("Example FC", members)
        assert directory.store.membersRead("Example FC") == members
    finally:
        directory.store.close()


def testEnumerationNeverOpensProfilesMidScroll(tmp_path, monkeypatch):
    directory = _directory(tmp_path)
    monkeypatch.setattr(
        _Row, "evaluate", lambda *args: {"name": "Alex", "text": "Alex", "metadata": ""}
    )
    monkeypatch.setattr(directory, "membersGroupOpen", lambda *args: None)
    monkeypatch.setattr(directory, "membersOpen", lambda page: (_Panel(), 1))
    monkeypatch.setattr(directory, "memberSelfRead", lambda page: None)
    monkeypatch.setattr(directory, "dismissPanels", lambda page: None)

    def profileUnexpected(*args):
        pytest.fail("Enumeration must not mutate the virtual member list")

    monkeypatch.setattr(directory, "memberProfilePhone", profileUnexpected)
    calls = []

    def phonesResolve(page, members):
        calls.append(members)
        return [(name, "07700900123") for name, _ in members]

    monkeypatch.setattr(directory, "membersPhonesResolve", phonesResolve)
    page = SimpleNamespace(wait_for_timeout=lambda delay: None)
    try:
        members = directory.membersCollect(page, "Example FC")
        assert calls == [[("Alex", "")]]
        assert members == [("Alex", "07700900123")]
    finally:
        directory.store.close()


def testVirtualPositionsPreserveTwoMembersWithSameDisplayName(tmp_path, monkeypatch):
    directory = _directory(tmp_path)

    class DuplicateRow(_Row):
        def __init__(self, index):
            self.index = index

        def evaluate(self, script):
            return {
                "name": "Alex",
                "text": "Alex",
                "metadata": "",
                "position": f"translateY({self.index * 72}px)",
            }

    class DuplicateRows(_Rows):
        def count(self):
            return 2

        def nth(self, index):
            return DuplicateRow(index)

    class DuplicatePanel(_Panel):
        def locator(self, selector):
            return DuplicateRows()

    monkeypatch.setattr(directory, "membersGroupOpen", lambda *args: None)
    monkeypatch.setattr(directory, "membersOpen", lambda page: (DuplicatePanel(), 2))
    monkeypatch.setattr(directory, "memberSelfRead", lambda page: None)
    monkeypatch.setattr(directory, "dismissPanels", lambda page: None)
    monkeypatch.setattr(
        directory,
        "membersPhonesResolve",
        lambda page, members: [
            (name, f"0770090012{index}") for index, (name, _) in enumerate(members)
        ],
    )
    try:
        assert directory.membersCollect(
            SimpleNamespace(wait_for_timeout=lambda delay: None), "Example FC"
        ) == [("Alex", "07700900120"), ("Alex", "07700900121")]
    finally:
        directory.store.close()


def testSwitchingGroupsClosesOldDrawerAndWaitsForNewHeader(tmp_path, monkeypatch):
    directory = _directory(tmp_path)
    calls = []
    close = SimpleNamespace(
        is_visible=lambda: True, click=lambda **kwargs: calls.append("close")
    )
    hidden = SimpleNamespace(wait_for=lambda **kwargs: calls.append("hidden"))
    heading = SimpleNamespace(wait_for=lambda **kwargs: calls.append("new header"))
    header = SimpleNamespace(get_by_text=lambda name, **kwargs: heading)

    def controlLocate(selector):
        if 'button[aria-label="Close"]' in selector:
            return SimpleNamespace(last=close)
        if selector == "#main header":
            return header
        return hidden

    monkeypatch.setattr(directory, "dismissPanels", lambda page: None)
    monkeypatch.setattr(
        directory.navigation, "openGroup", lambda *args: calls.append("navigate")
    )
    try:
        directory.membersGroupOpen(SimpleNamespace(locator=controlLocate), "Second")
        assert calls == ["close", "hidden", "navigate", "new header"]
    finally:
        directory.store.close()


def testCompleteNamesWithUnresolvedPhonesMustNotPublishSnapshot(tmp_path, monkeypatch):
    directory = _directory(tmp_path)
    monkeypatch.setattr(directory, "membersGroupOpen", lambda *args: None)
    monkeypatch.setattr(directory, "membersOpen", lambda page: (_Panel(), 1))
    monkeypatch.setattr(directory, "memberSelfRead", lambda page: None)
    monkeypatch.setattr(directory, "dismissPanels", lambda page: None)
    monkeypatch.setattr(
        directory, "membersPhonesResolve", lambda page, members: [("Alex", "")]
    )
    directory.store.membersReplace("Example FC", [("Previous", "07700900123")])
    try:
        with pytest.raises(RuntimeError, match="Phone extraction incomplete"):
            directory.membersCollect(
                SimpleNamespace(wait_for_timeout=lambda delay: None), "Example FC"
            )
        assert directory.store.membersRead("Example FC") == [
            ("Previous", "07700900123")
        ]
    finally:
        directory.store.close()


def testMemberExpansionAcceptsCompleteInlineListWithoutSearchDialog(
    tmp_path, monkeypatch
):
    directory = _directory(tmp_path)
    state = {"count": 10}
    section = object()
    modal = SimpleNamespace(is_visible=lambda: False)
    monkeypatch.setattr(
        directory,
        "membersRows",
        lambda panel: SimpleNamespace(count=lambda: state["count"]),
    )

    def expansionFinish(delay):
        state["count"] = 20

    try:
        result = directory.membersPanelWait(
            SimpleNamespace(wait_for_timeout=expansionFinish), modal, section, 20
        )
        assert result is section
    finally:
        directory.store.close()
