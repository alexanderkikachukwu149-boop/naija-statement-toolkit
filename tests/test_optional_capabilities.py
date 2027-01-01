"""Optional tools must pass an actual isolation capability check, not just exist."""
import unittest,subprocess,os,sys
from unittest.mock import patch
from pathlib import Path
import local_isolation,pdf_import,ocr_pdf
ROOT=Path(__file__).resolve().parents[1]
class CapabilityTests(unittest.TestCase):
    def setUp(self):
        local_isolation.sandbox_status.cache_clear();ocr_pdf.ocr_status.cache_clear()
        self.addCleanup(local_isolation.sandbox_status.cache_clear);self.addCleanup(ocr_pdf.ocr_status.cache_clear)
    def test_missing_tools_fail_before_process(self):
        with patch("local_isolation.executable",return_value=False),patch("local_isolation.subprocess.run") as run:
            self.assertFalse(local_isolation.sandbox_status()[0]);run.assert_not_called()
    def test_namespace_refused_even_with_installed_tools(self):
        with patch("local_isolation.executable",return_value=True),patch("local_isolation.subprocess.run",return_value=subprocess.CompletedProcess([],1)) as run:
            ready,reason=local_isolation.sandbox_status();self.assertFalse(ready);self.assertIn("not permitted",reason)
            argv=run.call_args.args[0];self.assertIn("--unshare-all",argv);self.assertEqual(argv[-1],"/usr/bin/true")
            self.assertFalse(local_isolation.sandbox_status()[0]);run.assert_called_once()
        with patch("pdf_import.executable",return_value=True),patch("pdf_import.sandbox_status",return_value=(False,"namespace blocked")):
            self.assertFalse(pdf_import.extractor_available());self.assertEqual(pdf_import.extraction_status()[1],"namespace blocked")
            with self.assertRaisesRegex(ValueError,"no unsafe fallback"):pdf_import.read_page(ROOT/"examples/synthetic-statement.pdf",1)
    def test_timeout_no_recovery_fallback(self):
        with patch("local_isolation.executable",return_value=True),patch("local_isolation.subprocess.run",side_effect=subprocess.TimeoutExpired("probe",4)):
            self.assertFalse(local_isolation.sandbox_status()[0])
    def test_ocr_missing_or_blocked_never_launches_engine(self):
        with patch("ocr_pdf.engine_paths",side_effect=ValueError("missing")),patch("ocr_pdf.isolated") as isolated:
            self.assertFalse(ocr_pdf.available());self.assertIn("not installed",ocr_pdf.ocr_status()[1]);isolated.assert_not_called()
        ocr_pdf.ocr_status.cache_clear()
        with patch("ocr_pdf.engine_paths",return_value=(Path("/example/tesseract"),Path("/example/eng.traineddata"))),patch("ocr_pdf.executable",return_value=True),patch("ocr_pdf.sandbox_status",return_value=(False,"namespace blocked")),patch("ocr_pdf.isolated") as isolated:
            self.assertFalse(ocr_pdf.available());self.assertEqual(ocr_pdf.ocr_status()[1],"namespace blocked");isolated.assert_not_called()
    def test_headless_gui_refuses_without_traceback(self):
        env={**os.environ,"DISPLAY":"","WAYLAND_DISPLAY":"","GDK_BACKEND":"x11"}
        p=subprocess.run([sys.executable,str(ROOT/"naija.py"),"gui"],env=env,text=True,capture_output=True,timeout=15)
        self.assertEqual(p.returncode,1,p.stderr);self.assertNotIn("Traceback",p.stderr)
        self.assertTrue("display" in p.stderr.lower() or "gtk" in p.stderr.lower(),p.stderr)
    def test_ocr_model_probe_refusal_and_success(self):
        paths=(Path("/example/tesseract"),Path("/example/eng.traineddata"))
        with patch("ocr_pdf.engine_paths",return_value=paths),patch("ocr_pdf.executable",return_value=True),patch("ocr_pdf.sandbox_status",return_value=(True,"ok")),patch("ocr_pdf.isolated",return_value=b"List of available languages (0):\n") as isolated:
            self.assertFalse(ocr_pdf.available());self.assertIn("English OCR model",ocr_pdf.ocr_status()[1]);self.assertEqual(isolated.call_args.args[1],b"")
        ocr_pdf.ocr_status.cache_clear()
        with patch("ocr_pdf.engine_paths",return_value=paths),patch("ocr_pdf.executable",return_value=True),patch("ocr_pdf.sandbox_status",return_value=(True,"ok")),patch("ocr_pdf.isolated",return_value=b"List of available languages (1):\neng\n"):
            self.assertTrue(ocr_pdf.available())
if __name__=="__main__":unittest.main()
