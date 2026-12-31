# Westack Skills

This repository collects seven toolkits under `skills/`. Each works on its own, except that deep-dive's check-work review needs Carrier Pigeon. Keep changes scoped to the relevant skill and preserve its declared authority, evidence and qualification limits. Private project profiles, machine settings, credentials and local session logs do not belong in this public collection. The owner is credited by name in the root `NOTICE.md` and `README.md`: keep those two lines, and keep the owner's name out of skill files, examples and defaults.

Files under `skills/` are published copies. Change them through `public-build.json` and `public-overlays/`, as [docs/verification.md](docs/verification.md#updating-a-snapshot) describes. When a skill's version changes, update its row in the README table and in `docs/provenance.md`.

Run `python -B scripts/verify.py` before publishing changes. It uses standard-library Python checks and the seven toolkit suites; the Carrier Pigeon and deep-dive suites and westack's JavaScript fixtures need Node.js 24. Do not weaken checks or rewrite receipts to hide failures. Update the affected byte manifest when intentionally changing a skill snapshot.

The distribution preserves existing ownership terms. Do not add or change a license without the owner's instruction. The repository's tests do not establish model effectiveness or native host enforcement.
