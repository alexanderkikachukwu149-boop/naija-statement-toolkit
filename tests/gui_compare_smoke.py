"""GTK synthetic end-to-end comparison: capture, navigate, compare, export."""
import csv
import sys
import tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import gi
gi.require_version("Gtk","3.0")
from gi.repository import Gtk,GLib
from toolkit_gui import ToolkitWindow,ROOT

def main():
    w=ToolkitWindow();w.show_all()
    def load(side):
        w.nav_import();w.profile.set_active_id("split");w.date_format.set_active_id("dmy")
        w.file.set_filename(str(ROOT/"examples"/f"synthetic-compare-{side}.csv"));w.file_changed()
        assert w.preview()
    try:
        w.open_compare();p=w.pages["compare"]
        assert w.active_page=="compare" and not p.capture("a") and not p.save.get_sensitive()
        load("a");w.open_compare();assert p.capture("a")
        a=p.slots["a"];assert len(a.rows)==6 and not p.confirm.get_active()
        load("b");w.open_compare();assert p.capture("b")
        assert not p.preview() and not p.save.get_sensitive()
        p.confirm.set_active(True);assert p.preview()
        assert len(p.store)==8 and p.metrics["aligned"].get_text()=="1"
        assert p.metrics["changed"].get_text()=="1" and p.metrics["ambiguous"].get_text()=="5"
        p.filter.set_active_id("changed");assert len(p.store)==1
        p.view.get_selection().select_path(Gtk.TreePath.new_from_string("0"))
        assert "Different: debit" in p.detail.get_text()
        with tempfile.TemporaryDirectory() as d:
            target=Path(d)/"comparison.csv";p.export_preview(target)
            with target.open(newline="") as f:rows=list(csv.DictReader(f))
            assert len(rows)==9 and sum(bool(x["a_source_row"]) for x in rows)==6
            assert sum(bool(x["b_source_row"]) for x in rows)==5
        report=p.report
        w.open_wallet_review();assert w.pages["wallet"].load_demo()
        w.open_compare();assert p.report is report and p.filter.get_active_id()=="changed"
        w.back_button.clicked();assert len(w.rows)==5
        w.open_compare()
        def cancel():
            for dlg in Gtk.Window.list_toplevels():
                if isinstance(dlg,Gtk.MessageDialog) and dlg.get_visible():dlg.response(Gtk.ResponseType.CANCEL)
            return False
        GLib.timeout_add(100,cancel);assert not p.capture("a")
        assert p.report is report and p.slots["a"] is a
        p.clear();assert p.report is None and not p.save.get_sensitive()
        assert p.load_demo() and len(p.report.entries)==9
        assert w.can_export_current()
    finally:w.destroy()
    print("GTK comparison: two captured source snapshots, explicit scope, exact reference differences, source evidence, full export, preserved navigation and cancellation passed.")

if __name__=="__main__":main()
