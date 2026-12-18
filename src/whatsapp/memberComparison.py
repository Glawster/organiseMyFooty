"""Combine verified WhatsApp snapshots and compare with a read-only HWFC register."""

from __future__ import annotations

import csv
import json
import re
import sqlite3
import tempfile
import shutil
from collections import Counter
from pathlib import Path
from urllib.parse import quote


def nameNormalise(value: str) -> str:
    """Normalise case, spacing and punctuation without guessing nicknames.

    WhatsApp prefixes unsaved contacts with '~' and display names often carry
    emoji or apostrophes, so only letters, digits and spaces are compared.
    """
    lettersOnly = re.sub(r"[^\w\s]|_", "", value.casefold())
    return " ".join(lettersOnly.split())


def phoneNormalise(value: str) -> str:
    """Canonicalise UK local/international formatting for comparison."""
    digits = re.sub(r"\D", "", value)
    if digits.startswith("00"):
        digits = digits[2:]
    if digits.startswith("44"):
        digits = "0" + digits[2:]
    return digits


def websiteMembersRead(path: Path) -> list[dict]:
    """Read only identity fields; never load health or emergency contact data."""
    path = path.expanduser().resolve(strict=True)
    if not path.is_file():
        raise ValueError("Website database must be a file")
    # Copy quiescent databases to a temporary directory. WAL-mode SQLite can
    # otherwise try to create sidecars in the website repository on a read.
    if Path(str(path) + "-wal").exists():
        raise ValueError(
            "Website database has a WAL; provide a consistent SQLite backup"
        )
    before = path.stat()
    with tempfile.TemporaryDirectory(prefix="omf-members-") as folder:
        copy = Path(folder) / "members.sqlite"
        shutil.copyfile(path, copy)
        after = path.stat()
        if (before.st_size, before.st_mtime_ns) != (
            after.st_size,
            after.st_mtime_ns,
        ) or Path(str(path) + "-wal").exists():
            raise ValueError(
                "Website database changed during read; retry with a consistent backup"
            )
        connection = sqlite3.connect(f"file:{quote(str(copy))}?mode=ro", uri=True)
        connection.row_factory = sqlite3.Row
        try:
            rows = connection.execute(
                "SELECT application_uuid, membership_id, first_name, last_name, "
                "preferred_name, phone, status FROM membership_applications"
            ).fetchall()
            return [dict(row) for row in rows]
        except sqlite3.DatabaseError as exc:
            raise ValueError(
                "Website database does not have the expected membership schema"
            ) from exc
        finally:
            connection.close()


def whatsappMembersRead(path: Path, groups: list[str]) -> list[dict]:
    """Reject missing snapshots instead of comparing partial collection diagnostics."""
    path = path.expanduser().resolve(strict=True)
    if not groups:
        raise ValueError("Select at least one WhatsApp group for comparison")
    connection = sqlite3.connect(f"file:{quote(str(path))}?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    rows = []
    try:
        for group in dict.fromkeys(groups):
            found = connection.execute(
                "SELECT display_name, phone_number, captured_at FROM group_members "
                "WHERE group_name = ? ORDER BY member_index",
                (group,),
            ).fetchall()
            if not found:
                raise ValueError(
                    f"No complete member snapshot for {group}; collect it first"
                )
            if any(not row["phone_number"] for row in found):
                raise ValueError(
                    f"Member snapshot for {group} has unresolved phone numbers; complete collection first"
                )
            rows.extend(dict(row, group=group) for row in found)
    except sqlite3.DatabaseError as exc:
        raise ValueError(
            "Contacts database does not contain current group snapshots"
        ) from exc
    finally:
        connection.close()
    return rows


def membersCombine(rows: list[dict]) -> list[dict]:
    """Merge by phone; keep numberless entries separate, retaining provenance."""
    combined: dict[str, dict] = {}
    for index, row in enumerate(rows):
        phone = phoneNormalise(row["phone_number"])
        # 'You' in two accounts/groups is not sufficient evidence of identity.
        key = phone or f"unresolved:{index}"
        member = combined.setdefault(
            key, {"names": set(), "phone": phone, "groups": set(), "captured_at": set()}
        )
        member["names"].add(row["display_name"])
        member["groups"].add(row["group"])
        member["captured_at"].add(row["captured_at"])
    return list(combined.values())


def websiteNames(member: dict) -> set[str]:
    """Offer legal and preferred full names as exact review candidates."""
    last = member["last_name"]
    names = {nameNormalise(f'{member["first_name"]} {last}')}
    if member.get("preferred_name"):
        names.add(nameNormalise(f'{member["preferred_name"]} {last}'))
    return names - {""}


def membersCompare(combined: list[dict], website: list[dict]) -> list[dict]:
    """Phone matches are definite; name-only and conflicting matches need review."""
    report = []
    referenced = set()
    for member in combined:
        byPhone = [
            i
            for i, record in enumerate(website)
            if member["phone"] and phoneNormalise(record["phone"]) == member["phone"]
        ]
        names = {nameNormalise(name) for name in member["names"]} - {"you", ""}
        byName = [i for i, record in enumerate(website) if names & websiteNames(record)]
        candidates = sorted(set(byPhone + byName))
        if len(byPhone) == 1 and all(i == byPhone[0] for i in byName):
            category = "matched_phone"
        elif candidates:
            category = "review"
        elif not member["phone"]:
            category = "review_unidentified"
        else:
            category = "whatsapp_only"
        referenced.update(candidates)
        report.append(reportRow(category, member, [website[i] for i in candidates]))
    for index, member in enumerate(website):
        if index not in referenced:
            report.append(reportRow("website_only", None, [member]))
    return report


def reportRow(category: str, whatsapp: dict | None, website: list[dict]) -> dict:
    """Return a minimal identity report, preserving aliases and membership statuses."""
    return {
        "category": category,
        "whatsapp_names": json.dumps(
            sorted(whatsapp["names"]) if whatsapp else [], ensure_ascii=False
        ),
        "phone": whatsapp["phone"] if whatsapp else phoneNormalise(website[0]["phone"]),
        "whatsapp_groups": json.dumps(
            sorted(whatsapp["groups"]) if whatsapp else [], ensure_ascii=False
        ),
        "snapshot_times": json.dumps(
            sorted(whatsapp["captured_at"]) if whatsapp else []
        ),
        "website_ids": json.dumps(
            [
                record["membership_id"] or record["application_uuid"]
                for record in website
            ]
        ),
        "website_names": json.dumps(
            [f'{record["first_name"]} {record["last_name"]}' for record in website],
            ensure_ascii=False,
        ),
        "website_statuses": json.dumps([record["status"] for record in website]),
    }


def comparisonRun(
    contactsPath: Path,
    websitePath: Path,
    groups: list[str],
    outputDir: Path,
    confirm: bool,
) -> dict[str, int]:
    """Generate reviewable combined and gap reports without modifying either source."""
    combined = membersCombine(whatsappMembersRead(contactsPath, groups))
    website = websiteMembersRead(websitePath)
    if not website:
        raise ValueError(
            "Website register is empty; provide a populated current database backup"
        )
    report = membersCompare(combined, website)
    if confirm:
        outputDir.mkdir(parents=True, exist_ok=True)
        for filename, rows in [
            (
                "combined-whatsapp-members.csv",
                [reportRow("whatsapp_member", member, []) for member in combined],
            ),
            ("membership-comparison.csv", report),
        ]:
            with (outputDir / filename).open(
                "w", newline="", encoding="utf-8"
            ) as stream:
                writer = csv.DictWriter(
                    stream,
                    fieldnames=[
                        "category",
                        "whatsapp_names",
                        "phone",
                        "whatsapp_groups",
                        "snapshot_times",
                        "website_ids",
                        "website_names",
                        "website_statuses",
                    ],
                )
                writer.writeheader()
                writer.writerows(rows)
    return dict(Counter(row["category"] for row in report))
