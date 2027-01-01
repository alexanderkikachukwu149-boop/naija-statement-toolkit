# Release-readiness record

As of the category-period-trends checkpoint, exact local acceptance results were 183 unit tests, 18 desktop smoke checks, 29 fully passed scripted fictional workflows and one partial (arbitrary/poor-quality PDF recognition). The verified 145-file source archive restored successfully. These are historical checkpoint figures; the private-preview packaging checks are recorded separately when executed.

## Scope of the preparation

- Explicit source manifest; no Git history, local reports, credentials, unrelated projects, cached runtime files or optional OCR binaries in the preview.
- Deterministic ZIP build, per-file SHA-256 manifest, bounded verification without extraction, private no-overwrite output.
- Concise primary README, full technical guide preserved, platform matrix, setup instructions and a neutral first-use test sheet.
- Optional user application-menu shortcut with dry run and exclusive creation; no system-wide changes.

## Outstanding production-readiness gates

- Owner approved the MIT-licensed experimental public alpha and Xzelenskyy attribution. Future releases remain subject to review.
- Independent source review, genuine first-use trials, and genuine original provider samples with consent and sanitized evidence. Scripted tests are not independent customers or bank certification.
- Verify additional platforms and Python versions before claiming compatibility; Windows/macOS/mobile packaging not complete.
- GitHub private reporting is the intended vulnerability disclosure channel; review any future third-party material/license obligations.
- Protect private financial records and outputs. The source archive does not recover a user's private data or external package installations.

The private bundle is for local verification only. Embedded checksums check consistency of package contents, not the publisher's identity or authenticity.

## Build and verify the private package

```sh
python3 build_preview.py --output /path/to/new-private-preview.zip
python3 build_preview.py --verify /path/to/new-private-preview.zip --compare-source
```

The fixed manifest is explicitly maintained in `release_manifest.txt`. To include newly reviewed source, update that file deliberately; never glob personal or runtime files into the package. The verifier refuses extra entries, duplicate entries, unsupported entry types, invalid paths, inconsistent checksums and over-limit packages. A successful validation record for the exact ZIP is kept separately beside the archive; it is not a public release certificate.

### Clean-start portability gate
The exact original private preview was transferred by checksum to a separate Debian 13/Python 3.13 headless environment and opened under a fresh Linux Mint home with no user-local OCR engine. Core CLI tasks and the fresh-home desktop flow worked. Debian blocked bubblewrap namespace creation even though optional executables existed; its original diagnostics incorrectly reported availability and optional integrations failed. This patch checks an inert namespace operation and the OCR language model inside isolation, disables unavailable PDF/OCR actions, and refuses headless GUI startup with a clear message. It never relaxes isolation. These are machine tests, not independent human trials. The corrected 157-file checkpoint passed 196 local unit tests and 19 desktop checks; 29 of 30 scripted workflows passed fully, one partial. Headless Debian Python 3.12 and 3.13 each ran 190 tests, with eight optional capability skips and no failures. Human and real-provider validation remain outstanding.
