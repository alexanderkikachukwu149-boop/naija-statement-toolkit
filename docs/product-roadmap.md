# Naija Statement Toolkit — product roadmap

## North star

Make financial exports inspectable, reproducible and portable before they reach a ledger. Nigeria-first identity, globally useful currencies and formats. Offline by default, low-resource, no mandatory account or subscription. This is a statement evidence tool, not a bank, tax adviser, fraud detector or replacement for an accounting ledger.

A GitHub star count is an outcome, not a feature. No star target, contributor count, grant or developer offer is guaranteed.

## Competitive reality (2027-01-01)

- [Bankstract](https://github.com/logickoder/bankstract/blob/main/README.md) already extracts original Nigerian PDF/XLSX layouts and provides validation/redaction. Do not pretend naive bank CSV parsing is unique or invent supported formats.
- [Actual Budget](https://actualbudget.org/docs/transactions/importing/) already implements configurable imports and reconciliation, [rules](https://actualbudget.org/docs/budgeting/rules/) and transfers. Do not build a second personal budget suite.
- [GnuCash](https://wiki.gnucash.org/docs/C/gnucash-manual/trans-import.html) offers transaction import matching. We should complement downstream bookkeeping systems rather than replace them.

Hypothesis: a fast, deterministic evidence and exception-review workspace for imperfect bank exports, with human-controlled mapping, transparent source row traces, private reports and no automatic data loss. Validate this proposition with real prospective users using fictional examples before expanding.

## Verified foundation
- [x] Explicit CSV formats and custom reusable column mapping, 14 currencies and regional date/decimal conventions.
- [x] Restricted XLSX extraction with source worksheet rows.
- [x] Separate wallet review with withheld rows and explanations.
- [x] Unified Linux GTK desktop, guided workflow, search, filters, source evidence and safe export.
- [x] Two-export comparison: exact unique reference pairing, changed fields, one-sided records, repeated references and missing-reference findings; every row accounted for; separate report file.
- [x] Comparison CLI and desktop panel; synthetic cases and bounded performance benchmark.
- [x] Explicit unresolved-source amount/date match suggestions, mutual uniqueness and ambiguous/withheld conditions, separate report, collision-stress benchmark. No auto pairing.
- [x] Bounded OFX/QFX bank input (XML and legacy SGML subset), direct statement/journal/comparison/evidence integration. Synthetic USD/EUR verification; no live provider certification.
- [x] Review journal and private evidence ZIP: explicit user annotations, source-bound restore, SHA-256 file manifest, bounded integrity verification without extraction. No encryption or signature; original files remain separate.

## Prioritized follow-on milestones (not yet implemented)
1. **Review journal and evidence bundle follow-on.** The first slice is implemented. Next: independently validate archive interoperability, improve review workflow based on first-use tests, and evaluate explicit encrypted storage without relying on homemade cryptography. Never mark a balance verified merely because a reviewer clicked a button.
2. **Format ecosystem.** The first restricted OFX/QFX slice is implemented. Add further documented formats one at a time, trusted parser interfaces, explicit schema versions and fictional golden fixtures. Native PDF extraction is a separate project with untrusted-document isolation, provenance and format tests; consider compatible upstream interoperability rather than copying another project's code. No claim of real bank coverage until appropriate samples and permission.
3. **Evidence-safe reconciliation assistance.** The bounded same-account exact-amount/date candidate slice is implemented. Next: user-confirmed candidate dispositions with evidence while preserving the exact comparison and all source rows. Later separate cross-account transfer and processor/settlement workflows; fees, pending and booked records must stay distinct. No automatic fuzzy merging or silent deletion.
4. **Analytics that explain the data.** Monthly cash movements, repeat-payment candidates, category rules with user overrides, period comparisons and source-linked charts. Separate transfers and credits from income; no automatic tax classifications or unsupported financial advice. Keep single-currency amounts exact; no combined currency totals without explicit FX evidence.
5. **Developer experience.** Stable Python API and machine-readable schemas, structured diagnostics with no private content, deterministic CLI output, format test harness, versioned examples, CI on supported Python versions, cross-platform packaging and documented contribution workflow. Verify distribution signatures/checksums and independent source review; no release before owner approves license and identity.
6. **User adoption.** Five first-use tests with fictional statements, document observed failures, measure time from sample to useful report and improve onboarding. Publish an honest small release with screenshots, GIF/demo, installation and supported-format matrix only after approval. Welcome genuine issues and contributions; no artificial stars or manufactured activity.

## Release gates
See [release checklist](release_checklist.md). Preserve exact integer amounts, explicit scope, no destructive writes, reproducible tests, original source trace, documented supported platforms. Windows/macOS/mobile packaging and independent validation of real provider files remain unverified; restricted local PDF extraction is synthetic-tested. Keep this repository standalone.

## Acceptance findings (2027-01-01)

[Thirty fictional user workflow simulations](acceptance-30-user-simulations.md): 27 passed, 1 partial, 2 unmet goals. Prioritize account-scope verification and PDF-only workflow, then a safer multi-currency grouped intake without combined totals. Real human first-use testing remains outstanding.

## 2027-01-01 acceptance retest checkpoint
- Verified synthetic account-scope refusal, explicit mixed-currency grouping, and bounded text-PDF table import.
- 29/30 fictional workflows fully passed; PDF remains partial. No public release or real-provider certification.
- Outstanding: independent human trials, scanned/irregular PDF handling, international real-export validation, release readiness.

### Multi-page PDF collection checkpoint
- Explicitly collect matching-header ranges from one exact source version; source page/line retained.
- Reject duplicate pages, changed PDF bytes or different headers; no scanned PDF support.
- Fictional two-page file and CLI recipe included.

### Optional offline scanned-PDF review
- Clean fictional image-only English PDF recognized locally, with row-level corrections and confirmation plus coverage acknowledgement.
- OCR provenance carried through normalization, comparison, suggestions and journal.
- Still not arbitrary layout, handwriting, OCR completeness or provider certification.

### Independent coverage controls
- Compare independent count, gross in/out, balance movement and transaction-bearing PDF pages to full selected snapshot; disagreeing offsetting omissions demonstrated.
- Local JSON restore and readable CSV export, exact integer amounts, no overwrite, grouped scope, and no certification claim.
- Real-source completeness and actual human usability remain unverified.

### Statement insights
- Monthly gross movement chart and exact totals, normalized description outflow grouping, conservative recurring debit candidates, source row drilldown, filters and separate private CSV exports.
- No income/expense classification, no automatic payment, no missing-month assumptions, no confirmed subscription or forecast.
- Category rules with user overrides, real-source validation and independent human trials remain outstanding.

### User-controlled categories
- Explicit source-row labels, manual uncategorized/override precedence, exact normalized description/direction/currency rule preview and reusable templates.
- Snapshot-bound session restore, complete category summaries and separate row-label CSV, no automatic accounting classifications or monetary changes.
- Real independent first-use validation and cross-platform release packaging remain outstanding.

### Monthly category trends and period comparisons
- Observed monthly groups, explicit two-distinct-month B minus A gross/net movements, category/source row drilldown and all-result CSV. Exact source and category assignment fingerprints included.
- Missing months refused, unequal observed ranges disclosed; absent category means no matching rows, not proven absence of spending. No forecasting or accounting classification.
- Next: release readiness, independent source review, real first-use trials, compatibility and distribution packaging.

### Private release preparation
- Concise entry README, detailed guide, explicit supported-format/platform matrix and neutral first-use trial sheet.
- Private deterministic preview packaging and optional local launcher. Historical private-stage checkpoint. The subsequent public alpha is MIT licensed; independent human trials are still outstanding.


### Format accessibility and discovery follow-on

- Historical user-reported UTF-16 import friction motivated strict BOM-marked UTF-16 LE/BE support for fixed/custom/group/wallet CSV, with identical row results and no source rewrites; ambiguous unmarked UTF-16 and invalid encodings are refused.
- [Market findings and adoption roadmap](market-feedback-plan.md) prioritizes evidence-first workflows, import-ready exports, safe format contribution, and genuine human testing over broad feature claims or artificial stars.
- The published alpha remains unchanged until the new feature branch is reviewed and approved.


### Accounting import preparation (first target)

- Documented QuickBooks Online signed three-column CSV plus separate row-trace and reconciliation report bundled locally.
- All selected rows retained; exact gross in/out and net, explicit date order, destination currency/bank-account confirmation and duplicate acknowledgement. Reject dual-sided/zero rows, mismatching known balance evidence, known desktop coverage differences and unsupported precision; no conversion.
- CSV hash, trace and totals verification without extraction; private no-overwrite ZIP. Actual downstream QuickBooks import and four-column/card exports remain unverified.
- Next: independent fictional target-import validation; alternative target templates only with documented semantics.


### Desktop experience polish

- Focused first-use screen with direct fictional example, document import and explicit settings; visual review status and grouped export menu.
- Selected statement row now opens its exact journal evidence without auto-annotation or silent rebinding; chosen row view and prior annotations remain intact.
- Compact, resizable insight results/evidence split measured within the laptop display; actual fictional screenshots and GTK regressions included.
- Real first-use testing, screen-reader review and more desktop platforms remain outstanding.
