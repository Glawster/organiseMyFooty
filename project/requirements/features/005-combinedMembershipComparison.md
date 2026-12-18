# 005: Combined membership comparison

## Status

InProgress

## Outcome

Combine selected WhatsApp group member lists and compare with the HWFC website
register to identify who still needs to sign the Code of Conduct, with uncertain
identity matches separated for review. Pending membership status does not indicate
an outstanding signup: the user confirmed all 22 supplied website records signed.

## Scope

Read complete group snapshots and a local consistent SQLite website register.
Combine matching phone numbers while retaining name aliases and source groups.
Generate combined and comparison CSV reports under output, preserving website
membership statuses and separating definite phone matches from name-only review.

## Out of scope

Changing website records, automatically resolving ambiguous identities, remote
website access, poll attendance and claiming that local data is current live data.

## Acceptance criteria

1. Both CLI entry points accept --compare-members WEBSITE_DB and repeated groups.
2. Missing snapshots fail; incomplete collection diagnostics are never compared.
3. Phone-equivalent entries merge with all groups and aliases retained; numberless
   entries remain distinct.
4. Reports distinguish phone matches, WhatsApp-only, website-only and uncertain
   entries, retaining all website statuses.
5. Website reads load only needed identity fields, leave sources unchanged and
   reject an active WAL. Without --confirm no output is written.

## Dependencies and decisions

Depends on [004](004-currentGroupMembers.md). No new persistence schema is needed;
comparison reports are derived from read-only inputs. Architecture decision not
required.

## Verification

Automated evidence: tests/test_memberComparison.py, including real SQLite input
and output verification. End-to-end comparison ran on 2026-12-17 using complete snapshots (66 combined
WhatsApp entries) and the user-supplied 22-record backup: 1 phone match, 8 review,
57 WhatsApp nonmatches and 13 website nonmatches. All website records are Pending
and 21 have no phone number. Real candidate review remains outstanding; nonmatches
are not confirmed absence.

## Change history

- 2026-12-17: Created from the user's clarified objective to compare a combined
  WhatsApp list with ~/Source/hwfcWebsite membership data.

- 2026-12-17: User clarified the comparison is for Code of Conduct follow-up; all
  22 website records are signers and Pending membership status is expected.
