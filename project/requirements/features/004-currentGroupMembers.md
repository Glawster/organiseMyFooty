# 004: Current group members

## Status

Completed

## Outcome

Collect the current members of selected WhatsApp groups, including names and
phone numbers, independently of poll attendance and saved-contact
company searches.

## Scope

- `--get-contacts` is a member-only flag using explicit or saved groups.
- Store a separate current snapshot per group in `output/contacts.sqlite3`.
- Require a captured phone number for every member, including self; report unresolved extraction as a failure.
- Replace a group's snapshot only after enumerating its complete member list.
- Preserve other groups and the historical phone lookup used by attendance.
- Honour dry-run behaviour without creating a database or opening WhatsApp.

## Out of scope

Poll scanning, messaging members, modifying WhatsApp contacts, and inferring
phone numbers which WhatsApp does not expose.

## Acceptance criteria

1. Both CLI entry points accept `--get-contacts --group "Example FC" --confirm`
   and collect group members without constructing or running poll collection.
2. Current membership includes names and phone numbers, including
   members absent from the saved contact directory. Any unresolved phone prevents
   snapshot replacement and is retained only in a private diagnostic.
3. Successful refresh removes departed members from that group's current
   snapshot, preserves other groups, and retains historical contact lookup data.
4. Failed or incomplete enumeration preserves the previous group snapshot.
5. Dry runs do not open a browser or write persistent state.

## Dependencies and decisions

The existing contacts database hosts group snapshots separately from the
historical name-to-phone lookup. See [ADR-001](../../adr/001-currentGroupMembers.md).

## Verification

Automated evidence: `tests/test_groupMembers.py`, `tests/test_mainCli.py` and
`tests/test_whatsappAttendance.py`; the complete suite has 183 passing tests in
the dedicated Conda omf environment.

- Criterion 1: both CLI routing tests verify no attendance run; the user ran the
  installed command locally without poll collection.
- Criterion 2: local live runs on 2026-12-17 saved 62 of 62 HWFC members and 20 of
  20 HWWFC members, each with a phone number and with no duplicate phone numbers
  within either group. Snapshot capture times were 13:02:21 UTC and 13:47:32 UTC.
  Unresolved-phone regression checks reject incomplete extraction.
- Criterion 3: SQLite integration tests replace departed members while preserving
  another group's snapshot and historical phone lookup. Live verification retained
  the first group's 62 members when the second group was collected separately.
- Criterion 4: count-mismatch and unresolved-phone regression checks preserve the
  previous snapshot; failed local scans did not publish partial results.
- Criterion 5: dry-run tests fail on any database-open or collection call.

Live browser validation was performed by the user in a local terminal; the agent
verified completion logs and persisted snapshot counts. It was not performed by
the agent's sandboxed browser. The user confirmed the final run completed without
error. Combined phone-based membership is 66 entries, with 16 shared across groups.

## Change history

- 2026-12-17: Created from the user's direction to collect current group members
  instead of filtering saved contacts by HWFC.

- 2026-12-17: User clarified both groups have phone numbers for every member;
  unresolved extraction must fail rather than be accepted as unavailable data.

- 2026-12-17: Completed after user-run live validation and persisted-data verification.
