"""Regression for the multi-account auditor acceptance gap, actual GTK actions."""
import sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import gi
gi.require_version("Gtk","3.0")
from toolkit_gui import ToolkitWindow,ROOT
from gi.repository import Gtk
def main():
    base=(ROOT/"examples/synthetic-bank.ofx").read_bytes()
    w=ToolkitWindow();w.show_all()
    try:
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);a=d/"a.ofx";a.write_bytes(base)
            def load(path):
                w.set_module("statement");w.nav_import();w.file.set_filename(str(path));w.file_changed()
                assert w.preview();w.open_compare();return w.pages["compare"]
            for name,data,blocked in [("same.ofx",base,False),("other-account.ofx",base.replace(b"FICTIONAL-ACCOUNT-DO-NOT-EXPORT",b"OTHER-FICTIONAL-ACCOUNT"),True),
                                      ("other-bank.ofx",base.replace(b"DEMO-FI",b"OTHER-FI"),True),("unknown.ofx",base.replace(b"<BANKID>DEMO-FI</BANKID>",b""),False)]:
                b=d/name;b.write_bytes(data)
                p=load(a);p.clear();assert p.capture("a");p=load(b);assert p.capture("b");p.confirm.set_active(True)
                if blocked:
                    assert not p.run.get_sensitive() and "blocked" in p.scope_label.get_text()
                    assert not p.preview() and not p.can_export()
                else:
                    assert p.run.get_sensitive() and p.preview()
                    expected="user_confirmation_only" if name=="unknown.ofx" else "source_metadata_agrees"
                    assert p.report.account_scope_status==expected
                    assert ("user confirmation only" in p.status.get_text()) if name=="unknown.ofx" else ("metadata agrees" in p.status.get_text())
    finally:w.destroy()
    print("GTK scoped OFX: same metadata allowed, different account or institution refused, absent scope disclosed; no token export.")
if __name__=="__main__":main()
