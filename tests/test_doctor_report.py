"""Doctor JSON is machine readable, local only and does not leak diagnostic paths."""
import contextlib
import io
import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
import naija

ROOT=Path(__file__).resolve().parents[1]

class DoctorReportTests(unittest.TestCase):
    def test_fixed_safe_fields_and_no_raw_diagnostic(self):
        secret="/home/example/private/statement.csv"
        with patch("pdf_import.extraction_status",return_value=(False,secret)),patch("ocr_pdf.ocr_status",return_value=(True,secret)):
            out=io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(naija.main(["doctor","--json"]),0)
            payload=json.loads(out.getvalue())
        self.assertEqual(set(payload),{"schema_version","toolkit_version","python_version","gtk","isolated_pdf_available","offline_english_ocr_available","statement_data_read"})
        self.assertEqual(payload["schema_version"],1)
        self.assertEqual(payload["toolkit_version"],naija.VERSION)
        self.assertFalse(payload["isolated_pdf_available"])
        self.assertTrue(payload["offline_english_ocr_available"])
        self.assertFalse(payload["statement_data_read"])
        self.assertNotIn(secret,out.getvalue())
        self.assertEqual(set(payload["gtk"]),{"library_available","version","display_ready"})

    def test_cli_json_and_help(self):
        p=subprocess.run([sys.executable,str(ROOT/"naija.py"),"doctor","--json"],capture_output=True,text=True,timeout=25)
        self.assertEqual(p.returncode,0,p.stderr)
        self.assertEqual(json.loads(p.stdout)["schema_version"],1)
        p=subprocess.run([sys.executable,str(ROOT/"naija.py"),"doctor","--help"],capture_output=True,text=True,timeout=10)
        self.assertEqual(p.returncode,0,p.stderr)
        self.assertIn("--json",p.stdout)

    def test_extra_statement_path_not_accepted(self):
        with self.assertRaises(SystemExit) as exc:
            with contextlib.redirect_stderr(io.StringIO()):
                naija.main(["doctor","--json","private.csv"])
        self.assertEqual(exc.exception.code,2)

if __name__=="__main__":unittest.main()
