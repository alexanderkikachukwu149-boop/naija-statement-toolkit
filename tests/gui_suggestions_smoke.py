"""Check candidate-rich workflow, routing and reset through the real GTK app."""
import csv,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import gi
gi.require_version("Gtk","3.0")
from gi.repository import Gtk
from toolkit_gui import ToolkitWindow
def main():
    w=ToolkitWindow();w.show_all()
    try:
        w.open_compare();p=w.pages["compare"]
        assert p.load_suggestion_demo() and p.result_stack.get_visible_child_name()=="suggestions"
        q=p.candidates;report=p.report
        assert q.metrics["candidate"].get_text()=="2" and q.metrics["ambiguous"].get_text()=="3"
        assert len(q.store)==10 and w.can_export_current()
        q.filter.set_active_id("ambiguous");assert len(q.store)==3
        q.view.get_selection().select_path(Gtk.TreePath.new_from_string("0"))
        assert "possible counterparts" in q.detail.get_text()
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"suggestions.csv";q.export_preview(path)
            with path.open(newline="") as f:rows=list(csv.DictReader(f))
            assert len(rows)==10 and sum(r["finding"]=="candidate" for r in rows)==2
        # Route Ctrl+E to the visible result, not exact comparison.
        calls=[];q.save_dialog=lambda *_:calls.append("suggestions");w.export_current();assert calls==["suggestions"]
        p.result_stack.set_visible_child_name("exact");assert p.report is report
        p.result_stack.set_visible_child_name("suggestions");assert q.filter.get_active_id()=="ambiguous"
        q.window.set_value(0);assert not w.can_export_current() and q.result is None
        q.preview();assert q.metrics["candidate"].get_text()=="0" and w.can_export_current()
        p.source_panel.set_expanded(True);assert not w.can_export_current()
        p.source_panel.set_expanded(False);assert w.can_export_current()
        p.clear();assert p.report is None and q.result is None and not w.can_export_current()
    finally:w.destroy()
    print("GTK suggestions: candidates, ambiguities, explicit date window, complete export, context-sensitive routing, exact results unchanged and invalidation passed.")
if __name__=="__main__":main()
