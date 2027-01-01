"""GTK welcome, contextual evidence handoff and review-state UX smoke."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import gi
gi.require_version("Gtk","3.0")
from gi.repository import Gtk
from toolkit_gui import ToolkitWindow

def main():
    w=ToolkitWindow()
    try:
        w.show_all()
        assert not w.import_panel.get_expanded()
        assert w.empty_demo.get_visible() and w.empty_documents.get_visible()
        assert not w.annotate_selected.get_sensitive()
        w.empty_demo.clicked()
        assert w.rows is not None and w.table_stack.get_visible_child_name()=="table"
        w.search.set_text("no fictional match x");w.render_rows()
        assert w.empty_title.get_text()=="No matching transactions"
        assert not w.empty_demo.get_visible() and not w.welcome_steps.get_visible()
        w.empty_action.clicked()
        assert len(w.store)>0 and w.table_stack.get_visible_child_name()=="table"
        assert w.load_intl_demo();w.nav_flagged()
        assert w.status.get_style_context().has_class("naija-notice-warning")
        w.view.get_selection().select_path(Gtk.TreePath.new_from_string("0"))
        assert w.annotate_selected.get_sensitive()
        line=int(w.store[0][0]);snapshot=w.current_review_snapshot()
        w.annotate_selected.clicked()
        page=w.pages["journal"]
        assert w.active_page=="journal" and page.journal.snapshot.fingerprint==snapshot.fingerprint
        assert page.filter.get_active_id()=="focused" and page.selected_line()==line
        assert len(page.visible_rows)==1 and not page.journal.decisions
        page.record_decision(line,"follow_up","Fictional note")
        w.set_module("statement")
        assert w.rows is not None and len(w.store)==1
        w.annotate_selected.clicked()
        assert page.selected_line()==line and page.journal.decision(line).note=="Fictional note"
        page.filter.set_active_id("all");assert len(page.visible_rows)==len(snapshot.rows)
        w.set_module("statement");w.clear()
        assert not w.annotate_selected.get_sensitive() and not w.status.get_style_context().has_class("naija-notice-warning")
    finally:w.destroy()
    print("GTK UX smoke: welcome example, empty-filter controls, review warning, selected-row journal navigation and retained annotation passed.")
if __name__=="__main__":main()
