# Naija Statement Toolkit — 30 fictional user acceptance simulations
**Date:** 1 January 2027 · Linux Mint laptop · development checkpoint: clean-reconciliation-20270101-190636.zip

## Executive result

- 30 designed scenarios executed as isolated processes with fresh application windows or CLI runs.
- 27 fully passed (90% of the designed scenarios), 1 partial, 2 unmet user goals. No unexpected assertion failures or crashes.
- These are scripted synthetic simulations, not interviews, observed independent human sessions, real bank support certification or a measured customer success rate. Some scenarios deliberately reuse synthetic baseline statements for controlled comparison and restore checks; each scenario gets its own temporary working directory, distinct goal and fresh process.
- Five independent simulated-review perspectives designed six scenarios each; the actual application was exercised sequentially on the laptop, including GTK methods and controls in 29 scenarios and a CLI workflow in one. Some checks call the application's APIs directly; this is not unscripted manual usability or screen-reader testing.
- 86.92 seconds for the observed full simulation batch. Times are development-laptop observations, not performance guarantees.
- All inputs were fictional. No accounts, uploads of financial files, or real statements were used.
- PASS means the scoped goal and assertions succeeded, including correct protective refusals where that was the expected task. PARTIAL and GAP mean the broader user goal is not fully supported. Do not count them as successful user workflows.

## Full case-by-case results


| # | Fictional persona | Challenge | Outcome | Observed result | Time (s) |
|---:|---|---|---|---|---:|
| 1 | Chidi, Nigerian student | Find allowance spending and repeated debit | **PASS** | ₦20,000 in, ₦5,500 out, ₦14,500 net; one repeat flagged, 4 records retained. | 1.66 |
| 2 | Ada, Wallet user | Separate successful movements from failed/pending/repeated transfers | **PASS** | 2 candidate transfers, 8 withheld, ₦11,800 candidate net; all 10 preserved; wrong wallet warned and unconfirmed currency refused. | 1.63 |
| 3 | Léa, French student | Import ambiguous regional dates and comma decimals | **PASS** | EUR 998.16, three actual DMY dates; wrong MDY rejected on invalid date. Ambiguous dates alone require user choice. | 1.78 |
| 4 | Daniel, Campus freelancer | Map expense-positive amounts and explicitly ignore category | **PASS** | Expense-positive mapping produces ₦7,500 net; missing direction refused. Category explicitly ignored, not silently inferred. | 1.86 |
| 5 | Musa, Cross-border contractor | Prevent a combined mixed-currency total | **PARTIAL** | Correctly refuses mixed currencies; separate NGN 5,000 and USD 25 imports work. No built-in multi-currency split/FX view. | 1.41 |
| 6 | Hana, Exchange student | Import whole-yen movements; refuse invalid precision | **PASS** | JPY 750 with no decimals; fractional yen refused instead of rounding. | 1.58 |
| 7 | Adaeze, Charity treasurer | Compare overlapping same-account statement exports | **PASS** | One aligned, one only A, one only B; 4 source rows in 3 findings; no false match. | 1.75 |
| 8 | Amaka, Small-business bookkeeper | Trace changed receipt and posting date | **PASS** | ₦250 credit difference and shifted date each flagged precisely; no fee assumption. | 1.89 |
| 9 | Femi, Inventory clerk | Withhold multiple repeated-reference rows | **PASS** | All three repeated-reference source rows retained and withheld from suggestions; no deletion. | 1.77 |
| 10 | Zara, Independent contractor | Resolve amount/date candidates without ambiguous pairing | **PASS** | ±1 day finds one mutually unique reciprocal pair, 3 ambiguities; ±0 removes the date-shifted candidate. | 1.72 |
| 11 | Chidi II, Travel reimbursement clerk | Reject false opposite-direction matches and mixed-currency comparison | **PASS** | Opposite directions not suggested; mixed currencies refused, no export. | 1.67 |
| 12 | Tola, Audit trainee | Refuse accidentally comparing same source file | **PASS** | Same path and hard-linked same file both rejected. | 1.83 |
| 13 | Maya, US freelancer | Import XML OFX and identify repeat FITIDs with preserved timestamp | **PASS** | USD 485.66; two repeated FITIDs flagged, all three rows retained, timezone text and ordinal preserved. | 1.72 |
| 14 | Elias, German nonprofit treasurer | Import legacy QFX with Windows-1252 characters | **PASS** | Legacy EUR QFX imported with intact Windows-1252 accent; EUR 90.55, two rows. | 1.63 |
| 15 | Nneka, School finance assistant | Extract XLSX table and preserve worksheet trace | **PASS** | Three XLSX rows become NGN 487.67; worksheet rows 3/4/5 survive. Explicit extraction and mapping required. | 1.86 |
| 16 | Tomas, Multi-account auditor | Protect account scope and avoid asserting global FITID identity | **GAP** | Multi-statement and pending OFX refused safely. Different accounts are not independently identified when user incorrectly affirms same-account scope; no automatic merge. | 1.51 |
| 17 | Nora, PDF-only cardholder | Import a bank statement supplied only as PDF | **GAP** | Native PDF-only import unavailable. No false output, but this user's goal remains unsolved. | 1.46 |
| 18 | Salma, Kuwaiti merchant | Preserve three-decimal KWD amounts, refuse invalid JPY precision | **PASS** | KWD 485.660 exactly; unsupported fractional JPY rejected rather than rounded. | 1.39 |
| 19 | Amara, Internal-controls assistant | Record review disposition without changing flags or totals | **PASS** | Reviewed annotation retained; source issue still flagged and USD 865.46 net unchanged. | 1.73 |
| 20 | Ngozi, Nonprofit treasurer | Save and restore a journal in a fresh session | **PASS** | Saved journal restored in fresh actual window with exact fingerprint/recipe; notes restored without raw rows. | 2.85 |
| 21 | Tariq, Compliance reviewer | Refuse restoring journal for a different source | **PASS** | USD journal refused for EUR snapshot; matching original successfully restored. | 2.36 |
| 22 | Lina, Accountant | Export all rows while reviewing a filtered issue list | **PASS** | One visible issue, four full-export rows, one issue-only row and USD 865.46 totals. | 1.58 |
| 23 | Dayo, Evidence reviewer | Create evidence ZIP and detect altered contained report | **PASS** | Six-part ZIP verified; modified report rejected. Integrity is not authentication; ZIP unencrypted. | 1.87 |
| 24 | Aisha, Office administrator | Refuse overwrites, preserve source, verify private file mode | **PASS** | Existing CSV/JSON/ZIP refused and bytes unchanged; new files mode 0600 on Linux. | 1.57 |
| 25 | Ife, First-time laptop user | Navigate with shortcuts, preserve selected issue and fit screen | **PASS** | Actual GTK controls fit 1280×800; filtered selection survived navigation, find actions worked; 4 rows exported. Scripted, not human accessibility validation. | 2.77 |
| 26 | Marisol, European freelancer | Save and reload a mapping template; reject wrong header | **PASS** | EUR 107.00 reproducible with local template; changed headers rejected. | 1.9 |
| 27 | Chinedu, Office assistant | Reject bad dates and contradictory debit/credit, recover safely | **PASS** | Bad date and double-sided split row refused; valid statement loads afterwards. | 1.39 |
| 28 | Nia, Integration developer | Run deterministic CLI candidate export and no-overwrite | **PASS** | CLI exit 0, 10 findings with correct status counts; duplicate destination rejected. | 0.8 |
| 29 | Elena, Privacy-conscious treasurer | Safe CSV text and minimized totals report | **PASS** | NGN 75.00; formula-like text escaped, leading zeros preserved in CSV text, totals omit descriptions/references. | 1.65 |
| 30 | Kofi, Low-RAM developer | Count crowded match candidates without materializing all edges | **PASS** | 20,000 unresolved records, 100 million possible edges counted, 100 preview rows, 20,000 full findings exported; total simulated workflow 6.54s, peak RSS 132.5 MiB. | 8.21 |

## What actually worked
- Supported statement import, explicit mapping, regional formatting and exact currency precision. Wallet events are not blindly treated as booked cash.
- Exact reference comparisons, changed source values, competing match candidates and opposite-direction refusal. Original source rows remain available; no automatic merge.
- Journal restoration against the exact normalized snapshot, full exports under filters, private no-overwrite output and evidence ZIP integrity validation.
- Keyboard/palette routing and retained review selection in the scripted GTK test; existing laptop screen-sized UI.
- Stress case: 20,000 unresolved records, 100 million potential amount/date edges counted using bounded ranges; 100 displayed, 20,000 findings exported. 6.54 s total import/compare/suggest/export workflow, 132.5 MiB peak process RSS on this laptop. This is a synthetic collision workload, not general throughput or real-world user speed.

## Three outcomes that need work before a public release
1. **Account scope (case 16): high integrity concern.** Current same-account confirmation is enforced but user assertion alone cannot establish whether two OFX exports belong to the same account and institution. The synthetic different-account test with deliberately incorrect confirmation can still show matching unique FITID fields. No automatic merging occurs, but presentation must not imply verified identity when scope is unknown. Add a privacy-preserving account-scope check for supported OFX files or explicitly hold such pairs as scope-unknown. Do not publish raw account identifiers or unsalted reusable account hashes. For CSVs with no reliable identity metadata, keep clear human confirmation and scope labeling.
2. **Native PDF import (case 17): largest reach limitation.** A PDF-only user cannot use the current import flow. The tool refuses the file safely but fails the user's objective. Build a carefully bounded parser/interoperability path for documented fixtures, with isolation, exact amounts and provenance. Avoid claiming any current bank-specific PDF compatibility.
3. **Mixed-currency workflow (case 5): partial.** Separate single-currency exports work, but a multi-currency input must be separated manually. A future grouped import/review should retain independent currency totals and never combine currencies without explicit currency conversion scope. Protective rejection is correct today.

## Usability recommendations
- Clarify fixed NGN versus mapped international format, and make sign/date/currency choices more discoverable. Ambiguous dates that are valid in both orders cannot be guessed safely.
- Explain 'candidate movement', 'reviewed', reciprocal candidate counts, and full/export filter scope in a first-use task. Human review is not reconciliation, fraud detection or certified account balance.
- Reduce the required XLSX extraction-to-CSV intermediate save step when safe, allowing optional direct handoff that preserves worksheet trace.
- Add independent real-person usability trials with their own protected/redacted or synthetic documents; compare task completion and errors with existing workflows. This test run does not replace that milestone.
- Keep full evidence packs private; they are unencrypted, manifest checks are not signatures. Verify handling on additional operating systems and filesystems before public release.

## Reproduce
From the project root, on a local GTK desktop with DISPLAY/XAUTHORITY configured, run:

    python3 tests/simulate_30_users.py --output NEW-results.json

The script creates temporary synthetic inputs/results and removes them after each scenario; the specified output report contains observations only. The source datasets and workflow tests are separate from any private financial records. Under normal use do not point the output at an existing file.

Source baseline: clean-reconciliation-20270101-190636.zip, 76 allowlisted files; SHA-256 14d37b876747f88fa4359f2235b103e546a26f308f44888e19c4b2774826bf21. Prior baseline passed 125 unit tests and nine GTK smoke checks. Acceptance run added a reproducible harness and report, not financial feature changes.
