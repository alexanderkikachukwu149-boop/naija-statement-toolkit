"""Independent controls cover all rows, even with a filtered view."""
import sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from toolkit_gui import ToolkitWindow,ROOT
from gi.repository import Gtk
w=ToolkitWindow();w.show_all()
try:
    assert w.load_coverage_demo()
    assert w.metric_labels["net_movement"].get_text()=="NGN -600.00"
    w.review_filter.set_active_id("credits");w.render_rows();assert len(w.store)==0
    dlg=w.coverage_dialog();assert dlg is not None
    try:
        dlg.set_inputs({"opening_balance":"10000","closing_balance":"9400"});assert dlg.calculate()
        assert dlg.report["status"]=="limited_checks_agree"
        assert w.coverage_badge.get_text()=="Limited checks agree"
        assert dlg.load_fictional_controls() and dlg.report["status"]=="differences_found"
        assert w.coverage_badge.get_text()=="Coverage differences"
        assert len(w.store)==0 and len(dlg.store)==5
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"coverage.json";dlg.export_preview(out)
            dlg.entries["row_count"].set_text("1");assert not dlg.save.get_sensitive() and w.coverage_report is None
            assert dlg.load_preview(out)["status"]=="differences_found";assert dlg.save.get_sensitive()
    finally:dlg.destroy()
    assert w.load_group_demo() and w.coverage_report is None
    dlg=w.coverage_dialog()
    try:
        dlg.set_inputs({"row_count":str(len(w.rows))});assert dlg.calculate()
        assert dlg.report["scope"]=="selected_currency_group"
    finally:dlg.destroy()
    w.group_select.set_active_id("USD");assert w.coverage_report is None
    assert w.coverage_badge.get_text()=="Coverage not checked"
finally:w.destroy()
print("GTK coverage: offsetting omissions, filtered-view isolation, private restore, group invalidation passed.")
