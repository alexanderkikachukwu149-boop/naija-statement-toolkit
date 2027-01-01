# Privacy and security

Naija Statement Toolkit is an offline local prototype. It does not connect to banks, accept login credentials, send telemetry or claim to authenticate a statement. No real financial records are needed for development or testing.

## Safe use

Treat incoming CSV/XLSX files as untrusted. Select only the intended table range and columns. The restricted XLSX reader rejects selected formulas, macros, external links, custom entity declarations and over-limit inputs; it is not a malware scanner or full spreadsheet engine. Use the normal OS protections. Do not open unexpected files or enable macros.

Financial totals are candidate movements and review hints only. Missing, rejected or withheld records are not zero-valued movements. No assurance of fraud detection, accounting correctness for all bank formats, or completeness is provided. Verify numbers against the original records.

Outputs are local and written as new files using a private same-directory temporary file, followed by an exclusive no-overwrite install. Supported filesystems must permit same-directory hard links. Original inputs stay untouched. Formula-looking untrusted text is escaped for spreadsheet import; review downstream tools' handling. Report narration and references may contain confidential data even when dedicated account fields are omitted. Keep exported files and mappings private.

## Reporting problems

Reproduce with a wholly fictional, minimal file and share only the behavioral description and sanitized test. For security issues, use GitHub private vulnerability reporting: https://github.com/alexanderkikachukwu149-boop/naija-statement-toolkit/security/advisories/new. Do not post real statements or exploit details publicly. Never include bank credentials, access tokens, private financial records or personal account identifiers in an issue.

## Release gate

Before any public distribution: review exact source files, test a separate restored copy, check all fixtures are synthetic, verify the intended license and publication scope with the owner, and document outstanding format/OS limitations. This is a working development prototype, not an independent security audit.

For PDF and OCR, the optional Linux tools run with bounded CPU, address space, files and output, in a restricted local namespace with no network or home mount. This is risk reduction, not a security audit. Scan recognition may be incomplete even with high confidence; check source rows and coverage separately. JSON annotations, evidence bundles and category rule descriptions may contain private data. A package checksum is not signature verification. Do not publish private financial outputs or rely on this alpha as a certified financial system.
