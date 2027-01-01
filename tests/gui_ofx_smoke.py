"""End-to-end synthetic OFX sources through statement and journal workspace."""
import csv,json,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import gi
gi.require_version("Gtk","3.0")
from gi.repository import Gtk
from toolkit_gui import ToolkitWindow
from evidence_pack import verify_pack
def main():
    w=ToolkitWindow();w.show_all()
    try:
        assert w.load_ofx_demo()
        assert len(w.rows)==3 and w.metric_labels["net_movement"].get_text()=="USD 485.66"
        assert w.columns[0].get_title()=="OFX #" and not w.order.get_sensitive() and not w.date_format.get_sensitive()
        assert "Reported ledger USD 485.66" in w.status.get_text() and "Balances not verified" in w.status.get_text()
        w.nav_flagged();assert len(w.store)==2
        w.view.get_selection().select_path(Gtk.TreePath.new_from_string("0"))
        assert "OFX transaction #2" in w.row_detail.get_text()
        w.open_journal();p=w.pages["journal"];assert p.journal.snapshot.currency=="USD"
        p.view.get_selection().select_path(Gtk.TreePath.new_from_string("0"))
        assert "OFX transaction #2" in p.detail.get_text()
        p.record_decision(2,"follow_up","Fictional FITID review")
        with tempfile.TemporaryDirectory() as d:
            pack=Path(d)/"ofx.zip";p.export_pack_preview(pack);assert verify_pack(pack)["currency"]=="USD"
            w.back_button.clicked();out=Path(d)/"out.csv";w.export_preview(out)
            with out.open(newline="") as f:rows=list(csv.DictReader(f))
            assert len(rows)==3 and rows[0]["source_row_kind"]=="ofx_transaction_ordinal"
            summary=Path(d)/"summary.json";w.export_summary_preview(summary)
            assert json.loads(summary.read_text())["reported_available_balance"]=="480.66"
        assert w.load_qfx_demo() and w.metric_labels["net_movement"].get_text()=="EUR 90.55"
        assert w.load_demo() and w.columns[0].get_title()=="Line" and w.date_format.get_sensitive() and w.ofx_meta is None
    finally:w.destroy()
    print("GTK OFX/QFX: exact currencies, source ordinal, reported balance disclosure, journal/evidence integration, full exports, reset to CSV passed.")
if __name__=="__main__":main()
