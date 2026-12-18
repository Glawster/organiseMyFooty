# 006: Person identity

## Status

ToDo

## Outcome

As the club organiser, I need attendance recorded under each member's real
name, using the member details held on the club website, so that attendance,
Code of Conduct follow-up and website membership refer to the same people
without omf holding personal contact data.

## Context

WhatsApp display names are unstable: an unsaved contact appears as `~Gordon`,
and the same person appears as `Gordon Burns` once saved in the phone's
contacts. Requirement 005 showed that matching on names alone is unreliable. A
manually reviewed Code of Conduct mapping on 2026-12-17 confirmed WhatsApp phone
numbers for 20 of 22 signers, but 21 of the 22 website records had no phone
number.

The website already protects member data. It will hold each member's full name,
phone number and email address, and provide a file of them to import into the
phone's contacts. WhatsApp then shows saved members under their real names, and
omf records attendance under those names.

## Identity flow

1. The website holds each member's full name, phone number and email address.
2. The website provides a file of those details for import into the phone's
   contacts.
3. WhatsApp shows saved contacts under their real names in groups and polls.
4. omf records attendance under the names WhatsApp shows, and reports group
   members who are not yet saved contacts.

## Scope

- A report of current group members who are not saved contacts, so missing or
  out-of-date website records can be found.
- An export of reviewed, confirmed phone numbers for existing website members,
  so the website's missing phone numbers can be filled in.
- Starting attendance afresh under real names, without migrating attendance
  recorded under earlier display names.

## Out of scope

- Storing real names, phone numbers or email addresses as person records in
  omf. The website is the only authority for them.
- The website's contacts export. It belongs to the website project.
- Writing to the website database or any remote system.
- Importing contacts into a phone, or changing contacts in WhatsApp.
- Migrating or merging attendance history recorded under earlier display names.
- Linking people automatically on name similarity.

## Acceptance criteria

1. Given a stored group member snapshot, when the unsaved-member report runs,
   then it lists each member shown as an unsaved contact (a name starting with
   `~`, or a bare phone number) with their phone number and groups. Saved
   contacts and the user's own `You` entry are not listed.
2. Given a reviewed mapping CSV where a person has set `confirmed` to `yes`,
   when the website phone export runs with `--confirm`, then a CSV under
   `output/` lists each confirmed website member identifier with its confirmed
   phone number. Without `--confirm`, only a summary is shown and nothing is
   written.
3. Given a reviewed mapping, when a row is unconfirmed, has no website member,
   or gives one member two different phone numbers, then it is left out of the
   export and listed with a reason for a person to review.
4. Given saved contacts, when attendance is collected, then members are
   recorded under the names WhatsApp shows. Attendance recorded earlier under
   other display names is not migrated; the earlier attendance store is kept,
   not deleted, when a fresh one is started.
5. omf stores no email addresses. Log messages do not contain phone numbers or
   email addresses. Reports are written only under `output/`, and tests use
   fictional people.
6. Both CLI entry points provide the same commands.

## Non-functional constraints

- Privacy: phone numbers in reports are personal data. Reports must not be
  committed or logged.
- Safety: every command that writes files defaults to a preview and requires
  `--confirm`.

## Dependencies and decisions

- Depends on [004](004-currentGroupMembers.md) (group snapshots with phone
  numbers) and [005](005-combinedMembershipComparison.md) (website register
  reading and the reviewed mapping).
- Depends on the website project providing a contacts file of full name, phone
  number and email address. Most phones import vCard (`.vcf`) files directly;
  CSV suits Google Contacts. The format is the website's decision.
- Decided 2026-12-17 by the user:
  - person data is held on the website, where it is protected; omf holds none;
  - conflicting or ambiguous identities always need a person to review them;
  - backward compatibility for attendance records is not required.
- Architecture decision not required: omf's data model does not change.

## Open questions

- What `signer_record_id` in the Code of Conduct signer list refers to, and
  whether it is the website member identifier the phone export needs.
- Whether the website will take the phone export as a file import or have the
  numbers entered by hand.

## Verification

- Planned automated tests: unsaved-member detection for `~` names, number-only
  names, saved names and `You`; phone export with preview, confirmation,
  unconfirmed rows, missing members and conflicting phones; log output free of
  phone numbers; both CLI entry points.
- Planned manual check: after importing the website's contacts file into the
  phone, collect group members and confirm the unsaved-member report lists only
  people missing from the website.

## Change history

- 2026-12-17: Created from the user's decision to identify people by real name,
  phone number and email for omf and then for website members, following the
  manual Code of Conduct identity review.
- 2026-12-17: Refined before implementation. The user decided person data is
  held on the website, which provides a contacts file for the phone; omf uses
  the resulting WhatsApp names and stores no person records. Attendance
  backward compatibility is not required. The person store, alias linking and
  attendance migration were removed from scope.
