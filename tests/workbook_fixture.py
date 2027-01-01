"""Generate fictional XLSX fixtures without third-party packages."""
import datetime as dt
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

NS="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
REL="http://schemas.openxmlformats.org/package/2006/relationships"
R="http://schemas.openxmlformats.org/officeDocument/2006/relationships"

def text_cell(pos,value):
    return f'<c r="{pos}" t="inlineStr"><is><t>{escape(value)}</t></is></c>'

def num(pos,val):
    return f'<c r="{pos}"><v>{val}</v></c>'

def sheet(rows,extra=""):
    return f'<worksheet xmlns="{NS}"><sheetData>{rows}</sheetData>{extra}</worksheet>'

def fixture_sheet(date1904=False):
    base=dt.date(1904,1,1) if date1904 else dt.date(1899,12,30)
    serials=[(dt.date(2027,1,i)-base).days for i in [1,2,3]]
    head="".join(text_cell(f"{letter}2",header) for letter,header in zip("ABCDEFG",["Date","Details","Debit","Credit","Balance","Reference","Currency"]))
    row3=num("A3",serials[0])+'<c r="B3" t="s"><v>0</v></c>'+num("D3","500")+num("E3","500")+text_cell("F3","DEMO-X1")+text_cell("G3","NGN")
    row4=num("A4",serials[1])+text_cell("B4","Fictional purchase")+num("C4","12.34")+num("E4","487.66")+text_cell("F4","DEMO-X2")+text_cell("G4","NGN")
    row5=num("A5",serials[2])+text_cell("B5","Fictional adjustment")+num("D5","1e-2")+num("E5","487.67")+text_cell("F5","DEMO-X3")+text_cell("G5","NGN")
    return sheet(f'<row r="1">{text_cell("A1","Fictional worksheet, not real bank data")}</row><row r="2">{head}</row><row r="3">{row3}</row><row r="4">{row4}</row><row r="5">{row5}</row>')

def build(path,sheet_xml=None,date1904=False,extra=None,external=False):
    ct='http://schemas.openxmlformats.org/package/2006/content-types'
    types=f'<Types xmlns="{ct}"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/></Types>'
    root=f'<Relationships xmlns="{REL}"><Relationship Id="rId1" Type="{R}/officeDocument" Target="xl/workbook.xml"/></Relationships>'
    book=f'<workbook xmlns="{NS}" xmlns:r="{R}"><workbookPr date1904="{int(date1904)}"/><sheets><sheet name="Fictional Statement" sheetId="1" r:id="rId1"/></sheets></workbook>'
    rels=f'<Relationships xmlns="{REL}"><Relationship Id="rId1" Type="{R}/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="{R}/sharedStrings" Target="sharedStrings.xml"/>'
    if external:rels+=f'<Relationship Id="rId3" Type="{R}/externalLink" Target="https://example.invalid/" TargetMode="External"/>'
    rels+='</Relationships>'
    parts={"[Content_Types].xml":types,"_rels/.rels":root,"xl/workbook.xml":book,"xl/_rels/workbook.xml.rels":rels,
           "xl/worksheets/sheet1.xml":sheet_xml or fixture_sheet(date1904),"xl/sharedStrings.xml":f'<sst xmlns="{NS}"><si><r><t>Fictional </t></r><r><t>deposit</t></r></si></sst>'}
    parts.update(extra or {})
    with zipfile.ZipFile(path,"x",zipfile.ZIP_DEFLATED) as z:
        for name,value in parts.items():z.writestr(name,value)

if __name__=="__main__":
    import sys
    build(Path(sys.argv[1]))
