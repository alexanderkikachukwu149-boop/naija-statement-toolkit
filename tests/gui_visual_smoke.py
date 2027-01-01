"""Optional synthetic smoke for styled desktop navigation and review inspector."""
import sys
import tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import gi
gi.require_version("Gtk","3.0")
from gi.repository import Gtk, GLib
from toolkit_gui import ToolkitWindow, ROOT
from wallet_review_gui import WalletReviewPanel
from xlsx_import_gui import XlsxPanel
from desktop_style import ICON

def main():
    assert ICON.is_file()
    w=ToolkitWindow()
    try:
        assert w.table_stack.get_visible_child_name()=="empty"
        w.nav_import();assert w.import_panel.get_expanded()
        picker_seen=[]
        def cancel_picker():
            for dlg in Gtk.Window.list_toplevels():
                if isinstance(dlg,Gtk.FileChooserDialog) and dlg.get_visible():
                    picker_seen.append(dlg.get_title());dlg.response(Gtk.ResponseType.CANCEL)
            return False
        GLib.timeout_add(500,cancel_picker);w.empty_clicked()
        assert picker_seen==["Choose a local statement"] and not w.file.get_filename()
        assert w.load_intl_demo() and w.table_stack.get_visible_child_name()=="table"
        assert w.metric_labels["net_movement"].get_text()=="USD 865.46"
        assert w.metric_labels["credits"].get_visible() and w.search.get_visible() and w.save.get_visible()
        w.nav_flagged();assert len(w.store)==1
        w.view.get_selection().select_path(Gtk.TreePath.new_from_string("0"))
        assert "CSV line 5" in w.row_detail.get_text()
        assert "Possible repeated record" in w.row_detail.get_text()
        assert "Reported balance differs" in w.row_detail.get_text()
        assert w.nav_overview.get_style_context().has_class("naija-rail-active") and w.step_issues.get_style_context().has_class("naija-step-active")
        assert w.hero_title.get_text()=="Review issues"
        w.detailed_columns.set_active(True);assert w.columns[8].get_visible() and w.columns[10].get_visible()
        w.nav_review();assert len(w.store)==4
        w.search.set_text("no match fictional query");w.render_rows()
        assert w.table_stack.get_visible_child_name()=="empty"
        assert w.empty_title.get_text()=="No matching transactions"
        w.empty_clicked();assert len(w.store)==4 and w.table_stack.get_visible_child_name()=="table"
        w.show_all()
        w.nav_toggle.set_active(False);assert not w.sidebar.get_visible()
        w.nav_toggle.set_active(True);assert w.sidebar.get_visible()
        w.nav_flagged();w.view.get_selection().select_path(Gtk.TreePath.new_from_string("0"))
        original_detail=w.row_detail.get_text()
        snapshot=w.rows
        w.open_wallet_review();wallet=w.pages["wallet"]
        assert isinstance(wallet,WalletReviewPanel) and w.workspace.get_visible_child_name()=="wallet"
        assert wallet.load_demo()
        assert wallet.metrics["rows"].get_text()=="11" and wallet.metrics["withheld"].get_text()=="8"
        assert w.nav_wallet.get_style_context().has_class("naija-rail-active")
        w.open_xlsx_import();xlsx=w.pages["xlsx"]
        assert isinstance(xlsx,XlsxPanel) and w.workspace.get_visible_child_name()=="xlsx"
        assert xlsx.load_demo()
        assert xlsx.metrics["rows"].get_text()=="3" and xlsx.metrics["dates"].get_text()=="3"
        assert not xlsx.continue_button.get_sensitive()
        assert w.back_button.get_visible()
        w.back_button.clicked();assert w.active_page=="statement"
        assert w.rows is snapshot and len(w.store)==1 and w.row_detail.get_text()==original_detail
        assert w.save.get_label()=="Export all 4 rows" and w.step_export.get_label()=="04  Export · 4 rows"
        w.nav_review();assert w.rows is snapshot and len(w.store)==4
        w.open_wallet_review();assert w.pages["wallet"] is wallet and len(wallet.rows)==11
        w.open_xlsx_import();assert w.pages["xlsx"] is xlsx and len(xlsx.table.rows)==3
        assert len([x for x in Gtk.Window.list_toplevels() if x.get_visible()])==1
        with tempfile.TemporaryDirectory() as d:
            dest=Path(d)/"extracted.csv"
            xlsx.export_preview(dest)
            assert xlsx.continue_button.get_sensitive()
            # Cancelling handoff must preserve the open statement and extracted workspace.
            def cancel():
                for dlg in Gtk.Window.list_toplevels():
                    if isinstance(dlg,Gtk.MessageDialog) and dlg.get_visible():dlg.response(Gtk.ResponseType.CANCEL)
                return False
            GLib.timeout_add(100,cancel)
            assert not w.review_extracted(dest)
            assert w.rows is snapshot and w.active_page=="xlsx"
            w.nav_review();w.clear();w.open_xlsx_import()
            xlsx.continue_button.clicked()
            assert w.workspace.get_visible_child_name()=="statement"
            assert w.file.get_filename()==str(dest) and w.mapping is None and w.profile.get_active_id()=="custom"
            assert not w.save.get_sensitive() and not w.preview()
            w.apply_template(ROOT/"examples"/"synthetic-workbook-mapping.json")
            w.order.set_active_id("oldest-first")
            assert w.preview() and len(w.rows)==3 and w.rows[0].origin_row==3
            assert w.metric_labels["net_movement"].get_text()=="NGN 487.67"
            dest2=Path(d)/"review.csv";w.export_preview(dest2);assert dest2.is_file()
            w.open_xlsx_import();xlsx.last.set_value(6)
            assert not xlsx.continue_button.get_sensitive() and xlsx.last_export is None
            w.nav_review();assert len(w.rows)==3
        # Palette selection navigates without opening another module window.
        def palette_pick():
            for dlg in Gtk.Window.list_toplevels():
                if isinstance(dlg,Gtk.Dialog) and dlg.get_title()=="Find an action" and dlg.get_visible():
                    entry=next(x for x in dlg.get_content_area().get_children() if isinstance(x,Gtk.SearchEntry))
                    entry.set_text("wallet transfers");entry.emit("search-changed");entry.emit("activate")
            return False
        GLib.timeout_add(100,palette_pick);w.command_palette()
        assert w.active_page=="wallet" and w.pages["wallet"] is wallet
        routed=[]
        wallet.save_dialog=lambda *_:routed.append("wallet")
        w.export_current();assert routed==["wallet"]
        w.nav_review()
        w.save_dialog=lambda *_:routed.append("statement")
        w.export_current();assert routed==["wallet","statement"]
        w.nav_import();assert not w.can_export_current()
        w.export_current();assert routed==["wallet","statement"]
        w.nav_review()
        w.clear();assert w.table_stack.get_visible_child_name()=="empty" and w.rows is None
    finally:w.destroy()
    print("Styled UI smoke passed: navigation, source inspector, compact/details view, empty state, sidebar, single-window wallet and XLSX panels, preserved snapshots, explicit handoff, cancel safety, command palette.")

if __name__=="__main__":main()
