# Combined membership comparison

Collect complete current snapshots for the selected WhatsApp groups first:

```bash
organiseMyFooty --get-contacts --group "Example FC" --group "Example Ladies" --confirm
```

Compare those snapshots with a local copy of the website member register:

```bash
organiseMyFooty --compare-members ~/Source/hwfcWebsite/members/data/members.sqlite \
  --group "Example FC" --group "Example Ladies" --confirm
```

This comparison does not open WhatsApp or read polls. It reads the local website
database, not the live server; use a current consistent database backup for a
current comparison. An empty register or a database with an active WAL is rejected. No website member
records are modified. Only identity fields, phone, membership ID and status are
read; health, emergency contact and other application data are not loaded.

Reports are written beneath `output/`:

- `combined-whatsapp-members.csv`: a combined list with phone-based merges,
  display-name aliases, source groups and snapshot times.
- `membership-comparison.csv`: matches, gaps and entries requiring review.

Without `--confirm`, only category counts are printed and no reports are written.
Both main.py and the installed CLI support the same options. Select every group
you want included. A missing snapshot or one containing unresolved phone numbers stops comparison instead of using
an incomplete diagnostic list.

Matching uses normalised telephone numbers. The same number across groups
combines entries; numberless entries remain separate because a matching display
name is insufficient evidence that two people are the same. Legal and preferred
full names provide review candidates. Names are compared ignoring case, extra
spacing and any character that is not a letter, digit or space, so the `~`
WhatsApp shows for unsaved contacts, emoji and apostrophes do not block a
candidate. Nicknames are not guessed and HWFC text is not stripped. Self entries labelled You need manual identification when a number
is unavailable.

Report categories:

| Category | Meaning |
| --- | --- |
| matched_phone | One website phone match, without a conflicting exact name candidate. |
| whatsapp_only | A numbered WhatsApp entry has neither a phone nor an exact full-name candidate on the website. |
| website_only | The website record has no phone or full-name candidate in the selected groups. |
| review | Name-only, conflicting or ambiguous candidates need a person to decide. |
| review_unidentified | No phone or usable full-name candidate; insufficient evidence to label a gap. |

All website statuses are retained in the report, including Pending, Lapsed and
Rejected. A matched record is evidence of presence in the register, not evidence
of current paid membership. Review statuses before acting on the results. Missing
phone numbers or different spellings can create apparent website-only gaps;
review unidentified WhatsApp entries alongside them.

These files contain personal membership information and are ignored by version
control. Import telephone columns as text in spreadsheet applications to retain
leading zeros. Collection times are shown because snapshots may be from different
runs; refresh all selected groups before comparing current membership.

For Code of Conduct follow-up, a supplied register of confirmed signers is the
exclusion list. Pending membership status is not evidence that a person still
needs to sign. Review identity mappings before contacting unmatched WhatsApp
entries; different display names and missing website phones can hide signers.
The signer-mapping checklist's confirmed_whatsapp_phone values can establish
reviewed exclusions without editing the website records.
