"""GTK collection workflow with explicit add, page navigation and cross-page trace."""
import sys,tempfile,csv
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pdf_import import extractor_available,extraction_status
if not extractor_available():
    print("SKIP optional PDF:",extraction_status()[1]);raise SystemExit(0)
from toolkit_gui import ToolkitWindow,ROOT
from test_pdf_collection import make_example
from gi.repository import Gtk

w=ToolkitWindow();w.show_all()
try:
    w.open_pdf_import();p=w.pages["pdf"]
    with tempfile.TemporaryDirectory() as tmp:
        source=make_example(Path(tmp)/"multi.pdf")
        p.file.set_filename(str(source));p.change_file()
        for page in [1,2]:
            p.page.set_value(page);assert p.read_sync()
            p.header.set_value(3);p.last.set_value(5)
            assert p.suggest_columns() and p.preview() and p.collect_page()
            assert not p.add_page.get_sensitive()
        assert len(p.collection)==2 and "4 collected rows" in p.save.get_label()
        assert p.stack.get_visible_child_name()=="collected" and len(p.collection_view.get_model())==4
        out=Path(tmp)/"combined.csv";p.export_preview(out)
        with out.open(newline="") as f:rows=list(csv.DictReader(f))
        assert [(r["__pdf_page"],r["__pdf_line"]) for r in rows]==[("1","4"),("1","5"),("2","4"),("2","5")]
        p.continue_button.clicked();assert w.active_page=="statement"
        assert w.apply_template(ROOT/"examples/synthetic-pdf-mapping.json") and w.preview()
        assert w.metric_labels["net_movement"].get_text()=="NGN 82.66"
        w.open_pdf_import();assert len(p.collection)==2
        p.clear_collection();assert not p.collection
        assert p.load_demo() and not p.collection
finally:w.destroy()
print("GTK multi-page PDF collection: explicit add, per-page provenance, exact totals, clear and existing demo passed.")
