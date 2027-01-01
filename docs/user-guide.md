# Naija Statement Toolkit — detailed technical guide

This guide preserves the feature-development explanations and examples. For the current support boundaries and optional dependencies, consult the [supported-format matrix](supported-formats.md) and [quickstart](quickstart.md).

An offline-first, Python utility for normalizing explicitly supported transaction CSV schemas, selected XLSX and text-PDF tables, and restricted OFX/QFX statements. **Local development prototype, not a publicly released banking product.**

It reduces manual spreadsheet work, preserves source rows and reports possible issues for review. It does not access banks, take credentials, determine accounting categories, authenticate statements, remove transactions, or verify that bank data are complete.

## Desktop experience

The optional native desktop workspace has a bespoke evergreen-and-brass visual system, one persistent navigation rail, a four-step statement workflow, collapsible import settings, source evidence inspectors, and a searchable action palette. Spreadsheet, statement and wallet previews stay in the same window; an explicitly exported workbook CSV can continue into column mapping without another file chooser. [See actual fictional demo screenshots and visual QA](desktop-design.md).

![Naija Statement Toolkit review dashboard (fictional data)](screenshots/review.png)

## One command-line entry point

```bash
python3 naija.py doctor
python3 naija.py demo
python3 naija.py gui
python3 naija.py test
```

The local development version is `0.1.0-alpha`. The fictional demo exercises the CSV parser, custom mapping, wallet reviewer and spreadsheet-to-mapping workflow using shipped fictional files only. One entry point also exposes `csv`, `wallet`, `xlsx`, `wallet-gui`, and `xlsx-gui`; e.g. `python3 naija.py csv --help`. Linux GTK is optional. See [pre-release review log](pre_release_review.md).

## Try it (Python 3.10+)

From the project folder:

```bash
python3 statement_toolkit.py examples/synthetic-split.csv /tmp/naija-clean.csv --profile split --date-format dmy
python3 -m unittest discover -s tests -v
```

Choose a new output filename if it already exists. The split example uses fictional data: four rows, total debits NGN 3500.50, credits NGN 10000.00, net NGN 6499.50, one possible duplicate. The duplicate remains in the output and totals.

## Supported formats

- **split (synthetic):** Date, Description, Debit, Credit, Reference. Exactly one positive amount per row.
- **signed (synthetic):** transaction_date, narration, amount, reference. Positive means inflow; negative means outflow.
- **bankstract (documented CSV layout; synthetic compatibility fixture):** date, narration, debit, credit, balance, reference, currency, has_time. Source: [Bankstract output documentation](https://github.com/logickoder/bankstract/blob/main/README.md#output). This is an independent reader of the documented layout, not a Bankstract installation or certification of any bank. Both debit and credit may be positive; each stays separate. Explicit NGN only. ISO date and HH:MM:SS, with T or space separator, and true/false time flag; false indicates midnight padding and exports as an empty time. Blank reported balances stay blank, not zero. It accepts the documented eight columns exactly; unfamiliar new columns fail closed pending review. No real Bankstract export has been tested yet.

Select date format explicitly: ISO YYYY-MM-DD, DMY DD/MM/YYYY, or MDY MM/DD/YYYY. The bankstract profile requires ISO timestamps. The tool rejects unknown headers, invalid dates, fractional kobo, zero movements, and inconsistent signs. Amounts use exact integer minor units (kobo for NGN); no float rounding. The legacy output schema is unchanged; the bankstract profile adds time, original time flag, reported balance and check fields. The source is never changed and an existing output is never overwritten. Text is escaped for spreadsheet formulas. UTF-8 CSV (with or without BOM) and UTF-16 LE/BE with BOM; unsupported or malformed encodings and decoded NULs are refused rather than guessed, maximum 20 MiB and 100,000 transactions. Reports are generated privately in the destination directory and installed atomically without overwriting. The filesystem must support same-directory hard links.

## Preview and optional running-balance checks

```bash
python3 statement_toolkit.py examples/synthetic-bankstract.csv --profile bankstract --date-format iso --preview --balance-order oldest-first
python3 statement_toolkit.py examples/synthetic-bankstract.csv /tmp/naija-bankstract-clean.csv --profile bankstract --date-format iso --balance-order oldest-first
```

Expected: six rows, NGN 3520.50 debits, NGN 10100.01 credits, NGN 6579.51 net, no duplicate hints. The deliberately inconsistent example gives 3 matching transitions, 1 mismatch (+NGN 0.01), and 2 non-checkable rows. A mismatch is a review warning, not a claim of fraud. The report preserves all rows including the one with a missing balance.

Only select a balance order if the statement's balances are continuous and row order is known, including within a day. Use `newest-first` for reverse chronological records. The check compares adjacent reported balances using previous balance + current credits - current debits; it does not establish the starting balance or detect all missing transactions. The first chronological row and gaps cannot be checked, and no check bridges missing balances. Banks may report balances for different account scopes (Bankstract documents an OPay-specific exception); leave checks off when the chain does not apply. No source records are rewritten when a mismatch is found. Output stays in source order. `balance_difference_ngn` is reported minus expected balance; blank means no check. Preview writes nothing, and an inconsistent result is a warning, not an automatic rejection or passing reconciliation.

## Optional Linux desktop preview

On Linux with GTK 3 and PyGObject already installed (verified on Linux Mint), run:

```bash
python3 toolkit_gui.py --demo
```

The demo loads only the fictional fixture. To review another CSV, choose the local file and explicit profile/date format, then Preview CSV. For Bankstract-style or custom mapped inputs with a reported balance, optionally select a known continuous balance order. A saved CSV contains every row from the reviewed snapshot; the table shows up to 100 rows. The window does not submit data, open a network connection, or save a file without you choosing Save reviewed CSV. Existing files are refused, even if selected through the save dialog. Without GTK, keep using the dependency-free CLI. Windows/phone UI isn't supported at this milestone.

Developer smoke test on an active Linux desktop:

```bash
python3 toolkit_gui.py --self-test
```

## Map a different CSV layout locally

Use **Custom column mapping** in the desktop preview, choose a local CSV, then click **Map columns…**. Choose exact date and description columns and either two debit/credit columns or one signed amount column (explicitly select the sign direction). Optional reference and reported balance stay separate. Select the statement currency and map its currency column or personally confirm every amount uses that currency. The tool requires confirmation of every unused column before allowing export; the original stays untouched. The resulting normalized report omits those explicitly ignored columns. Do not ignore status or account-perspective fields from payment processor or transfer feeds unless you have established that the data are already posted bank movements.

CLI example:

```bash
python3 statement_toolkit.py examples/synthetic-custom.csv --list-columns
python3 statement_toolkit.py examples/synthetic-custom.csv --profile custom --mapping examples/synthetic-custom-mapping.json --date-format dmy --preview --balance-order oldest-first
```

Expected fictional result: 4 rows, NGN 266.90 debits, NGN 1050.00 credits, NGN 783.10 net, 3 matching balance transitions and 1 not checkable (first row). The mapping lists one explicitly ignored column. Add a new output filename in place of `--preview` to save. To create a future mapping, use a local filename ending in `.mapping.json` (ignored by Git); copy the shape of the synthetic mapping. The JSON must list all ignored headers exactly. Use `"amount"` and `"positive_means": "credit"` or `"debit"` instead of the debit/credit pair when input amounts are signed. Use `"assume_ngn": true` instead of a currency column only when confirmed. Custom export records `currency_basis` so readers can tell mapped currency from user-confirmed NGN. Custom input supports three explicit date-only layouts, not arbitrary timestamp formats or mixed-currency movement. Header inspection reads only header names and does not create an output.

```bash
python3 toolkit_gui.py --custom-demo
python3 tests/gui_mapping_smoke.py
```

Evidence and limits of Nigerian export support: [format research](format_evidence.md).

## Review a documented wallet-transfer CSV separately

Access Bank's [WaaS documentation](https://waas-docs.accessbankplc.com/latest/transactions-%26-transfers/download-transactions/) describes a wallet API export with transaction reference, date, debit account, credit account, amount, status and narration. This is not a retail account statement. The Toolkit implements a separate, independently written local reviewer for this layout, tested only on fictional records. It does not call the API or request API credentials.

```bash
python3 wallet_review.py examples/synthetic-waas.csv --demo --confirm-ngn --preview
python3 wallet_review_gui.py --demo
```

Expected synthetic result: 11 source rows retained; 3 candidate movements, 8 withheld; candidate debit NGN 123.45, candidate credit NGN 1020.00, candidate net NGN 896.55. The report is deliberately **not** a bank balance or final reconciliation. The source lacks a currency column, so explicit NGN confirmation is required. A wallet identifier is matched as an exact opaque string (leading zeroes preserved); the user chooses the perspective locally. For a user-owned file, run without `--demo` and enter the wallet identifier at the hidden terminal prompt, or use the GTK reviewer. Do not enter a password, API token or credential. The identifier is not persisted or placed into the report.

- A successful record counts as a provisional movement only when the selected wallet is exactly one side of the transfer.
- Failed, unknown-status, unrelated and self transfers remain as review rows with blank candidate amounts.
- All rows sharing an identical repeated reference or conflicting reference are withheld, not deleted. This conservative rule is not a claim of fraud or a deduplication decision. Review them against the original source.
- The new CSV retains source row, date, reference, narration, source status and source amount, plus direction and review classification. Dedicated debit/credit account columns are intentionally omitted for privacy. References/narration may still contain private data, so do not share a report indiscriminately. No input rows are silently lost; malformed source files fail closed, and no output overwrites the original.
- Do not use this adapter as evidence of retail Access Bank support or actual settlement. The layout lacks balances, fees and settlement evidence. Source documentation and limitations are in [format research](format_evidence.md).

GTK smoke test:

```bash
python3 wallet_review_gui.py --self-test
```

## Import a selected XLSX table locally

Use the **Import XLSX spreadsheet…** button in the GTK toolkit, or launch the spreadsheet-import window directly. This restricted import supports standard, small `.xlsx` files only. It is **not** a PDF extractor, Excel calculation engine, XLS/XLSM reader, or certified Moniepoint importer. Moniepoint's official documentation says business exports can be Excel or PDF, but it does not establish a fixed workbook layout.

```bash
python3 xlsx_import.py examples/synthetic-workbook.xlsx --list-sheets
python3 xlsx_import.py examples/synthetic-workbook.xlsx --sheet "Fictional Statement" --header-row 2 --last-row 5 --excel-date-column Date --preview
python3 xlsx_import.py examples/synthetic-workbook.xlsx /tmp/naija-extracted.csv --sheet "Fictional Statement" --header-row 2 --last-row 5 --excel-date-column Date
python3 statement_toolkit.py /tmp/naija-extracted.csv --profile custom --mapping examples/synthetic-workbook-mapping.json --date-format iso --preview --balance-order oldest-first
python3 xlsx_import_gui.py --demo
```

Use an unused output path. Fictional proof: three selected worksheet rows (3–5), 7 source columns, three explicitly converted numeric Excel dates. The custom mapping gives NGN 12.34 debits, NGN 500.01 credits and NGN 487.67 net; 2 matching balance transitions and 1 not checkable. The intermediate CSV includes `__worksheet_row`, preserving a trace to the workbook row. The example mapping maps it to optional `origin_row` to preserve that trace in the final report too. Original row values must be positive unique Excel row numbers. `source_row` remains the physical ending line of the input CSV record, not the worksheet row. Keep the extracted file with the original.

**Important extraction boundaries**

- Select the worksheet and header/last data row manually. Only that contiguous range is extracted, not the whole workbook. Hidden rows and columns with values in the selected range are included, not skipped. Values beyond headers, merged cells in the range, blank data rows, errors and formulas in the selected range are refused. Worksheet row contents outside the selected range are not returned.
- Numeric date serials are converted only for explicitly named column(s) using the workbook's date system. Fractional serials and the fictitious 1900 leap day are rejected. Other numeric cells use exact decimal text, not binary floats. Numeric formatting/leading zeros cannot be recovered when stored as numbers; identifiers should be stored as text.
- Bounded ZIP/XML parsing rejects duplicate or unsafe member names, oversized parts/expansion, macros, external relationships, embedded active content and custom entity declarations. This is conservative offline parsing, not a general-purpose workbook security scanner. No workbook contents are executed; formula-like text is escaped in the extracted CSV.
- The original workbook stays unchanged and outputs use exclusive creation. No user files or exports belong in Git. The GUI shows up to 100 rows and 20 source columns; the exported CSV includes the whole explicitly selected table.

The included workbook is generated from fictional inputs by `tests/workbook_fixture.py`. Run `python3 xlsx_import_gui.py --self-test` on a supported Linux desktop.

## International files and the review dashboard

Naija is the project's origin, not a restriction on users. The custom mapping workflow supports 14 explicitly chosen currencies: NGN, USD, EUR, GBP, GHS, KES, ZAR, CAD, AUD, INR (2 decimal places), JPY, XAF and XOF (0), and KWD (3). This is a deliberately bounded set, not a global currency registry or recognition of every bank. [ISO 4217 maintenance agency](https://www.six-group.com/en/products-services/financial-information/market-reference-data/data-standards.html) and [minor-unit reference, excluding provider-specific exceptions](https://docs.adyen.com/development-resources/currency-codes/), checked 2027-01-01.

Choose the currency separately from date order (ISO, DMY or MDY), delimiter (comma, semicolon or tab) and number convention (period decimal with comma grouping, or comma decimal with period grouping). No inference from country, symbols or ambiguous dates. Exact integer minor units are used throughout. Ordinary imports require one specified currency. The explicit Group currencies workflow separates a mapped currency column into independent groups; no exchange rates are fetched or conversion performed. For a custom mapping select `statement_currency` and map the currency column, or explicitly confirm it using `"confirm_currency": true`. Legacy NGN mappings and output fields are unchanged; non-NGN output uses currency-neutral `debit_amount`, `credit_amount`, `net_amount`, `reported_balance_amount` and `balance_difference_amount`. Fixed NGN and wallet-specific importers stay NGN only.

```bash
python3 naija.py gui --eur-demo
python3 naija.py gui --intl-demo
python3 naija.py csv examples/synthetic-eur.csv --list-columns --delimiter semicolon
python3 naija.py csv examples/synthetic-eur.csv --profile custom --mapping examples/synthetic-eur-mapping.json --date-format dmy --preview --balance-order oldest-first
```

The EUR fixture has four distinct references (including leading zeros), semicolon separator and decimal commas. Expected net EUR 107.00, no duplicate hints, 3 matching adjacent balances and 1 first row not checkable. The USD fixture uses MDY dates and a deliberately repeated transaction; net USD 865.46 includes the duplicate, and one row has a balance mismatch and duplicate hint. Leading-zero references remain text in exported CSV bytes; when opening in other spreadsheet programs, explicitly import the reference column as Text.

### Desktop workflow

- Expand **Choose statement & import rules** to select a local file. Choose Custom column mapping, the delimiter and date format, then map columns, currency and number convention. Preview the interpreted records first.
- Save a reusable `.mapping.json` template containing only header labels and explicit layout conventions, never source paths or transaction values; load against a selected file and revalidate exact headers. Mapping templates can still reveal private header names: keep them local unless reviewed.
- The dashboard cards use full-snapshot totals and count distinct rows flagged for review. Search descriptions, references, dates and row numbers; filter duplicates, balance mismatches, money in or out, or rows needing review. Selecting a row shows its CSV line and original worksheet row (when mapped) and a reason. Filters only affect the displayed rows; they never delete or change the financial snapshot.
- **Save all rows** retains the complete report including duplicate flags. **Save totals only** produces full-snapshot aggregate CSV (or JSON) without narration/references. **Save issues** creates an explicitly labelled separate CSV with flagged row pointers, currency, status, difference and reasons, not a complete statement. Totals and issue values may still be sensitive. No implicit omission or deduplication happens in the main export.

CLI output example (choose a fresh destination):

```bash
python3 naija.py csv examples/synthetic-usd.csv /tmp/naija-usd-issues.csv --profile custom --mapping examples/synthetic-usd-mapping.json --date-format mdy --balance-order oldest-first --output-kind issues
```

Use `--output-kind summary` for a separate aggregate CSV/JSON. The default is full transaction export. All output paths refuse overwrite.

## Roadmap

1. Synthetic CSV prototype — implemented, regression tested.
2. Documented normalized CSV interoperability — Bankstract-style adapter implemented with fictional fixtures; real original bank format support remains unverified. Documented Access Bank WaaS wallet CSV review is implemented separately with a synthetic test set; not retail support. Restricted local XLSX table extraction is synthetic-tested; structured text-PDF tables are synthetic-tested, while scanned PDFs and real provider-specific statements remain unverified.
3. Column mapping preview, explicit amount/currency conventions, optional running-balance checks — no-write totals preview and opt-in checks implemented; custom mapping, reusable templates, 14 single-currency choices and regional conventions implemented; real-source validation remains.
4. Optional Linux GTK local preview implemented and smoke-tested; review dashboard with summary cards/search/filter/issue export verified; accessibility review, Windows/phone UI and broader first-user testing remain.
5. [Contribution rules](../CONTRIBUTING.md), [privacy and security](../SECURITY.md) and [release readiness checklist](release_checklist.md) prepared; independent review and real-user validation remain.
6. Publish standalone public repository only after owner review. Invite useful, genuine contributions. Do not include unrelated private projects or production customer data.

License: MIT, with owner-approved attribution to Xzelenskyy. No extra runtime packages, paid services, telemetry, banking APIs or network activity.


## Compare two exports (new)

Compare two independently previewed snapshots of the **same account, currency and debit/credit direction**. From Statement Review, preview the first source, open **Compare exports**, and click **Use current preview as A**. Import and preview the second source, return to Compare exports and capture B. Confirm the scope; compare. "Try fictional pair" exercises the workflow without any real data.

The workbench pairs only exact, case-sensitive, nonblank references that occur once in each selected export. It compares date, debit and credit; compares time or reported balance only when both contain them. It identifies differences, records present only in one selected file, ambiguous repeated references, and missing references. A paired entry accounts for two source rows; unpaired entries account for one. No fuzzy matching, balance certification, automatic reconciliation, or assertion that an absent record means lost money. Descriptions are searchable but not compared. The full report retains both source row pointers and worksheet traces, reference, currency and amounts. It omits description text; filenames and references can remain sensitive. Filters affect the view only, not export. Original files stay unchanged; all reports are private, exclusive new CSVs.

CLI example (fictional inputs only):

    python3 naija.py compare examples/synthetic-compare-a.csv examples/synthetic-compare-b.csv --a-profile split --a-date dmy --b-profile split --b-date dmy --confirm-same-account --preview

Replace --preview with a new output CSV path to write the complete report. Both sides support explicit custom mappings via --a-mapping/--b-mapping.

Run python3 tests/gui_compare_smoke.py on an active Linux GTK desktop; python3 tests/benchmark_compare.py on Linux for a synthetic performance benchmark. See [prioritized project roadmap](product-roadmap.md).

![Comparison workbench with fictional records](screenshots/comparison.png)


## Review journal and private evidence packs

Preview a statement, then choose **Review journal** (Ctrl+7). The journal binds to the exact normalized rows, balance evidence and explicit import recipe, including mapping. Select a source row and use **Edit decision** to record Not reviewed, Reviewed, or Needs follow-up, with an optional note. Review decisions are annotations only: original flags, values and totals never change. Source row and worksheet trace remain intact. The in-memory journal is preserved when switching views; replacing an annotated snapshot requires confirmation, and closing with unsaved annotations warns the user.

**Save journal** writes a new unencrypted JSON file (private mode on Linux) containing annotations, source-row pointers, the import recipe and a digest of normalized data/evidence, not raw transaction records or source paths. It does not overwrite existing files. To restore, preview the same normalized source using the same recipe, open the journal and choose Evidence actions → Restore journal. Changed rows, mapping, currency or balance evidence cause a mismatch refusal; invalid schema, duplicate keys, unknown rows, invalid dispositions, oversized notes or mismatched worksheet trace are rejected without replacing the open journal. This digest is a snapshot identifier, not a signed or original-file hash.

**Evidence actions → Create evidence pack** creates a private unencrypted ZIP:
- transactions.csv (complete normalized rows)
- totals.json (aggregate values)
- issues.csv (source issue row pointers)
- journal.json (annotations and recipe)
- README.txt (scope/privacy caveats)
- manifest.json (file sizes and SHA-256 hashes, snapshot metadata)

The package includes sensitive normalized descriptions, references, amounts, mapping headers and notes. It excludes the original file and does not upload anything. Save separately from your original and do not share unless appropriate. It does not overwrite files. Maximum 64 MiB uncompressed; if exceeded, export reports individually.

Use **Evidence actions → Verify ZIP** in the journal or run:

    python3 naija.py verify-pack path/to/evidence.zip

The verifier checks the exact entry list, size bounds, file hashes and consistent journal/totals metadata without extraction. This detects a corrupted/inconsistent bundle, not authenticity or financial correctness; the manifest is not signed. No encryption or cryptographic signature is currently implemented. Run python3 tests/gui_journal_smoke.py for a synthetic restore and evidence export check.

![Review journal on the running Linux desktop](screenshots/journal.png)


## OFX / QFX bank-statement imports

Choose an .ofx or .qfx file in Statement Review and select the OFX/QFX format. The file extension only selects the suggested profile; the parser verifies content. Two fictional examples are included in the examples menu (USD XML OFX and EUR legacy QFX).

Supported subset: one successful posted checking, savings or money-market bank statement; one explicitly stated CURDEF from the same 14 supported currencies; OFX 2.x-style XML in UTF-8/ASCII, or OFX 1.x-style SGML with an explicit supported header and ASCII/Windows-1252/UTF-8 character encoding. Transaction date, exact signed TRNAMT, FITID and name/memo are normalized. Debit/credit is determined by the amount sign, never by guessing from TRNTYPE. The parser preserves the posted calendar date and time/offset text where provided, without timezone conversion. Repeated FITIDs flag every affected source record; no transaction is dropped or applied to a ledger. Source row numbers are OFX transaction ordinals, not physical file lines, and are labelled in normalized and issue CSVs, comparison and journal UI.

Reported statement-level ledger and available balances, when present, are displayed separately and included in summary/evidence-pack metadata. They are not per-transaction balances or verified reconciliation. Account identifiers in the dedicated account aggregate are not exported; free-text name, memo and FITID can still contain sensitive content. Retain the original file.

The reader intentionally rejects unsupported element scopes, extra statement/message aggregates, non-success response status, credit-card/investment/loan/pending data, foreign-currency overrides, correction/reversal instructions, zero movements, invalid dates, unsupported encodings, malformed structures, DTD/entity declarations, and over-limit files. Recognized auxiliary dates/references/type fields and sign-on metadata are not normalized as separate financial records. There is a 20 MiB input limit, 50,000 transactions, 600,000 nodes and structural depth bound. No live bank connection, credential use, third-party package, XML external resource resolution or arbitrary SGML recovery. This is not complete OFX/QFX compatibility or certification of any real bank export.

CLI examples:

    python3 naija.py ofx examples/synthetic-bank.ofx --preview
    python3 naija.py ofx examples/synthetic-bank.qfx new-report.csv
    python3 naija.py ofx examples/synthetic-bank.ofx new-totals.json --output-kind summary

An OFX snapshot can enter Compare Exports, the Review Journal and an evidence package without a CSV conversion step. Comparisons still require explicit same-account, same-currency and same-sign-direction scope.

Reference: [FDX OFX Work Group and specifications](https://financialdataexchange.org/about-fdx/ofx-work-group/) and [OFX 2.2 Banking specification, statement transaction fields](https://financialdataexchange.org/common/Uploaded%20files/OFX%20files/OFX%202.2.pdf#page=225). The implementation and data fixtures are original restricted synthetic examples, not certified provider files.

![Fictional OFX import in Statement Review](screenshots/ofx.png)


## Match suggestions (explainable reconciliation assistance)

In **Compare & reconcile**, capture and compare two exports of the same account, currency and debit/credit direction as before. The **Exact comparison** tab retains the original report; the separate **Match suggestions** tab considers only originally unpaired rows. Choose an explicit 0–7 day window and select Find candidates.

A candidate must have the exact same debit AND credit amounts, not merely equal net or absolute amounts, within the chosen date difference. Unique references already paired by exact comparison are excluded, including pairs with changed fields. Repeated-reference and existing source-duplicate hints are withheld. One mutually unique candidate is merely a review suggestion; a row with competing possibilities remains ambiguous even when it has only one candidate but that candidate has several counterparts. No fuzzy description matching, automatic linking, deletion, changes to source data, balance certification or reconciliation claim. The suggestions are one finding per unresolved source row; a pair can appear from both sides. Show counts and up to three chronological example counterpart rows per finding rather than materializing every possible pair. The full suggestion CSV remains separate from the exact comparison report.

Try **Fictional examples → Reconciliation candidates**. The original synthetic demo has 12 source rows, two exactly aligned records and 10 unresolved-source findings (2 review candidates representing one reciprocal pair, 3 ambiguous, 2 no candidate, 3 withheld). The CLI equivalent is:

    python3 naija.py compare examples/synthetic-suggest-a.csv examples/synthetic-suggest-b.csv --a-profile split --a-date dmy --b-profile split --b-date dmy --confirm-same-account --preview --suggest-window 1

Replace --preview with a new output CSV path to write all suggestion findings. Run python3 tests/gui_suggestions_smoke.py on an active GTK desktop and python3 tests/benchmark_suggestions.py on Linux for a reproducible synthetic collision stress test. On the development Core 2 Duo laptop, 20,000 unresolved records (10,000 each side) counted 100 million possible same-amount/day pairs in 0.806 s for the suggestion stage, 33.3 MiB total process peak RSS; the algorithm did not enumerate all edges. This is only a synthetic benchmark, not an import-performance or real-data guarantee.

![Match suggestions in the streamlined comparison workspace](screenshots/suggestions.png)

## Synthetic acceptance simulations

See [the 30 fictional user workflow simulations](acceptance-30-user-simulations.md) for the complete results and identified limitations. Run the isolated harness on a GTK desktop with a new output path. These are scripted acceptance simulations, not real user feedback.

## Acceptance retest: document import, currency groups and comparison scope

- **Document import → PDF Table:** choose a readable page, inspect extracted text, explicitly select header/data lines and column starts, preview, and save an intermediate CSV for custom mapping. Collect up to 30 individually previewed pages from the exact same PDF version with matching headers to produce one CSV. Only collected ranges are exported; the app does not assert full statement coverage. PDF page and extracted text-line provenance are retained. Requires locally installed pdftotext, bubblewrap and prlimit; fails closed if unavailable. No OCR or automatic arbitrary-layout parsing. [Fictional PDF example](../examples/synthetic-statement.pdf).
- **Group currencies:** map the currency column and select Group currencies in Statement Review. Review and export each currency independently; no exchange rates, mixed monetary totals or cross-currency balance verification. CLI: `python3 naija.py group examples/synthetic-mixed.csv --mapping examples/synthetic-mixed-mapping.json --date-format iso --preview`.
- **Comparison scope:** conflicting known OFX account metadata prevents comparison, even if confirmed manually. Matching metadata still requires explicit same-account confirmation. CSV/PDF and missing metadata remain user-confirmed only. No ownership/authenticity certification or raw account identifiers in exported scope labels.
- [30 fictional workflows retested](acceptance-30-retest.md): 29 fully pass, one partial (PDF layout coverage); these are not real customer trials.

### Multi-page PDF example

Open `examples/synthetic-multipage.pdf` in Document import → PDF Table. On each page select header line 3 and last row 5, suggest/inspect starts, preview and choose Add previewed page. Save 4 collected rows, then apply the fictional PDF mapping in Statement Review. Expected net NGN 82.66; all four page/line references retained. Clear pages to begin a new collection. Changed source bytes, different sources, mismatching headers and duplicate pages are refused. Limits: 30 pages, 20,000 rows, 5 million selected characters. Scan OCR is a separate optional user-reviewed workflow; no automatic scanned-PDF claims.

```sh
python3 pdf_import.py examples/synthetic-multipage.pdf --selection-file examples/synthetic-multipage-selection.json --output new-extract.csv
```

![Multi-page collection review](screenshots/pdf-collection.png)

## Optional offline Scan OCR

Open Document import → Scan OCR. Choose a local PDF page or Fictional scan. The app rasterizes only the selected page, recognizes English printed words using Tesseract, shows original pixels and recognized positions, then allows explicit column selection. Review the original page and each selected row. Double-click to correct values (edits reset row and coverage confirmation). Save is disabled until every row and coverage are confirmed. The resulting CSV includes mandatory OCR provenance (`__pdf_method=ocr_reviewed`); this records the review declaration, not proof of authenticity or OCR correctness. Map using the fictional OCR mapping for the included sample.

This is a bounded one-page workflow: 15 MiB PDF, 2200-pixel maximum dimension, 300 rows, 20 columns, English printed text, no rotation/handwriting or guarantee of complete recognition. OCR confidence is not financial accuracy; compare amounts, dates, signs, references and omitted rows with the source. Irregular tables may require another export or manual transcription. Poppler and Tesseract run under separate bubblewrap namespaces with CPU, memory, output and time caps, no network or home mounted (only the exact engine and trained-data files). No fallback to cloud services.

Engine setup: install distribution packages `tesseract-ocr` and `tesseract-ocr-eng` from your trusted Linux package manager. The development laptop instead uses verified Ubuntu Noble package binaries and English data unpacked under its private user application-data directory (no root install; no maintainer scripts). The optional binaries/models are not bundled in the source archive. Tesseract 5.3.4 and English model 4.1.0-2 verified on this machine. [Official OCR documentation](https://tesseract-ocr.github.io/tessdoc/Command-Line-Usage.html) and [Poppler raster options](https://manpages.ubuntu.com/manpages/noble/man1/pdftoppm.1.html).

![Scan review](screenshots/ocr-review.png)

## Independent statement coverage checks

After previewing a file, choose **Check coverage** above Transactions. Enter only values obtained from the original source, not totals copied from the application. Available controls: transaction count, gross money in, gross money out, opening and closing balances (as a pair), and exact transaction-bearing PDF page numbers when every selected row has page provenance. Checks use the full selected snapshot (or selected currency group), even when the table is filtered. The result is one of differences found, limited checks agree, or supplied coverage controls agree. **None certifies statement completeness or bank authenticity.** Missing offsetting payments can leave opening and closing balances unchanged.

Try Fictional examples → NGN — missing rows / coverage, then Check coverage → Use fictional original controls. The complete fictional statement contains +500, −500 and −600; the incomplete extracted copy contains only −600 on page 2. Both net totals are −600 and the balances 10,000 to 9,400 agree. The new check shows 2 missing rows, NGN 500 missing on each gross side and missing page 1. These are controlled fictional examples, not a real customer's bank statement.

Save the reviewed comparisons as a private new JSON (restorable, recalculated against the same snapshot) or CSV (readable spreadsheet, not a restore format). They include aggregate finance values, not transaction descriptions or references. Editing controls, previewing another source or changing currency group clears the current result. The fingerprint identifies the normalized snapshot and recipe, not the authenticity of the original. CLI:

```sh
python3 naija.py coverage examples/synthetic-coverage-missing.csv new-coverage.json --profile custom --date-format iso --mapping examples/synthetic-pdf-mapping.json --controls examples/synthetic-coverage-controls.json
```

Use a new .csv destination for spreadsheet review, --preview for explicit local display, or --verify-report new-coverage.json instead of output and controls. Exit code 3 indicates one or more control differences (report still valid), 2 is invalid input/refusal, 0 means supplied checks agree (not necessarily complete). Expected control values must be independent text fields in the JSON. CLI controls use exact currency minor units and support explicit regional decimal styles. Group controls are available in the desktop interface.

![Independent original-statement coverage check](screenshots/coverage-check.png)

## Financial insights (observed statement movements)

Preview a statement, then select **Insights** in the workflow bar. The panel uses the whole normalized snapshot, or selected currency group, regardless of the main table filter. It has three views:

- Monthly movements: exact gross money in and out, net movement, number of rows and duplicate hints, with a visual comparison of the last twelve observed months. Missing months are not assumed to be zero or complete. The table includes the dates actually observed in the exported report.
- Money out by description: case/whitespace-normalized description groups, including dual-sided movements and duplicate hints. These are not merchant identification, expenses or accounting categories.
- Recurring candidates: identical description and exact debit-only amount observed once per month for at least three consecutive months, 25–35 days apart. Groups with duplicate hints or multiple same-group debits in a month are withheld. This is a candidate, not a confirmed subscription, contract or next-payment forecast.

Selecting any result reveals source transactions and references. Filter results by month or description; exports retain every relevant group, not just visible results. Monthly CSV contains aggregate financial values but no transaction descriptions/references; description and candidate reports may contain private text. Candidate export preserves every occurrence with original source location. No records are modified, deleted, posted, categorized as income/expense or converted between currencies.

Try Fictional examples → NGN — monthly insights: 11 fictional rows over three months, NGN 59,500.00 gross in, NGN 11,500.00 gross out, NGN 48,000.00 net; one recurring streaming-payment candidate (three NGN 1,000.00 debits).

```sh
python3 naija.py insights examples/synthetic-insights.csv new-monthly.csv --profile custom --date-format iso --mapping examples/synthetic-insights-mapping.json
```

Select --report outflows or --report repeats for separate CSV reports, or --preview to print aggregates locally without creating a file. No overwrite; report identifiers bind to normalized snapshot and recipe, not source authenticity.

![Monthly movement insights](screenshots/insights-monthly.png)

![Recurring debit candidates](screenshots/insights-recurring.png)

## User categories and reusable rules

Open a statement, choose Insights → Categories (or Find actions → User categories). By default every row is uncategorized. Choose a source row, enter your own label, and choose Label row. To assign the same label to matching transactions, select Preview rule, inspect the exact match count and preserved manual override count, then Apply rule. Rules match only identical case/whitespace-normalized descriptions, movement direction (money in, money out, or both) and currency. A manual label or explicit Uncategorize always overrides a rule; Clear override restores normal rule behavior. Conflicting rules are refused pending explicit removal.

Category totals include all selected rows, including uncategorized and duplicate hints. Click a category to inspect its source rows; transaction data and gross totals never change. No income, expense, tax, merchant or accounting classification is inferred. Search all matching rows, labels or rules; the screen previews up to 200, while exports retain all rows or groups. Save category session as a new private JSON to restore annotations only against the same normalized snapshot and recipe. Reusable rule templates may be loaded into another snapshot only after explicit preview and confirmation; manual overrides remain local to the exact source snapshot. Templates contain normalized descriptions and category labels, which can be sensitive. Reports contain amounts and source pointers but omit narration and transaction references. All files are local, new destinations only, and unencrypted.

Try the monthly insights example and explicitly load `examples/synthetic-category-rules.json`: 7 of 11 fictional rows labeled across three rules, 4 remain uncategorized; gross outflow remains NGN 11,500.00. No other real or fictional source is automatically labeled.

```sh
python3 naija.py categories examples/synthetic-insights.csv new-category-totals.csv --profile custom --date-format iso --mapping examples/synthetic-insights-mapping.json --rules examples/synthetic-category-rules.json
```

Use --report labels for source row annotations, --report session for restorable JSON, or --preview for local aggregate counts. Use --session instead of --rules to restore an exact snapshot's saved session. CLI rule application is explicit through the provided rule file.

![User-controlled labels and rule preview](screenshots/categories-labels.png)

![Category aggregate movements](screenshots/categories-summary.png)

## Monthly category trends and period comparisons

In User categories → Monthly trends, inspect monthly gross movement by your labels (including uncategorized rows). The first and last observed dates and source rows remain visible on selection. Missing months are not assumed to have zero activity. The comparison view requires two distinct observed months; it compares B minus A, shows gross money in, gross money out, net movement changes and the exact source rows under each user label. A zero category value means no selected rows with that label in the observed month, not proof of zero actual spending. Unequal observation ranges are shown, not annualized or forecast. Changing the category assignments or selected source invalidates an earlier comparison.

For the fictional monthly insights statement with the sample category rules, compare February 2026 to March 2026: gross in changes by NGN −500, gross out by +1,000 and net movement by −1,500. Transfers change by +2,500, groceries −2,000, subscriptions 0, and uncategorized gross out +500. All 11 source rows are retained. The reported periods are observed ranges, not certified full months.

Export complete monthly category CSV or the selected two-month comparison CSV. Searches affect the preview only. Reports store both the normalized statement fingerprint and the user-classification fingerprint, exact amounts and observed date ranges, but no raw descriptions or transaction references. Fingerprints are identifiers, not signatures, source authentication or encryption.

```sh
python3 naija.py categories examples/synthetic-insights.csv new-trends.csv --profile custom --date-format iso --mapping examples/synthetic-insights-mapping.json --rules examples/synthetic-category-rules.json --report trends
python3 naija.py categories examples/synthetic-insights.csv new-comparison.csv --profile custom --date-format iso --mapping examples/synthetic-insights-mapping.json --rules examples/synthetic-category-rules.json --report compare --month-a 2026-02 --month-b 2026-03
```

![Monthly category detail](screenshots/category-trends.png)

![Two observed month comparison](screenshots/category-comparison.png)


## Prepare a signed accounting import bundle

The toolkit can prepare a local ZIP containing `transactions.csv` in the documented QuickBooks Online three-column layout (Date, Description, Amount), a source-row reconciliation JSON and instructions. This does not log in to QuickBooks or post to a ledger. The layout is based on [Intuit's official CSV guide](https://quickbooks.intuit.com/learn-support/en-us/help-article/bank-transactions/format-csv-files-excel-bank-transactions-quickbooks/L4BjLWckq_US_en_US); no actual QuickBooks import has been independently verified.

The export is scoped to a confirmed bank account and its existing statement currency. Choose DMY or MDY explicitly. Incoming amounts are positive, outgoing negative. All selected rows, including possible duplicates, are exported once; filtering the desktop table never narrows the export. Dual-sided or zero rows are refused rather than silently netted. No currency conversion or rounding; currencies with three decimal places are refused in this initial target. Reported adjacent-balance mismatches (when checks supplied) and known desktop coverage differences block export. Absent coverage controls do not establish completeness. Credit cards and four-column target mapping are deliberately excluded until independently verified.

Fictional example, inspect first:

```sh
python3 naija.py accounting-export examples/synthetic-split.csv --profile split --date-format dmy --target-date dmy --confirm-currency NGN --preview
python3 naija.py accounting-export examples/synthetic-split.csv fictional-accounting.zip --profile split --date-format dmy --target-date dmy --confirm-currency NGN --confirm-bank-account --ack-duplicates
python3 naija.py accounting-export fictional-accounting.zip --verify
```

The example has four source rows including one possible duplicate, NGN 10,000.00 in, 3,500.50 out and 6,499.50 net. Acknowledge duplicate hints only after reviewing them; the app does not decide which transactions should eventually be posted. Extract the ZIP locally and select only the CSV in the destination application after you confirm the account settings. The separate report records source row/ordinal, original worksheet or PDF pointers where present, exact signed minor amounts, escaped descriptions, gross totals and a CSV hash. It does not prove the source was authentic or complete. The ZIP is unencrypted; keep it private and never post a real example publicly.

Desktop: in the reviewed Statement workspace, choose Export → Accounting import bundle (ZIP), set the target date order, confirm bank account/currency and acknowledge any duplicate hints. It exports the full selected snapshot, not the filtered table.
