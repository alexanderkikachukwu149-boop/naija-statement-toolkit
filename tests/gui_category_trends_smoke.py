"""GTK trends, independent periods, source drilldown, stale comparison and full exports."""
import sys,csv,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from toolkit_gui import ToolkitWindow,ROOT
from gi.repository import Gtk
w=ToolkitWindow();w.show_all()
try:
    assert w.load_insights_demo();w.open_categories();p=w.pages["categories"]
    p.session.apply_rules(p.session.read_rules(ROOT/"examples/synthetic-category-rules.json"));p.render_all()
    p.stack.set_visible_child_name("trends");t=p.trends
    assert len(t.month_store)==10 and t.can_export() and w.can_export_current()
    p.search.set_text("Groceries");p.search_changed();assert len(t.month_store)==2
    with tempfile.TemporaryDirectory() as tmp:
        dest=Path(tmp)/"monthly.csv";p.export_preview(dest)
        with dest.open(newline="") as f:assert len(list(csv.DictReader(f)))==10
        p.search.set_text("");p.search_changed()
        t.stack.set_visible_child_name("compare");assert not t.can_export() and not p.save.get_sensitive()
        assert t.calculate() and t.metrics["out"].get_text()=="NGN +1,000.00"
        assert t.metrics["in"].get_text()=="NGN -500.00" and len(t.compare_store)==4 and p.save.get_sensitive()
        assert len(t.evidence_store)>0
        p.search.set_text("Groceries");p.search_changed();assert len(t.compare_store)==1
        dest=Path(tmp)/"compare.csv";p.export_preview(dest)
        with dest.open(newline="") as f:assert len(list(csv.DictReader(f)))==4
        t.a.set_active_id("2026-01");assert not t.can_export() and not p.save.get_sensitive()
        assert t.calculate()
        p.session.set_override(3,"Other");assert not t.can_export()
        p.render_all();assert t.comparison is None
        t.stack.set_visible_child_name("monthly");assert t.can_export()
        p.session.save(Path(tmp)/"session.json")
        w.set_module("statement");assert w.load_group_demo();w.open_categories()
        p.stack.set_visible_child_name("trends");assert len(t.report.periods)==1
        t.stack.set_visible_child_name("compare");assert not t.can_export() and not t.compare_button.get_sensitive()
finally:w.destroy()
print("GTK category trends: observed-month data, explicit comparison, source rows, all-result exports, label-change invalidation and one-month refusal passed.")
