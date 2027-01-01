"""Actual GTK controls under a simulated unavailable isolation capability."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from unittest.mock import patch
from toolkit_gui import ToolkitWindow,ROOT
w=ToolkitWindow();w.show_all()
try:
    with patch("pdf_gui.extractor_available",return_value=False),patch("pdf_gui.extraction_status",return_value=(False,"restricted namespace unavailable")),patch("pdf_gui.read_page") as pdf_read,patch("ocr_gui.available",return_value=False),patch("ocr_gui.ocr_status",return_value=(False,"restricted namespace unavailable")),patch("ocr_gui.read_scan") as ocr_read:
        w.open_pdf_import();pdf=w.pages["pdf"]
        assert not pdf.read_button.get_sensitive() and not pdf.demo_button.get_sensitive()
        assert "restricted namespace unavailable" in pdf.status.get_text()
        pdf.file.set_filename(str(ROOT/"examples/synthetic-statement.pdf"));pdf.change_file()
        assert not pdf.read_button.get_sensitive() and not pdf.read_sync()
        pdf.read_async();pdf_read.assert_not_called()
        w.open_ocr_import();ocr=w.pages["ocr"]
        assert not ocr.read.get_sensitive() and not ocr.demo.get_sensitive()
        assert "restricted namespace unavailable" in ocr.status.get_text()
        ocr.file.set_filename(str(ROOT/"examples/synthetic-scanned.pdf"));ocr.invalidate_source()
        assert not ocr.read_sync();ocr.read_async();ocr_read.assert_not_called()
        w.set_module("statement");assert w.load_intl_demo()
        assert w.metric_labels["net_movement"].get_text()=="USD 865.46"
finally:w.destroy()
print("GTK optional capabilities: disabled PDF/OCR controls, clear reasons, no extractor invocation, CSV remains usable.")
