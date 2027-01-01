"""GTK user categories, explicit rule preview, override and exact restore."""
import csv,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from toolkit_gui import ToolkitWindow
from statement_categories import CategorySession
from gi.repository import Gtk
w=ToolkitWindow();w.show_all()
try:
    assert w.load_insights_demo()
    w.open_insights();w.open_categories();p=w.pages["categories"];assert w.active_page=="categories"
    assert p.metrics["unlabeled"].get_text()=="11"
    p.row_view.get_selection().select_path(Gtk.TreePath.new_from_string("1"))
    p.category.set_text("Subscriptions");assert not p.apply_rule_button.get_sensitive()
    assert p.preview_rule() and p.apply_rule_button.get_sensitive();assert "3 rows" in p.rule_hint.get_text()
    assert p.apply_rule();assert p.metrics["labeled"].get_text()=="3" and p.metrics["rules"].get_text()=="1"
    p.category.set_text("Entertainment");assert p.assign_row()
    assert p.session.assignment(3).label=="Entertainment"
    assert p.uncategorize_row();assert p.session.assignment(3).method=="manual_uncategorized"
    assert p.clear_override();assert p.session.assignment(3).label=="Subscriptions"
    with tempfile.TemporaryDirectory() as tmp:
        out=Path(tmp)/"session.json";p.session.save(out)
        assert p.session.dirty is False
        p.stack.set_visible_child_name("summary");p.search.set_text("Subscriptions");p.search_changed();assert len(p.summary_store)==1
        dest=Path(tmp)/"totals.csv";p.export_preview(dest)
        with dest.open(newline="") as f:rows=list(csv.DictReader(f))
        assert sum(int(r["row_count"]) for r in rows)==11
        p.stack.set_visible_child_name("rules");p.search.set_text("streaming");p.search_changed();assert len(p.rule_store)==1
        p.stack.set_visible_child_name("rows");p.filter.set_active_id("label:Subscriptions");assert len(p.row_store)==3
        dest=Path(tmp)/"labels.csv";p.export_preview(dest)
        with dest.open(newline="") as f:assert len(list(csv.DictReader(f)))==11
        p.session=CategorySession.load(p.session.snapshot,out);p.render_all()
        assert p.session.assignment(3).method=="user_rule"
        w.set_module("statement");assert w.load_group_demo();assert not p.can_export()
        w.open_categories();assert p.session.scope=="selected_currency_group" and p.metrics["labeled"].get_text()=="0"
        w.set_module("statement");w.group_select.set_active_id("USD");assert not p.can_export()
        w.open_categories();assert p.session.snapshot.currency=="USD" and not p.session.rules
finally:w.destroy()
print("GTK categories: explicit rule preview, override, uncategory, clear, exact restore, full exports and currency-group isolation passed.")
