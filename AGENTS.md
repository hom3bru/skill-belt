# Skill Belt

This repository collects seven independently usable toolkits under `skills/`. Keep changes scoped to the relevant skill and preserve its declared authority, evidence and qualification limits. Private project profiles, machine settings, credentials and local session logs do not belong in this public collection. The owner is credited by name in the root `NOTICE.md` and `README.md`: keep those two lines, and keep the owner's name out of skill files, examples and defaults.

Run `python -B scripts/verify.py` before publishing changes. It uses standard-library Python checks and the seven toolkit suites; westack's authored JavaScript fixture needs Node.js 24. Do not weaken checks or rewrite receipts to hide failures. Update the affected byte manifest when intentionally changing a skill snapshot.

The distribution preserves existing ownership terms. Do not add or change a license without the owner's instruction. The repository's tests do not establish model effectiveness or native host enforcement.
