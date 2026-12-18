# Current group members

Use the contacts flag to collect the current member list of each selected
WhatsApp group. This workflow opens group info and the members panel. It does
not scan polls or search saved contacts by company name.

```bash
organiseMyFooty --get-contacts --group "Example FC" --confirm
```

`python main.py` and `python -m organiseMyFooty` accept the same arguments.
Repeat `--group` for multiple groups. Omit it to use all previously saved groups;
at least one group must be available. The old `--get-contacts COMPANY` syntax is
no longer accepted. Omit `--confirm` to preview without opening WhatsApp or
writing the contacts database.

The workflow reads names and available numbers from member rows and individual
contact info. It includes number-only entries and requires a captured phone
number for every member, including the signed-in account. Unresolved extraction
is reported as a failure and does not replace the previous snapshot. Member names are preserved as displayed, including any HWFC
text; there is no company filter or marker stripping in this workflow.

The private database is `output/contacts.sqlite3`. The `group_members` table is
the current snapshot, with `group_name`, `member_index`, `display_name`,
`phone_number` and `captured_at`. `ContactStore.membersRead(groupName)` returns
the current names and numbers. Member indexes are positions within a snapshot,
not stable person identifiers. Duplicate display names are stored separately
when WhatsApp exposes distinguishing row identities; ambiguous enumeration fails
the completeness check rather than overwriting the previous list.

A successful complete enumeration replaces only that group's snapshot, removing
departed members. The historical `contacts` table remains available for attendance
phone lookup and is not a current membership list. Group snapshots are committed
independently: an error in a later group does not roll back earlier groups.

The captured member count must match the count displayed by WhatsApp. Failure,
missing panels, an incomplete list or unresolved phone numbers leaves the previous
snapshot unchanged and raises an error. As with attendance collection, a working Playwright
Chromium installation and an authenticated WhatsApp browser profile are required.
WhatsApp UI changes can require selector updates.

If enumeration is incomplete, the collector saves the selected panel HTML to
`output/group-members-panel.html` for local diagnosis. This file can contain
member names and phone numbers; keep it private and outside version control.
Debug logs include candidate row counts and the selected row selector.

If the panel cannot be opened or identified, `output/group-members-open.html`
contains the rendered page at failure. This may include other visible WhatsApp
content. Keep it private; it is ignored by version control.

Enumeration completes and passes the member-count check before missing phone
numbers are resolved through exact member searches. Failed enumeration saves a
private partial list to `output/group-members-incomplete.json` for comparison;
this diagnostic never replaces the current database snapshot.

The first unresolved profile UI is saved privately to
`output/group-members-profile.html`. This is extraction evidence, not proof that
the member lacks a number. Older saved snapshots containing blank numbers remain
readable but cannot be used by the comparison until refreshed successfully.
