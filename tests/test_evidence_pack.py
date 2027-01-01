import csv
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from review_journal import Journal,ReviewSnapshot
from statement_toolkit import normalize,check_balances
from evidence_pack import export_pack,verify_pack,FILES
ROOT=Path(__file__).resolve().parents[1]
class PackTests(unittest.TestCase):
    def setUp(self):
        self.source=ROOT/"examples/synthetic-bankstract.csv"
        rows=normalize(self.source,"bankstract","iso")
        self.j=Journal(ReviewSnapshot.capture(self.source,rows,check_balances(rows,"oldest-first"),{"profile":"bankstract"}))
        self.j.record(rows[0].source_row,"reviewed","Fictional note")
    def test_complete_private_pack_no_source_overwrite(self):
        original=self.source.read_bytes()
        with tempfile.TemporaryDirectory() as d:
            dest=Path(d)/"evidence.zip";manifest=export_pack(self.j,dest)
            self.assertEqual(verify_pack(dest),manifest)
            self.assertEqual(dest.stat().st_mode&0o777,0o600)
            with zipfile.ZipFile(dest) as z:
                self.assertEqual(set(z.namelist()),set(FILES)|{"manifest.json"})
                rows=list(csv.DictReader(z.read("transactions.csv").decode().splitlines()))
                self.assertEqual(len(rows),len(self.j.rows))
                self.assertEqual(json.loads(z.read("journal.json"))["decisions"][0]["note"],"Fictional note")
                self.assertEqual(len(list(csv.DictReader(z.read("issues.csv").decode().splitlines()))),len(self.j.flagged))
            with self.assertRaises(FileExistsError):export_pack(self.j,dest)
        self.assertEqual(self.source.read_bytes(),original)
    def test_modified_report_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            original=Path(d)/"evidence.zip";bad=Path(d)/"bad.zip";export_pack(self.j,original)
            with zipfile.ZipFile(original) as src,zipfile.ZipFile(bad,"w") as dst:
                for name in src.namelist():
                    data=src.read(name)
                    if name=="transactions.csv":data=bytes([data[0]^1])+data[1:]
                    dst.writestr(name,data)
            with self.assertRaisesRegex(ValueError,"checksum mismatch"):verify_pack(bad)
    def test_extra_entry_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            dest=Path(d)/"extra.zip";export_pack(self.j,dest)
            with zipfile.ZipFile(dest,"a") as z:z.writestr("../unwanted.txt","fictional")
            with self.assertRaisesRegex(ValueError,"unexpected entries"):verify_pack(dest)
    def test_manifest_context_mismatch(self):
        with tempfile.TemporaryDirectory() as d:
            original=Path(d)/"evidence.zip";bad=Path(d)/"bad.zip";export_pack(self.j,original)
            with zipfile.ZipFile(original) as src,zipfile.ZipFile(bad,"w") as dst:
                for name in src.namelist():
                    data=src.read(name)
                    if name=="manifest.json":
                        m=json.loads(data);m["source_row_count"]+=1;data=json.dumps(m).encode()
                    dst.writestr(name,data)
            with self.assertRaisesRegex(ValueError,"metadata disagrees"):verify_pack(bad)
    def test_invalid_zip(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"bad.zip";p.write_text("not a zip")
            with self.assertRaisesRegex(ValueError,"invalid evidence"):verify_pack(p)
if __name__=="__main__":unittest.main()
