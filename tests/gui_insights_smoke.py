"""GTK insights: exact totals, drilldown, private export and stale snapshot refusal."""
import csv,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from toolkit_gui import ToolkitWindow,ROOT
from gi.repository import Gtk
w=ToolkitWindow();w.show_all()
try:
    assert w.load_insights_demo()
    w.review_filter.set_active_id("credits");w.render_rows();visible=len(w.store);assert visible<11
    w.open_insights();p=w.pages["insights"];assert w.active_page=="insights"
    assert p.metrics["net"].get_text()=="NGN 48,000.00" and p.metrics["repeats"].get_text()=="1"
    assert len(p.models["months"])==3 and len(p.evidence_store)==4 and w.can_export_current()
    p.views["months"].get_selection().select_path(Gtk.TreePath.new_from_string("2"));assert len(p.evidence_store)==4
    with tempfile.TemporaryDirectory() as tmp:
        out=Path(tmp)/"months.csv";p.export_preview(out)
        with out.open(newline="") as f:assert len(list(csv.DictReader(f)))==3
        p.stack.set_visible_child_name("outflows");assert len(p.models["outflows"])==4
        p.search.set_text("groceries");p.mode_changed();assert len(p.models["outflows"])==1
        path=Path(tmp)/"descriptions.csv";p.export_preview(path)
        with path.open(newline="") as f:assert len(list(csv.DictReader(f)))==4
        p.search.set_text("");p.mode_changed()
        p.stack.set_visible_child_name("repeats");assert len(p.models["repeats"])==1 and len(p.evidence_store)==3
        out=Path(tmp)/"candidates.csv";p.export_preview(out)
        with out.open(newline="") as f:assert len(list(csv.DictReader(f)))==3
        w.set_module("statement");assert len(w.store)==visible
        assert w.load_group_demo();assert not p.can_export()
        w.open_insights();assert p.report.scope=="selected_currency_group" and p.report.currency=="NGN"
        w.set_module("statement");w.group_select.set_active_id("USD");assert not p.can_export()
        w.open_insights();assert p.report.currency=="USD"
finally:w.destroy()
print("GTK insights: monthly chart, full filtered snapshot, source drilldown, all-mode export and currency-scope invalidation passed.")
