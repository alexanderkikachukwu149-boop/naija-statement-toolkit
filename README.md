# Naija Statement Toolkit

**Bank statement review, reconciliation checks and analytics — offline, without uploading files.**

Built in Nigeria for anyone working with supported financial exports. Naija Statement Toolkit is an offline-first Python application that converts supported statement formats into consistent, reviewable data. It helps identify possible duplicate transactions, compare exports, inspect coverage, and organize payments with user-created labels. It does not connect to banks, move money, provide accounting certification or upload your statements.

> **Experimental alpha · v0.1.0-alpha · MIT.** Built by Xzelenskyy. All bundled examples are fictional. Independent human testing and genuine original-provider format validation remain outstanding.

![Monthly insights using fictional transactions](docs/screenshots/insights-monthly.png)

## What you can do

| Task | Workflow |
| --- | --- |
| Read statements | Explicit CSV mapping (UTF-8 and BOM-marked UTF-16), restricted OFX/QFX, selected XLSX tables, readable PDF tables and optional local scan OCR |
| Check records | Exact amounts, duplicate hints, optional running-balance checks, independent coverage controls |
| Compare exports | Exact unique-reference comparison, account-scope safeguards, conservative unresolved match suggestions |
| Preserve evidence | Source row/page references, private review journal and reproducible evidence packages |
| Prepare accounting import | Signed three-column CSV plus separate source-row reconciliation report in a private ZIP; no automatic posting |
| Understand your money | Monthly gross movements, description groups, recurring debit candidates, user-created labels, category trends and period comparisons |
| Protect privacy | Local processing, no credentials, original files unchanged, no-overwrite exports, separate currency groups |

These are supported workflows, not evidence of integration with a particular bank. See the [supported-format and platform matrix](docs/supported-formats.md).

## Start in two minutes

On Linux, clone the project or [download the latest experimental source release](https://github.com/alexanderkikachukwu149-boop/naija-statement-toolkit/releases). Then open a terminal in that folder. Python 3.12.3 and 3.13 have been exercised; GUI support requires GTK. Try fictional examples first:

```sh
git clone https://github.com/alexanderkikachukwu149-boop/naija-statement-toolkit.git
cd naija-statement-toolkit
python3 naija.py doctor
python3 naija.py demo
python3 naija.py gui
```

The doctor command checks local capabilities, demo runs fictional examples without permanent reports, and gui opens the optional GTK desktop application. Skip the clone commands if you downloaded the source ZIP. The core needs only Python; the desktop, PDF and scanned-PDF features require separate optional local packages. Read [setup and recovery](docs/quickstart.md) for exact prerequisites and limitations.

In the desktop application:

1. Open **Fictional examples → NGN — monthly insights**, then preview.
2. Choose **Insights** to inspect monthly movements and recurring debit candidates.
3. Choose **Categories** to label a transaction or preview an exact matching rule.
4. Use **Check coverage** in the statement workspace to compare independent source controls.
5. Export a new report only when you have reviewed the source context.

Try the deliberately incomplete coverage example: equal net movement can hide a missing incoming payment and a missing outgoing payment. The toolkit retains all source rows and makes the missing evidence visible. A matching balance alone is not proof of completeness.

![Coverage checks detect omitted fictional offsetting movements](docs/screenshots/coverage-check.png)

## Command line

```sh
python3 naija.py --help
python3 naija.py csv --help
python3 naija.py compare --help
python3 naija.py coverage --help
python3 naija.py insights --help
python3 naija.py categories --help
python3 naija.py accounting-export --help
python3 naija.py test
```

See the [full user and technical guide](docs/user-guide.md) for format-specific commands, examples, controls and detailed restrictions. Other commands include wallet, xlsx, ofx, pdf, group, verify-pack and desktop entry points.

## Privacy and important limitations

- Money uses exact integer minor units and explicitly chosen date, currency and number conventions. Different currencies are never totaled together.
- Source rows remain unchanged. Possible duplicates are review hints, not a deletion decision. Coverage controls and matching balances are not proof of completeness or authenticity.
- Local OCR can misread or omit transactions. It supports bounded, clean English printed scans and requires explicit per-row review; arbitrary irregular scans, handwriting and unrestricted PDF conversion are not supported.
- User labels and recurring candidates are not confirmed subscriptions, income, expenses, tax classifications or payment instructions.
- Exports are private local files, **not encrypted**, and can contain sensitive amounts, descriptions, references or labels. Share only the minimum needed.
- The tested desktop platform is Linux Mint with GTK 3; the headless Debian 13/Python 3.13 core was also checked. Restricted cloud namespaces can disable both PDF and OCR even when binaries are installed. Windows/macOS/mobile desktop packaging and real-provider original statement compatibility remain unverified.

See [security and privacy](SECURITY.md) and the [release checklist](docs/release_checklist.md).

## Development and release readiness

The project uses fictional fixtures, reproducible unit/desktop tests and deterministic source packaging. The thirty simulated workflows are scripted acceptance tests, **not thirty actual customers**. No independent human acceptance trial or real-bank certification has been completed.

- [Product roadmap](docs/product-roadmap.md)
- [Market findings and adoption roadmap](docs/market-feedback-plan.md)
- [Release-readiness record](docs/release-readiness.md)
- [Fictional pilot instructions](docs/pilot-participant.md) and [facilitator record](docs/pilot-facilitator.md)
- [Fictional first-use trial scoring sheet](docs/first-use-trial.md)
- [Contribution rules](CONTRIBUTING.md)

## License and contributing

Licensed under [MIT](LICENSE). Contributions, bug reports and fictional format fixtures are welcome; read [CONTRIBUTING.md](CONTRIBUTING.md). Never upload a real bank statement, account identifier, financial screenshot or credential. Use [private vulnerability reporting](https://github.com/alexanderkikachukwu149-boop/naija-statement-toolkit/security/advisories/new) for security concerns. This project is not affiliated with any financial institution.
