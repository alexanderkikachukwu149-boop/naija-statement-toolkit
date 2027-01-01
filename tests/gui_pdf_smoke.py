"""Real GTK document import, explicit PDF extraction, mapping and trace."""
import csv,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pdf_import import extractor_available,extraction_status
if not extractor_available():
    print("SKIP optional PDF:",extraction_status()[1]);raise SystemExit(0)
from toolkit_gui import ToolkitWindow,ROOT
from gi.repository import Gtk
from evidence_pack import verify_pack
def main():
    w=ToolkitWindow();w.show_all()
    try:
        w.open_pdf_import();p=w.pages["pdf"];assert w.document_stack.get_visible_child_name()=="pdf"
        assert p.load_demo() and len(p.table.rows)==3
        assert w.can_export_current()
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/"pdf.csv";p.export_preview(out)
            with out.open(newline="") as f:rows=list(csv.DictReader(f))
            assert rows[0]["__pdf_page"]=="1" and rows[0]["__pdf_line"]=="4"
            p.continue_button.clicked();assert w.active_page=="statement"
            assert w.apply_template(ROOT/"examples/synthetic-pdf-mapping.json");assert w.preview()
            assert w.metric_labels["net_movement"].get_text()=="NGN 92.66"
            w.nav_review();w.view.get_selection().select_path(Gtk.TreePath.new_from_string("0"))
            assert "PDF page 1, extracted line 4" in w.row_detail.get_text()
            w.open_journal();j=w.pages["journal"];j.filter.set_active_id("all")
            j.view.get_selection().select_path(Gtk.TreePath.new_from_string("0"))
            assert "PDF page 1, extracted line 4" in j.detail.get_text()
            j.record_decision(j.selected_line(),"reviewed","Fictional PDF source checked")
            pack=Path(d)/"pack.zip";j.export_pack_preview(pack);assert verify_pack(pack)["source_row_count"]==3
            w.open_documents();assert w.document_stack.get_visible_child_name()=="pdf" and w.pages["pdf"].table is p.table
            w.open_xlsx_import();assert w.document_stack.get_visible_child_name()=="spreadsheet"
    finally:w.destroy()
    print("GTK PDF: bounded text extraction, mapped statement, page/line evidence, journal/evidence ZIP, preserved document tabs passed.")
if __name__=="__main__":main()
