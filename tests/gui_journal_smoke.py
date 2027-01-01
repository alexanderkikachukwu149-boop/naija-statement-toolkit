"""Synthetic journal workflow through the unified GTK workspace."""
import json
import sys
import tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import gi
gi.require_version("Gtk","3.0")
from gi.repository import Gtk,GLib
from toolkit_gui import ToolkitWindow
from statement_toolkit import summary_report

def main():
    w=ToolkitWindow();w.show_all()
    try:
        w.open_journal();p=w.pages["journal"]
        assert p.journal is None and not p.save.get_sensitive()
        w.set_module("statement");assert w.load_intl_demo()
        orig=summary_report(w.rows,w.checks);w.open_journal()
        assert p.journal is not None and p.metrics["flagged"].get_text()=="1" and len(p.store)==1
        p.view.get_selection().select_path(Gtk.TreePath.new_from_string("0"))
        line=p.selected_line();assert line==5 and p.edit.get_sensitive()
        # Exercise real edit dialog and explicit Apply.
        def apply():
            for dlg in Gtk.Window.list_toplevels():
                if isinstance(dlg,Gtk.Dialog) and dlg.get_visible() and dlg.get_title().startswith("Review decision"):
                    area=dlg.get_content_area()
                    combo=next(x for x in area.get_children() if isinstance(x,Gtk.ComboBoxText))
                    scroll=next(x for x in area.get_children() if isinstance(x,Gtk.ScrolledWindow))
                    combo.set_active_id("follow_up");scroll.get_child().get_buffer().set_text("Fictional follow-up: check the repeated source record.")
                    dlg.response(Gtk.ResponseType.OK)
            return False
        GLib.timeout_add(150,apply);p.edit_dialog()
        assert p.journal.decision(line).status=="follow_up" and p.metrics["follow_up"].get_text()=="1"
        assert p.metrics["flagged"].get_text()=="1" and len(p.store)==1
        assert summary_report(w.rows,w.checks)==orig
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"review.journal.json";p.save_preview(path)
            assert p.saved and path.is_file()
            p.record_decision(line,"reviewed","Fictional inspected")
            assert p.metrics["reviewed"].get_text()=="1" and p.metrics["flagged"].get_text()=="1"
            p.restore_preview(path);assert p.journal.decision(line).status=="follow_up"
            from evidence_pack import verify_pack
            pack=Path(d)/"test-evidence.zip"
            manifest=p.export_pack_preview(pack)
            assert verify_pack(pack)==manifest and manifest["source_row_count"]==len(w.rows)
            p.record_decision(line,"follow_up","Fictional dirty note")
            def close_cancel():
                for dlg in Gtk.Window.list_toplevels():
                    if isinstance(dlg,Gtk.MessageDialog) and dlg.get_visible():dlg.response(Gtk.ResponseType.CANCEL)
                return False
            GLib.timeout_add(100,close_cancel);assert w.confirm_close()
            old=p.journal;w.back_button.clicked();w.load_eur_demo();w.open_journal()
            assert p.journal is old and p.current.fingerprint!=old.snapshot.fingerprint
            def answer(response):
                for dlg in Gtk.Window.list_toplevels():
                    if isinstance(dlg,Gtk.MessageDialog) and dlg.get_visible():dlg.response(response)
                return False
            GLib.timeout_add(100,lambda:answer(Gtk.ResponseType.CANCEL));assert not p.bind_current()
            assert p.journal is old
            GLib.timeout_add(100,lambda:answer(Gtk.ResponseType.OK));assert p.bind_current()
            new=p.journal;assert new.snapshot.currency=="EUR"
            try:p.restore_preview(path)
            except ValueError as exc:assert "does not match" in str(exc)
            else:raise AssertionError("mismatched journal restored")
            assert p.journal is new and not new.decisions
            w.back_button.clicked();w.load_intl_demo();w.open_journal();assert p.bind_current()
            p.restore_preview(path);assert p.journal.decision(line).status=="follow_up"
            assert w.can_export_current()
        assert summary_report(w.rows,w.checks)==orig
    finally:w.destroy()
    print("GTK journal: explicit annotation dialog, untouched totals/source flags, save and restore, context isolation, cancellation and exact snapshot mismatch refusal passed.")
if __name__=="__main__":main()
