"""Actual GTK scan workflow, edited row invalidation and finance handoff."""
import sys,tempfile,csv
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from toolkit_gui import ToolkitWindow,ROOT
from ocr_pdf import available
from gi.repository import Gtk
if not available():
    print("SKIP: optional OCR unavailable");raise SystemExit(0)
w=ToolkitWindow();w.show_all()
try:
    w.open_ocr_import();p=w.pages["ocr"]
    p.file.set_filename(str(ROOT/"examples/synthetic-scanned.pdf"));assert p.read_sync()
    p.header.set_value(3);p.last.set_value(6);assert p.suggest_columns() and p.preview()
    assert p.crop.get_pixbuf() is not None and not p.save.get_sensitive()
    for i in range(3):p.toggle_row(None,str(i))
    assert not p.save.get_sensitive()
    p.coverage.set_active(True);assert p.save.get_sensitive()
    p.edit_cell(None,"0","100.00",3);assert not p.save.get_sensitive()
    p.toggle_row(None,"0");p.coverage.set_active(True);assert p.save.get_sensitive() and w.can_export_current()
    with tempfile.TemporaryDirectory() as tmp:
        dest=Path(tmp)/"scan.csv";p.export_preview(dest)
        with dest.open(newline="") as f:assert all(x["__pdf_method"]=="ocr_reviewed" for x in csv.DictReader(f))
        p.continue_to_review();assert w.active_page=="statement"
        assert w.apply_template(ROOT/"examples/synthetic-ocr-mapping.json") and w.preview()
        assert w.metric_labels["net_movement"].get_text()=="NGN 92.66"
        w.nav_review();w.view.get_selection().select_path(Gtk.TreePath.new_from_string("0"))
        assert "OCR line 4" in w.row_detail.get_text()
        w.open_ocr_import();assert p.review.ready
        p.page.set_value(2);assert not p.save.get_sensitive() and p.review is None
finally:w.destroy()
print("GTK image-only OCR: original crop, individual review, edit invalidation, exact totals, provenance and source invalidation passed.")
