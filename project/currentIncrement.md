# Current increment

## Objective

Finish [005: Combined membership comparison](requirements/features/005-combinedMembershipComparison.md)
against a current populated HWFC website register.

## Scope and decisions

Requirement 004 is complete after user-run live validation: HWFC Information has
62 names and 62 distinct phone numbers; HWWFC Information has 20 names and 20
distinct numbers. Snapshots are saved in output/contacts.sqlite3. The combined
phone-based union is 66 members, with 16 shared across groups. A combined report
has been generated at output/combined-whatsapp-members.csv.

Comparison reads complete selected snapshots and a read-only website SQLite
backup, retaining aliases, source groups and statuses. Phone matches are definite;
name-only/conflicting candidates require review. Reports never alter either source.
All website statuses remain included unless the user requests active-only scope.

## Verification

183 tests passed in the dedicated Conda environment at .conda/envs/omf. Real SQLite
integration verifies report output and unchanged sources; both CLI paths are
covered. Changed Python files are formatted and whitespace checks pass. Existing
legacy lint and full-tree formatting differences remain outside the increment.

Live collection was run by the user outside the agent's browser sandbox. The
agent verified logs and SQLite counts for both successful snapshots; no numbers
are unresolved. Snapshot times are 2026-12-17 13:02:21 UTC and 13:47:32 UTC.

The website repository's members/data/members.sqlite has zero records. Comparison
correctly rejects the empty register; no real website gap report has been generated.

## Immediate next action

Review the eight name candidates and the unmatched lists with the user; obtain
missing website phone details if available. Do not infer active membership from
Pending records or treat automatic nonmatches as confirmed gaps. Sources have not
been modified. Keep 005 InProgress pending review of real-input comparison results.

## Clarified follow-up purpose

The user confirmed all 22 website records are Code of Conduct signups. Pending is
expected because membership administration is not live; do not treat it as an
outstanding signup. Both conduct fields are populated for all 22 records.
The desired final output is a contact list of WhatsApp members not yet signed.

Generated output/code-of-conduct-signer-mapping.csv with 22 signer rows: 1 confirmed
phone match, 8 suggested name matches and 13 needing a WhatsApp identity. The
confirmed_whatsapp_phone column is ready for reviewed mappings. Generated
output/code-of-conduct-follow-up-provisional.csv with 57 presently unmatched
WhatsApp entries; this is not a confirmed contact list while signers are unmapped.

The user-opened source backup has an empty WAL sidecar. A consistent read-only
SQLite backup was made to output/members-comparison-backup.sqlite for these
reports; no signup data was modified. Next: review mappings, then exclude all
confirmed signer phones from the 66-person WhatsApp union to produce the final
Code of Conduct follow-up list. No messages have been sent.
