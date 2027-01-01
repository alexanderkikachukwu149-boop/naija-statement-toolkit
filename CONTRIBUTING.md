# Contributing to Naija Statement Toolkit

This project is an experimental open-source alpha; do not represent it as a certified bank integration. Contributions should solve genuine, documented problems and come with tests. We prefer small changes that owners can review and understand.

## Getting started

Python 3.10+ is sufficient for the core. Run the commands in README from a standalone checkout. The optional Linux GTK 3 windows use a system PyGObject installation; do not add a package solely to run the CLI. Run `python3 -m unittest discover -s tests -v`; use the documented GUI smoke tests on Linux where applicable.

## Proposing a format

- Link public documentation or describe a fictional schema. Never upload real statements, screenshots with transaction records, account identifiers, credentials, customer data, or recovery codes.
- Construct small, invented fixtures covering money direction, currencies, dates, reversals/failed records, duplicate references, missing balances, malformed input and non-overwrite behavior.
- Explain what is verified versus inferred. A normalized intermediary layout is not proof that a bank's original export is supported.
- Preserve all accepted source records or explicitly report unresolved/withheld records. Do not silently suppress transactions or infer accounting amounts. Use exact integer currency-specific minor units; never aggregate mixed currencies.
- Preserve the documented public behavior and add tests for changes. Explain intentional limitations in README.
- Keep dependencies minimal and avoid network calls, telemetry, secrets and paid services. No generated binary or unrelated dataset without review.
- A proposed change must be meaningful and honestly attributed. Do not manufacture contributions or activity.

The source is MIT licensed; contributions must be original or compatible with that license. Maintainers review releases, third-party material, and distribution scope. Use private vulnerability reporting for security concerns; never publish sensitive information.
