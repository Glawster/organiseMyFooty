# ADR-001: Separate current membership from historical phone lookup

## Status

Accepted, 2026-12-17, implementing the user's current-members request.

## Context

[Requirement 004](../requirements/features/004-currentGroupMembers.md) needs a
current member list. The existing contacts table is a historical name-to-phone
lookup used by attendance reporting and cannot represent group membership,
duplicate names, or members whose numbers are unavailable.

## Decision

Add group-specific snapshots in a separate `group_members` table in the existing
private contacts database. Store display name, available phone number and capture
time for each member. Replace one group's rows atomically after full enumeration
has matched the displayed member count. Keep the historical contacts lookup for
attendance reporting. The CLI contacts flag collects members from selected groups.

## Consequences

Departed members leave the current snapshot without losing historical phone
lookup data. Missing phone numbers remain explicit. Incomplete enumeration fails
rather than publishing a partial current list. No migration of historical contacts
into group membership is possible because those rows have no group identity.
