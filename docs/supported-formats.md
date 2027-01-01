# Supported format and platform matrix

All implementation acceptance uses invented fixtures. A supported schema is not a verified provider integration.

| Source | Implemented and tested scope | Important limits |
| --- | --- | --- |
| CSV | Explicit split, signed, documented Bankstract normalized CSV profile; custom columns with ISO/DMY/MDY, comma/semicolon/tab and two number conventions | UTF-8 (with or without BOM), BOM-marked UTF-16 LE/BE, 20 MiB, 100,000 rows, explicit signs and currency; unfamiliar fields must be mapped or explicitly ignored |
| XML OFX / legacy QFX | Restricted posted checking/savings/money-market single-account statements | 20 MiB, 50,000 transaction limit, supported encodings only; no pending/card/investment/loan transactions, foreign currency overrides or correction instructions; account metadata not authenticity |
| Wallet-transfer CSV | Documented Access Bank WaaS intermediary layout with explicit wallet perspective | UTF-8/BOM-marked UTF-16; synthetic only; no API connection or retail bank statement certification; failed, conflicting or unrelated movements withheld |
| XLSX | Restricted selected sheet and table extraction | No legacy XLS, XLSM, formula calculation, external links or automatic provider layout detection |
| Readable PDF | Local isolated one-page extraction and explicit collection of up to 30 matching-header pages from one source version | 15 MiB per PDF, page numbering up to 500, selected ranges only; no arbitrary layout inference or complete-statement guarantee |
| Scanned PDF | Optional isolated English OCR of one clean page, original row preview, corrections and per-row plus coverage confirmation | 15 MiB, max 2200-pixel raster dimension, 300 reviewed rows, 20 columns; no unrestricted/handwritten/irregular recognition or guaranteed completeness |
| Currency groups | Explicit multi-currency mapped column, separate selected groups; 14 supported currency codes | No FX conversion or combined currency balance; no inferred currency |
| Accounting import bundle | Documented QuickBooks Online three-column signed CSV, source pointers, exact reconciliation report and local integrity check | Explicit bank account and currency, date order and duplicate acknowledgement; no credit-card import, dual-sided rows, three-decimal currencies, automatic posting or real QuickBooks certification |
| Reports | Private CSV and JSON, review evidence ZIP, user labels and trend reports | No encrypted storage, bank authentication, automatic posting or legal/accounting certification |

Exact supported currency set: NGN, USD, EUR, GBP, GHS, KES, ZAR, CAD, AUD, INR, JPY, XAF, XOF and KWD. JPY/XAF/XOF use zero decimal places; KWD uses three; the other listed currencies use two.

| Environment | Evidence |
| --- | --- |
| Linux Mint / Python 3.12.3 / GTK 3.24 | Verified local desktop and restored source archive tests |
| Linux CLI without GTK | Core uses standard library; optional PDF/OCR unavailable where local prerequisites are missing |
| Headless Debian 13 / Python 3.13 | Core and optional-feature refusal tested; no graphical display; PDF/OCR unavailable because restricted namespace cannot start |
| Windows / macOS / mobile | No verified native desktop packaging or platform-specific acceptance |
| Real bank/provider exports | No genuine original provider export validated |

A real inert namespace probe checks isolation before PDF/OCR is offered. Optional OCR also probes its English model within isolation. Missing prerequisites, unsupported formats and ambiguous/over-limit inputs fail closed rather than being approximated or sent to a cloud service. The source remains unchanged.
