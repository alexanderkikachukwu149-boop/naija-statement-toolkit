# Setup and recovery (experimental alpha)

The core uses Python standard library and Python 3.10+ syntax. The actual development and restored-package environment is Linux Mint, Python 3.12.3, GTK 3.24. A separate headless Debian 13/Python 3.13 environment was also tested for the core and refusal behavior. Other desktop platforms remain unverified. Always use the system Python when you want GTK with system PyGObject.

## Open the project

Clone the public repository or extract its source ZIP into a new folder. Do not overlay an existing checkout or a personal-data folder. In that folder:

```sh
python3 naija.py doctor
python3 naija.py demo
python3 naija.py gui
```

For a minimal machine-readable capability report, run `python3 naija.py doctor --json`. It prints only version and capability fields (no statement content, usernames, hostnames, paths or raw error strings). It takes no statement arguments and does not save or transmit the result.

The demo is fictional and does not call banks. CLI commands work without GTK. Use `python3 naija.py test` for core tests; optional tests clearly skip when an optional local extractor is absent. The full desktop smoke suite needs a graphical Linux session.

## Optional trusted Linux packages

On Ubuntu Noble-based Linux Mint, use the distribution's normal package manager if a feature is missing. Do not execute arbitrary install scripts or enable passwordless sudo.

- Desktop: `python3-gi`, `gir1.2-gtk-3.0`, `python3-gi-cairo`.
- Isolated PDF text/raster: `poppler-utils`, `bubblewrap`, `util-linux`. Linux user namespaces must be available; extraction refuses if the sandbox cannot start. Some hosted environments prohibit the restricted namespace even with all packages installed. The diagnostics and UI report this and disable PDF/OCR rather than weakening isolation.
- Offline English OCR: `tesseract-ocr`, `tesseract-ocr-eng`. These are optional, not bundled in the private source archive. The tested laptop uses verified distro-package bytes in a private user directory instead of running system install scripts.

Review package-manager changes before installing. No paid service, external AI or cloud API is needed. The toolkit never installs packages automatically.

## Optional application-menu shortcut

From the extracted project folder, run:

```sh
python3 desktop_launcher.py --dry-run
python3 desktop_launcher.py --install
```

This creates a user-local application menu entry pointing to this exact folder, not a system installation. It refuses to replace an existing entry. If you move the project folder, remove only the shortcut you created and create a new one after confirming its target. The launcher never downloads or executes external code and does not copy statements.

## Private recovery

Saved statement outputs, review journals, coverage JSON, category sessions, and private rule templates are not part of a synthetic source ZIP. Back these up separately on a trusted private storage location if you choose. The source snapshot does not include a database, user credentials, OCR binaries or real transaction data.

Keep a verified source archive with its checksum. After restoring to a new directory, run doctor, demo and tests, then open the fictional desktop sample. Do not assume the archive checksum signs or authenticates the software. Never overwrite a personal statement or expose financial reports publicly.

See [supported formats](supported-formats.md) and the [full guide](user-guide.md).
