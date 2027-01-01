#!/usr/bin/env python3
"""One entry point for the offline Naija Statement Toolkit development prototype."""
import argparse
import importlib
import sys
import tempfile
import subprocess
from pathlib import Path
from statement_toolkit import normalize,check_balances,summarize,load_mapping
from wallet_review import review_wallet,summarize_wallet
from xlsx_import import read_table,export_table

ROOT=Path(__file__).resolve().parent
VERSION="0.1.0-alpha"
COMMANDS={"csv":"statement_toolkit","wallet":"wallet_review","xlsx":"xlsx_import","compare":"statement_compare","ofx":"ofx_import","pdf":"pdf_import","group":"currency_groups","coverage":"coverage_review","accounting-export":"accounting_export","insights":"statement_insights","categories":"statement_categories","verify-pack":"evidence_pack",
          "gui":"toolkit_gui","wallet-gui":"wallet_review_gui","xlsx-gui":"xlsx_import_gui"}

def diagnostic_report():
    """Return a fixed, non-identifying capability report; never read statement files."""
    gtk={"library_available":False,"version":None,"display_ready":False}
    try:
        import gi
        gi.require_version("Gtk","3.0")
        from gi.repository import Gtk
        gtk={"library_available":True,
             "version":f"{Gtk.get_major_version()}.{Gtk.get_minor_version()}",
             "display_ready":bool(Gtk.init_check([])[0])}
    except (ImportError,ValueError,RuntimeError):
        # Do not expose exception text, which might include local paths.
        pass
    from pdf_import import extraction_status
    from ocr_pdf import ocr_status
    pdf_ready,_=extraction_status()
    ocr_ready,_=ocr_status()
    return {"schema_version":1,"toolkit_version":VERSION,
            "python_version":".".join(str(n) for n in sys.version_info[:3]),
            "gtk":gtk,"isolated_pdf_available":bool(pdf_ready),
            "offline_english_ocr_available":bool(ocr_ready),
            "statement_data_read":False}

def doctor(as_json=False):
    if as_json:
        import json
        print(json.dumps(diagnostic_report(),sort_keys=True,indent=2))
        return 0
    print("Naija Statement Toolkit",VERSION)
    print(f"Python {sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}")
    print("Core: Python standard library, no external runtime dependencies")
    try:
        import gi
        gi.require_version("Gtk","3.0")
        from gi.repository import Gtk
    except (ImportError,ValueError,RuntimeError):
        print("Optional GTK 3 interface not available; use CLI commands.")
    else:
        display=Gtk.init_check([])[0]
        print(f"Optional GTK {Gtk.get_major_version()}.{Gtk.get_minor_version()} library available; display {'ready' if display else 'not available'}")
    from pdf_import import extraction_status
    from ocr_pdf import ocr_status
    pdf_ready,pdf_reason=extraction_status();ocr_ready,ocr_reason=ocr_status()
    print("Optional isolated PDF text extractor:", ("available" if pdf_ready else "not available")+" — "+pdf_reason)
    print("Optional offline English scan OCR:", ("available" if ocr_ready else "not available")+" — "+ocr_reason)
    if not pdf_ready or not ocr_ready:print("CSV, supported spreadsheets and other core workflows remain available; no unsafe/cloud extraction fallback.")
    return 0

def demo():
    print("Fictional CSV — split amounts:")
    rows=normalize(ROOT/"examples/synthetic-split.csv","split","dmy")
    print(summarize(rows))
    print("Fictional CSV — custom mapping:")
    rows=normalize(ROOT/"examples/synthetic-custom.csv","custom","dmy",load_mapping(ROOT/"examples/synthetic-custom-mapping.json"))
    print(summarize(rows,check_balances(rows,"oldest-first")))
    print("Fictional European CSV — explicit semicolon, comma decimal, EUR:")
    rows=normalize(ROOT/"examples/synthetic-eur.csv","custom","dmy",load_mapping(ROOT/"examples/synthetic-eur-mapping.json"))
    print(summarize(rows,check_balances(rows,"oldest-first")))
    print("Fictional US CSV — explicit MDY, USD:")
    rows=normalize(ROOT/"examples/synthetic-usd.csv","custom","mdy",load_mapping(ROOT/"examples/synthetic-usd-mapping.json"))
    print(summarize(rows,check_balances(rows,"oldest-first")))
    print("Fictional wallet transfers:")
    print(summarize_wallet(review_wallet(ROOT/"examples/synthetic-waas.csv","DEMO-WALLET-A",True)))
    print("Fictional spreadsheet → CSV mapping:")
    with tempfile.TemporaryDirectory(prefix="naija-demo-") as d:
        p=Path(d)/"extracted.csv"
        export_table(read_table(ROOT/"examples/synthetic-workbook.xlsx","Fictional Statement",2,5,["Date"]),p)
        rows=normalize(p,"custom","iso",load_mapping(ROOT/"examples/synthetic-workbook-mapping.json"))
        print(summarize(rows,check_balances(rows,"oldest-first")))
        assert [r.origin_row for r in rows]==[3,4,5]
    print("All examples are fictional. No permanent reports or external connections were created.")
    return 0

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__,epilog="Run a command followed by --help for its own options.")
    p.add_argument("--version",action="version",version=VERSION)
    p.add_argument("command",nargs="?",choices=[*COMMANDS,"doctor","demo","test"],
                   help="csv, wallet, xlsx, GUI variants, doctor, demo, or test")
    p.add_argument("args",nargs=argparse.REMAINDER)
    a=p.parse_args(argv)
    if not a.command:
        p.print_help();return 0
    if a.command in COMMANDS:
        try:module=importlib.import_module(COMMANDS[a.command])
        except (ImportError,ValueError):
            if "gui" in a.command:
                print("GTK 3/PyGObject desktop support is unavailable; use the CLI.",file=sys.stderr);return 1
            raise
        if "gui" in a.command and not any(flag in a.args for flag in ("-h","--help")):
            from gi.repository import Gtk
            if not Gtk.init_check([])[0]:
                print("GTK is installed but no graphical display is available. Use CLI commands or run the GUI in your desktop session.",file=sys.stderr)
                return 1
        return module.main(a.args)
    if a.command=="doctor":
        dp=argparse.ArgumentParser(prog="naija.py doctor",description="Check local capabilities without opening statements.")
        dp.add_argument("--json",action="store_true",help="Print a versioned, non-identifying capability report")
        return doctor(dp.parse_args(a.args).json)
    if a.args:p.error(f"{a.command} does not accept extra arguments")
    if a.command=="demo":return demo()
    return subprocess.run([sys.executable,"-m","unittest","discover","-s","tests","-v"],cwd=ROOT).returncode

if __name__=="__main__":
    sys.exit(main())
