# Market findings and adoption roadmap — 2027-01-01

This is a dated comparison of documented features and public reports, not a controlled head-to-head benchmark or an estimate of potential customers. The project is an experimental alpha with no genuine external user adoption established.

## Evidence and implications

| Source | What the source establishes | What to do |
| --- | --- | --- |
| [Bankstract](https://github.com/logickoder/bankstract) | Nigerian PDF/XLSX extraction, normalization, reconciliation, redaction and local API/library. | Do not claim Nigerian parsing is unique. Explore a documented, optional local adapter; preserve origin and validation status, no copying of unsupported bank layouts. |
| [StatementSift](https://statementsift.com/) and [layout dataset](https://statementsift.com/data/bank-statement-formats) | Browser-local conversions, row review, recurrence and export; its published compilation describes 97 bank layouts. Its own estimates are not independent tests. | Browser convenience and clear sample demos set a high bar. Investigate a fictional no-install preview; test independently sourced format specifications and keep attribution. |
| [StatementProof](https://bankstatementproof.com/) and [PyPI diagnostic description](https://pypi.org/project/statementproof/) | Source-linked PDF checks and privacy-conscious layout diagnostics. | Build fixed-field shareable compatibility summaries and explicit source-row evidence. Do not assume privacy alone differentiates us. |
| [Actual Budget import](https://actualbudget.org/docs/transactions/importing/) | Multiple formats, configurable mappings and transaction matching. [Historical report #6327](https://github.com/actualbudget/actual/issues/6327) described UTF-16/dates in a CSV; [#8464](https://github.com/actualbudget/actual/issues/8464) and [#8221](https://github.com/actualbudget/actual/issues/8221) report omitted legitimate similar transactions. These reports may be addressed in later versions. | Treat encoding and similar records as separate concerns. Preserve all rows and identify ambiguous matches without deleting. Build regressions against independently invented examples, not another user's data. |
| [QuickBooks supported CSV layout](https://quickbooks.intuit.com/learn-support/en-us/help-article/bank-transactions/format-csv-files-excel-bank-transactions-quickbooks/L4BjLWckq_US_en_US) | Documented three- and four-column import formats. | Build explicit downstream export profiles after review, including a row-count/total summary and source-to-export reconciliation. Test actual imports before claiming compatibility. |
| [NIBSS Digest, Dec 2026](https://nibss-plc.com.ng/wp-content/uploads/2026/12/NIBSS_Digest_2nd_Edition.pdf#page=127) | Reports approximately 11 billion NIP transactions in 2024, compared to approximately 5 billion in 2022. | Nigeria is a meaningful starting ecosystem. Payment volume is not addressable-market size, number of statements, conversion demand or proof of adoption. |

## Public repository snapshot (GitHub API, 2027-01-01)

| Repo | Stars | Forks | Created |
| --- | ---: | ---: | --- |
| [Actual Budget](https://github.com/actualbudget/actual) | 31,179 | 3,657 | 2022-04-29 |
| [statement2csv](https://github.com/ardalann/statement2csv) | 32 | 9 | 2016-09-28 |
| [Bankstract](https://github.com/logickoder/bankstract) | 1 | 0 | 2026-06-13 |
| [Local Bank Statement Converter](https://github.com/PriyanshuDangi/localbankstatementconverter) | 2 | 0 | 2026-03-06 |
| [bank_statement_parser](https://github.com/boscorat/bank_statement_parser) | 2 | 1 | 2025-06-29 |
| [Naija Statement Toolkit](https://github.com/alexanderkikachukwu149-boop/naija-statement-toolkit) | 0 | 0 | 2027-01-01 |

These counts are observation-time repository metadata, not active users or revenue. Actual is a broader budgeting product and not a like-for-like measure. Even technically mature specialist parsers can have very few GitHub stars; discovery and retention need their own work.

## Product focus and priority

**Suggested positioning:** offline statement-quality workbench: understand what changed, what is missing, and what is safe to export before relying on it in a ledger.

| Priority | Proposed improvement | Release acceptance |
| --- | --- | --- |
| P0 | BOM-marked UTF-16 CSV support (local candidate) | Fixed/custom/group/wallet workflows produce identical amounts, source row and duplicate flags in UTF-8 and UTF-16; invalid input refused. |
| P0 | Real-human first use and safe layout reports | Five consenting participants try fictional tasks without prompting; separately obtain opt-in, non-identifying original-format results where possible; no collection of statements. |
| P1 | Import-ready downstream CSV profiles | Explicit amount direction and currency, every exported or withheld row accounted for, exact source total comparison, fictional round trip and independent import verification before claims. |
| P1 | User-approved same-account candidate dispositions | Confirmed/rejected/unresolved choices bound to exact source snapshots and never overwrite source exports. |
| P1 | Format troubleshooting and documented adapter boundary | A report built from fixed non-identifying metadata only (no headers, raw records, path, names, dates or amounts by default). Golden fixture with invented data for each newly supported layout. |
| P2 | Zero-install fictional browser demo, cross-platform packages | No actual statement upload, no required subscription; publish only after approved deployment and documented platform tests. |

## Name

Keep **Naija Statement Toolkit** for the alpha. Its origin is memorable, but international users may assume it is Nigeria-only. Use a clear global descriptor on the README and release: “A local-first bank statement review toolkit, built in Nigeria.” Do not rename simply to chase discoverability.

A possible later neutral name is **Statement Workbench**. An initial public search did not establish an obvious exact competing financial brand; this is not trademark, domain, GitHub or package-name clearance. StatementLens, StatementCheck, StatementProof, StatementSift, StatementBridge and ReconcileKit already appear in nearby financial-product contexts; avoid collisions. Revisit only after international workflows and real-user feedback justify a global rebrand, with owner approval.

## Free discovery plan

1. README: show a missing-two-rows example and exactly how to run a fictional demo. Add a useful screenshot or short recording. Use accurate topics such as bank-statement, csv, reconciliation, python, offline-first.
2. Invite five real people (students who review transactions, bookkeepers, developers) to try the fictional task. Ask for a blocked step or missing format, not a star. Contact only with owner approval.
3. Prepare a short useful article: “Why a matching bank balance can still hide missing transactions.” Show the exact fictional example and link the open-source project. Consider relevant open-source/finance communities only where sharing is welcome; no spam or invented endorsements.
4. Once useful evidence is available, create brief setup and format guides, optionally a public static fictional demo, with consent before deployment.
5. Check [GitHub traffic](https://docs.github.com/en/repositories/viewing-activity-and-data-for-your-repository/viewing-traffic-to-a-repository) (14-day data), issues, forks, genuine contributor PRs, successful human tasks and retention. Time-stamped baseline on launch day: 0 stars, forks, open issues, recorded views or clones at initial observation; counts may update with delay. Views/clones are not distinct verified customers or proof of use. No fake downloads or stars, no paid marketing required.

First-month goals, not predictions: 5 real tasks attempted, 3 useful independent feedback reports, 2 supported format improvements, and at least one documented repeat workflow. Prioritize successful usage over vanity counts.
