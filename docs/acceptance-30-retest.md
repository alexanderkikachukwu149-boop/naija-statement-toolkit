# Thirty-user synthetic acceptance retest — 2027-01-01

These are fictional workflows executed against the app, not real customer feedback.
Baseline: 27 PASS, 1 PARTIAL, 2 GAP. Retest: 29 PASS, 1 PARTIAL, 0 GAP/FAIL.

| Case | Persona / goal | Baseline | Retest | Observation |
|---|---|---|---|---|
| 1 | Chidi — Find allowance spending and repeated debit | PASS | PASS | ₦20,000 in, ₦5,500 out, ₦14,500 net; one repeat flagged, 4 records retained. |
| 2 | Ada — Separate successful movements from failed/pending/repeated transfers | PASS | PASS | 2 candidate transfers, 8 withheld, ₦11,800 candidate net; all 10 preserved; wrong wallet warned and unconfirmed currency refused. |
| 3 | Léa — Import ambiguous regional dates and comma decimals | PASS | PASS | EUR 998.16, three actual DMY dates; wrong MDY rejected on invalid date. Ambiguous dates alone require user choice. |
| 4 | Daniel — Map expense-positive amounts and explicitly ignore category | PASS | PASS | Expense-positive mapping produces ₦7,500 net; missing direction refused. Category explicitly ignored, not silently inferred. |
| 5 | Musa — Prevent a combined mixed-currency total | PARTIAL | PASS | Mixed file grouped directly using mapped currency column; NGN 5,000.00 and USD 25.00 remain separate, each exported with original row trace. No combined total or FX. |
| 6 | Hana — Import whole-yen movements; refuse invalid precision | PASS | PASS | JPY 750 with no decimals; fractional yen refused instead of rounding. |
| 7 | Adaeze — Compare overlapping same-account statement exports | PASS | PASS | One aligned, one only A, one only B; 4 source rows in 3 findings; no false match. |
| 8 | Amaka — Trace changed receipt and posting date | PASS | PASS | ₦250 credit difference and shifted date each flagged precisely; no fee assumption. |
| 9 | Femi — Withhold multiple repeated-reference rows | PASS | PASS | All three repeated-reference source rows retained and withheld from suggestions; no deletion. |
| 10 | Zara — Resolve amount/date candidates without ambiguous pairing | PASS | PASS | ±1 day finds one mutually unique reciprocal pair, 3 ambiguities; ±0 removes the date-shifted candidate. |
| 11 | Chidi II — Reject false opposite-direction matches and mixed-currency comparison | PASS | PASS | Opposite directions not suggested; mixed currencies refused, no export. |
| 12 | Tola — Refuse accidentally comparing same source file | PASS | PASS | Same path and hard-linked same file both rejected. |
| 13 | Maya — Import XML OFX and identify repeat FITIDs with preserved timestamp | PASS | PASS | USD 485.66; two repeated FITIDs flagged, all three rows retained, timezone text and ordinal preserved. |
| 14 | Elias — Import legacy QFX with Windows-1252 characters | PASS | PASS | Legacy EUR QFX imported with intact Windows-1252 accent; EUR 90.55, two rows. |
| 15 | Nneka — Extract XLSX table and preserve worksheet trace | PASS | PASS | Three XLSX rows become NGN 487.67; worksheet rows 3/4/5 survive. Explicit extraction and mapping required. |
| 16 | Tomas — Protect account scope and avoid asserting global FITID identity | GAP | PASS | Multi-statement and pending OFX refused; different account/institution metadata blocked despite explicit confirmation, same metadata allowed. No identity token exported. |
| 17 | Nora — Import a bank statement supplied only as PDF | GAP | PARTIAL | Supported isolated text-table PDF now through import/export with page and line trace. Prose/irregular or scanned PDF still cannot reliably be converted automatically. |
| 18 | Salma — Preserve three-decimal KWD amounts, refuse invalid JPY precision | PASS | PASS | KWD 485.660 exactly; unsupported fractional JPY rejected rather than rounded. |
| 19 | Amara — Record review disposition without changing flags or totals | PASS | PASS | Reviewed annotation retained; source issue still flagged and USD 865.46 net unchanged. |
| 20 | Ngozi — Save and restore a journal in a fresh session | PASS | PASS | Saved journal restored in fresh actual window with exact fingerprint/recipe; notes restored without raw rows. |
| 21 | Tariq — Refuse restoring journal for a different source | PASS | PASS | USD journal refused for EUR snapshot; matching original successfully restored. |
| 22 | Lina — Export all rows while reviewing a filtered issue list | PASS | PASS | One visible issue, four full-export rows, one issue-only row and USD 865.46 totals. |
| 23 | Dayo — Create evidence ZIP and detect altered contained report | PASS | PASS | Six-part ZIP verified; modified report rejected. Integrity is not authentication; ZIP unencrypted. |
| 24 | Aisha — Refuse overwrites, preserve source, verify private file mode | PASS | PASS | Existing CSV/JSON/ZIP refused and bytes unchanged; new files mode 0600 on Linux. |
| 25 | Ife — Navigate with shortcuts, preserve selected issue and fit screen | PASS | PASS | Actual GTK controls fit 1280×800; filtered selection survived navigation, find actions worked; 4 rows exported. Scripted, not human accessibility validation. |
| 26 | Marisol — Save and reload a mapping template; reject wrong header | PASS | PASS | EUR 107.00 reproducible with local template; changed headers rejected. |
| 27 | Chinedu — Reject bad dates and contradictory debit/credit, recover safely | PASS | PASS | Bad date and double-sided split row refused; valid statement loads afterwards. |
| 28 | Nia — Run deterministic CLI candidate export and no-overwrite | PASS | PASS | CLI exit 0, 10 findings with correct status counts; duplicate destination rejected. |
| 29 | Elena — Safe CSV text and minimized totals report | PASS | PASS | NGN 75.00; formula-like text escaped, leading zeros preserved in CSV text, totals omit descriptions/references. |
| 30 | Kofi — Count crowded match candidates without materializing all edges | PASS | PASS | 20,000 unresolved records, 100 million possible edges counted, 100 preview rows, 20,000 full findings exported; total simulated workflow 5.94s, peak RSS 134.8 MiB. |

## Residual limitations
Structured selectable-text PDF tables can be reviewed with explicit page, column and row selection; scanned, irregular and narrative PDF layouts remain unsupported. Real bank format validation and independent human acceptance are still outstanding. Account metadata mismatch is refused, but metadata equality or user confirmation does not certify ownership. Mixed currencies are grouped separately without conversion or combined monetary totals.
