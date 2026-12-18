# 006: Person identity delivery

Requirement: 006 — project/requirements/features/006-personIdentity.md
Role: implement

Read the requirement and repository instructions before changing anything.
Stop and report if an open question in the requirement blocks an acceptance
criterion.

Deliver acceptance criteria 1–6. omf must not store person records or email
addresses; the website is the only authority for them. Keep the website
database read-only, require `--confirm` before writing any file, never link
people on name similarity alone, and keep phone numbers and emails out of logs.
Keep both CLI entry points aligned. Use fictional people in tests.

Verify with:

- pytest -q
- black --check main.py src tests
- python tests/runLinter.py
- git diff --check

Handoff with the files changed, a mapping of each acceptance criterion to its
evidence, the commands run and their results, and any assumptions or unresolved
items. Report any live-browser check separately from automated tests.
