"""Optional interoperability smoke: independently generate XLSX with installed LibreOffice."""
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from xlsx_import import list_sheets,read_table

def main():
    exe=shutil.which("libreoffice") or shutil.which("soffice")
    if not exe:
        print("SKIP: LibreOffice not installed; no independent writer result.")
        return 2
    with tempfile.TemporaryDirectory(prefix="naija-independent-office-") as d:
        p=Path(d);data=p/"fictional.csv"
        data.write_text("Date,Description,Debit,Credit,Reference\n2027-01-01,Fictional deposit,0,100,DEMO-01\n2027-01-02,Fictional debit,12.34,0,DEMO-02\n")
        env=os.environ.copy();env.pop("DISPLAY",None)
        cmd=[exe,"-env:UserInstallation="+(p/"profile").as_uri(),"--headless","--convert-to","xlsx","--outdir",str(p),str(data)]
        subprocess.run(cmd,env=env,capture_output=True,text=True,timeout=35,check=True)
        book=p/"fictional.xlsx"
        if not book.is_file():
            raise RuntimeError("independent writer did not produce XLSX")
        sheets=list_sheets(book);table=read_table(book,sheets[0].name,1,3,["Date"])
        assert len(table.rows)==2 and table.rows[0][1][3]=="100" and table.rows[1][1][2]=="12.34"
        print("Independent LibreOffice-produced fictional workbook extracted successfully.")
    return 0

if __name__=="__main__":
    sys.exit(main())
