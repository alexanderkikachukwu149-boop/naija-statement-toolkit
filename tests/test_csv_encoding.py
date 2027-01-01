"""Data format friction: strict, BOM-marked UTF-16 import without silent row loss."""
import codecs
import tempfile
import unittest
from pathlib import Path

from statement_toolkit import normalize, read_headers, load_mapping, normalize_custom
from wallet_review import review_wallet

ROOT=Path(__file__).resolve().parents[1]

class CsvEncodingTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/"statement.csv"

    def variants(self,text):
        return {"UTF-8":text.encode("utf-8"),"UTF-8 BOM":codecs.BOM_UTF8+text.encode("utf-8"),
                "UTF-16 LE BOM":codecs.BOM_UTF16_LE+text.encode("utf-16-le"),
                "UTF-16 BE BOM":codecs.BOM_UTF16_BE+text.encode("utf-16-be")}

    def test_fixed_format_equal_records_and_original_bytes(self):
        source=ROOT/"examples/synthetic-split.csv"
        expected=normalize(source,"split","dmy")
        for label,blob in self.variants(source.read_text()).items():
            with self.subTest(label=label):
                self.path.write_bytes(blob)
                self.assertEqual(normalize(self.path,"split","dmy"),expected)
                self.assertEqual(read_headers(self.path),read_headers(source))
                self.assertEqual(self.path.read_bytes(),blob)

    def test_custom_unicode_and_multiline_source_locations(self):
        text='D,Text,A\n2027-01-01,"Café\nFictional",-10.01\n2027-01-01,"Café\nFictional",-10.01\n'
        mapping={"date":"D","description":"Text","amount":"A","positive_means":"credit","assume_ngn":True,"ignore":[]}
        for label,blob in self.variants(text).items():
            with self.subTest(label=label):
                self.path.write_bytes(blob)
                rows=normalize(self.path,"custom","iso",mapping)
                self.assertEqual([r.source_row for r in rows],[3,5])
                self.assertEqual([r.debit for r in rows],[1001,1001])
                self.assertEqual([r.possible_duplicate for r in rows],[False,True])
                self.assertEqual(rows[0].description,"Café\nFictional")
                self.assertEqual(self.path.read_bytes(),blob)

    def test_grouped_currencies_same_rows(self):
        source=ROOT/"examples/synthetic-mixed.csv"
        m=load_mapping(ROOT/"examples/synthetic-mixed-mapping.json")
        expected=normalize_custom(source,m.get("date_format","iso"),m,group_currencies=True)
        for label,blob in self.variants(source.read_text()).items():
            with self.subTest(label=label):
                self.path.write_bytes(blob)
                self.assertEqual(normalize_custom(self.path,m.get("date_format","iso"),m,group_currencies=True),expected)

    def test_wallet_adapter_retains_withheld_rows(self):
        source=ROOT/"examples/synthetic-waas.csv"
        expected=review_wallet(source,"DEMO-WALLET-A",True)
        for label,blob in self.variants(source.read_text()).items():
            with self.subTest(label=label):
                self.path.write_bytes(blob)
                self.assertEqual(review_wallet(self.path,"DEMO-WALLET-A",True),expected)

    def test_invalid_undecorated_utf16_utf32_and_nul_refused(self):
        text="D,Text,A\n2027-01-01,Fictional,1\n"
        mapping={"date":"D","description":"Text","amount":"A","positive_means":"credit","assume_ngn":True,"ignore":[]}
        cases=[text.encode("utf-16-le"),text.encode("utf-16-be"),text.encode("utf-32"),
               codecs.BOM_UTF16_LE+b"\x44",b"D,Text,A\n2027-01-01,Fictional,\xff\n",
               b"D,Text,A\n2027-01-01,\x00,1\n"]
        for i,blob in enumerate(cases):
            with self.subTest(case=i):
                self.path.write_bytes(blob)
                with self.assertRaisesRegex(ValueError,"UTF-8|UTF-32|NUL|encoding"):
                    normalize(self.path,"custom","iso",mapping)
                self.assertEqual(self.path.read_bytes(),blob)

if __name__=="__main__":unittest.main()
