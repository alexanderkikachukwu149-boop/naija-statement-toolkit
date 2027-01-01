# Pre-release review log — 2027-01-01

Scope: local developer review, not an independent third-party security audit or bank certification. No live account data accessed.

## Findings and fixes

1. XLSX-to-CSV handoff initially preserved the worksheet row only in the intermediate extraction, not its final normalized output. Added optional explicit `origin_row` mapping with positive worksheet bounds and duplicate-origin rejection. Keeps original worksheet row distinct from physical CSV source line.
2. Separate command-line tools made the entry point unclear. Added `naija.py`: single offline launcher for CSV, wallet, XLSX, their optional GTK interfaces, environment diagnostics, fictional end-to-end demo and unit tests.
3. Private no-overwrite output and failed-write cleanup verified; CSV row count capped. No automatic bank authentication, statement integrity guarantees, or settlement claims.
4. Independent software interoperability: existing LibreOffice, run headless in a temporary isolated profile, generated a new wholly fictional XLSX from CSV. Toolkit successfully extracted its two rows and exact values (100.00 inflow, 12.34 outflow). This is an independent **spreadsheet writer**, not an independent reviewer or real provider fixture.
5. Original source and provider boundaries remain explicit: source inputs untouched, exact NGN, wallet ambiguity withheld, restricted XLSX selected table only. No real provider original statement verified.

## Evidence

- 71 unit tests pass on Linux Mint/Python 3.12.3.
- Core is Python standard library; GTK 3.24 optional.
- Unified fictional demo runs core workflows without permanent user reports. Temporary test directories cleaned.
- Optional repeatable independent writer smoke: `python3 tests/office_interop_smoke.py` (only runs if LibreOffice installed; no installation).
- Do not remove stage gates for license, review, verification of synthetic-only public package, repository scope and publish approval.
