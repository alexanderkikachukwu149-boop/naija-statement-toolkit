#!/usr/bin/env python3
"""Restricted offline XLSX-to-CSV extraction for explicitly selected statement tables."""
import argparse
import csv
import datetime as dt
import decimal
import json
import posixpath
import re
import sys
import zipfile
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree as ET

from statement_toolkit import MONEY, spreadsheet_safe, validate_headers, exclusive_csv

NS="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
REL="http://schemas.openxmlformats.org/package/2006/relationships"
RELID="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
MAX_ARCHIVE=20*1024*1024
MAX_INFLATED=32*1024*1024
MAX_PART=8*1024*1024
MAX_MEMBERS=512
MAX_ROWS=5000
MAX_COLUMNS=200
MAX_CELLS=100000
TRACE="__worksheet_row"

def q(ns, tag):
    return "{"+ns+"}"+tag

@dataclass(frozen=True)
class Sheet:
    name:str
    part:str
    visibility:str

@dataclass(frozen=True)
class WorkbookTable:
    sheet_name:str
    header_row:int
    headers:tuple[str,...]
    rows:tuple[tuple[int,tuple[str,...]],...]
    converted_dates:int

def check_zip(z):
    infos=z.infolist()
    if len(infos)>MAX_MEMBERS or sum(i.file_size for i in infos)>MAX_INFLATED:
        raise ValueError("workbook expansion or member count exceeds safety limit")
    names=set()
    for i in infos:
        name=i.filename
        if name in names or name.startswith("/") or "\\" in name or any(part in {".",".."} for part in name.split("/")):
            raise ValueError("unsafe or duplicate workbook member")
        names.add(name)
        if i.flag_bits&1 or i.file_size>MAX_PART or i.compress_type not in {zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED}:
            raise ValueError("encrypted or oversized workbook part, or unsupported compression")
        lower=name.lower()
        if any(tag in lower for tag in ("vbaproject","externallinks/","embeddings/","activex/","connections.xml","querytables/")):
            raise ValueError("workbooks with macros, external links or embedded active content are not supported")

def read_xml(z,name):
    try:i=z.getinfo(name)
    except KeyError:raise ValueError(f"required workbook part missing: {name}") from None
    if i.file_size>MAX_PART:
        raise ValueError("workbook XML part too large")
    with z.open(i) as f:
        raw=f.read(MAX_PART+1)
    if len(raw)>MAX_PART:
        raise ValueError("workbook XML part too large")
    # Only UTF-8 XML is supported; never expand DTD or custom entities.
    try:text=raw.decode("utf-8-sig")
    except UnicodeError:raise ValueError("workbook XML must be UTF-8") from None
    if "\x00" in text or "<!DOCTYPE" in text.upper() or "<!ENTITY" in text.upper():
        raise ValueError("DTD, entity declarations and non-UTF-8 XML are not supported")
    try:return ET.fromstring(text)
    except ET.ParseError:raise ValueError("invalid workbook XML") from None

def relationships(z,name):
    root=read_xml(z,name)
    if root.tag!=q(REL,"Relationships"):
        raise ValueError("invalid relationship document")
    result={}
    for r in root:
        if r.get("TargetMode","Internal")!="Internal":
            raise ValueError("external workbook relationships are not supported")
        rid,target,kind=r.get("Id"),r.get("Target"),r.get("Type")
        if not rid or rid in result or not target or not kind:
            raise ValueError("malformed workbook relationship")
        result[rid]=(target,kind)
    return result

def sheet_metadata(z):
    # Inspect all relationship metadata for external links, without reading other worksheets.
    names=set(z.namelist())
    for name in names:
        if name.endswith(".rels"):
            relationships(z,name)
    types=read_xml(z,"[Content_Types].xml")
    if any("macroenabled" in str(v).lower() or "vba" in str(v).lower() for item in types for v in item.attrib.values()):
        raise ValueError("macro-enabled workbooks are not supported")
    book=read_xml(z,"xl/workbook.xml")
    if book.tag!=q(NS,"workbook"):
        raise ValueError("only standard XLSX spreadsheet XML is supported")
    props=book.find(q(NS,"workbookPr"))
    value=props.get("date1904","0") if props is not None else "0"
    if value not in {"0","1","true","false"}:
        raise ValueError("invalid workbook date system")
    date1904=value in {"1","true"}
    rels=relationships(z,"xl/_rels/workbook.xml.rels")
    sheets_node=book.find(q(NS,"sheets"))
    if sheets_node is None:
        raise ValueError("workbook contains no worksheets")
    sheets=[]
    for sh in sheets_node:
        name=sh.get("name");rid=sh.get(q(RELID,"id"))
        if not name or any(s.name==name for s in sheets) or rid not in rels:
            raise ValueError("invalid or duplicate worksheet name")
        target,kind=rels[rid]
        if not kind.endswith("/worksheet"):
            continue
        if "\\" in target or any(part==".." for part in target.split("/")) or "://" in target:
            raise ValueError("unsafe worksheet target")
        part=posixpath.normpath(target.lstrip("/") if target.startswith("/") else "xl/"+target)
        if not part.startswith("xl/worksheets/") or part not in names:
            raise ValueError("worksheet target not present")
        sheets.append(Sheet(name,part,sh.get("state","visible")))
    if not sheets or len(sheets)>50:
        raise ValueError("workbook must contain 1–50 supported worksheets")
    return sheets,date1904

def open_workbook(path):
    if path.suffix.lower()!=".xlsx" or path.stat().st_size>MAX_ARCHIVE:
        raise ValueError("choose an XLSX file no larger than 20 MiB; XLS/PDF/XLSM unsupported")
    z=zipfile.ZipFile(path)
    try:check_zip(z)
    except Exception:
        z.close();raise
    return z

def list_sheets(path):
    with open_workbook(path) as z:
        return sheet_metadata(z)[0]

def cell_position(ref):
    m=re.fullmatch(r"([A-Z]{1,3})([1-9][0-9]{0,6})",ref or "")
    if not m:raise ValueError("invalid cell position")
    letters,row=m.groups()
    col=0
    for letter in letters:col=col*26+ord(letter)-64
    if col>16384 or int(row)>1048576:
        raise ValueError("cell position outside spreadsheet bounds")
    return int(row),col

def rich_text(node):
    if node is None:return ""
    pieces=[t.text or "" for t in node.findall(q(NS,"t"))]
    for run in node.findall(q(NS,"r")):
        pieces.extend(t.text or "" for t in run.findall(q(NS,"t")))
    return "".join(pieces)

def shared_strings(z):
    if "xl/sharedStrings.xml" not in z.namelist():return []
    root=read_xml(z,"xl/sharedStrings.xml")
    if root.tag!=q(NS,"sst"):
        raise ValueError("invalid shared string table")
    result=[rich_text(si) for si in root.findall(q(NS,"si"))]
    if len(result)>MAX_CELLS or any(len(v)>32767 for v in result):
        raise ValueError("shared string table exceeds supported size")
    return result

def exact_numeric(value):
    if len(value)>100 or not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?",value):
        raise ValueError("invalid numeric cell")
    try:d=decimal.Decimal(value)
    except decimal.InvalidOperation:raise ValueError("invalid numeric cell") from None
    if not d.is_finite() or abs(d.as_tuple().exponent)>40 or abs(d.adjusted())>30:
        raise ValueError("numeric cell exceeds supported precision")
    return format(d,"f")

def read_cell(node,strings):
    if node.find(q(NS,"f")) is not None:
        raise ValueError("formula cells are not imported, even if a cached result exists")
    t=node.get("t","n");v=node.find(q(NS,"v"));value=v.text if v is not None and v.text is not None else ""
    if t=="s":
        if not re.fullmatch(r"[0-9]+",value) or len(value)>8 or int(value)>=len(strings):
            raise ValueError("invalid shared string index")
        return strings[int(value)],False
    if t=="inlineStr":return rich_text(node.find(q(NS,"is"))),False
    if t in {"str","d"}:return value,False
    if t=="b":
        if value not in {"0","1"}:raise ValueError("invalid boolean cell")
        return ("TRUE" if value=="1" else "FALSE"),False
    if t!="n":raise ValueError("error or unsupported cell type")
    return (exact_numeric(value),True) if value else ("",False)

def serial_date(value,date1904):
    d=decimal.Decimal(value)
    if d!=d.to_integral_value() or d<0 or d>3000000:
        raise ValueError("date conversion requires a nonnegative whole Excel date serial")
    n=int(d)
    if not date1904 and n==60:
        raise ValueError("Excel serial 60 is the fictitious 1900-02-29")
    if not date1904 and n==0:
        raise ValueError("1900 date serial zero is not a calendar date")
    base=dt.date(1904,1,1) if date1904 else dt.date(1899,12,31)
    try:return (base+dt.timedelta(days=n if date1904 or n<60 else n-1)).isoformat()
    except OverflowError:raise ValueError("Excel date serial outside calendar range") from None

def safe_text(text):
    # Only a strictly numeric literal is exempt from spreadsheet escaping.
    # Quoted strings that could execute as formulas are prefixed with an apostrophe.
    # Recognize only literal digits/sign/grouping/decimal punctuation, never expressions.
    literal=r"[+-]?(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]{1,3})?"
    european=r"[+-]?(?:[0-9]+|[0-9]{1,3}(?:\.[0-9]{3})+)(?:,[0-9]{1,3})?"
    if len(text)<=32 and (re.fullmatch(literal,text) or re.fullmatch(european,text)):
        return text
    return spreadsheet_safe(text)

def read_table(path,sheet_name,header_row,last_row,date_columns=()):
    if not (1<=header_row<last_row<=1048576 and last_row-header_row<=MAX_ROWS):
        raise ValueError("choose a header row and 1–5000 following data rows")
    if len(set(date_columns))!=len(date_columns):
        raise ValueError("date conversion columns must be unique")
    with open_workbook(path) as z:
        sheets,date1904=sheet_metadata(z)
        sheet=next((s for s in sheets if s.name==sheet_name),None)
        if sheet is None:raise ValueError("choose an exact worksheet name")
        tree=read_xml(z,sheet.part)
        if tree.tag!=q(NS,"worksheet"):
            raise ValueError("invalid worksheet document")
        for m in tree.findall(".//"+q(NS,"mergeCell")):
            bounds=(m.get("ref") or "").split(":")
            if len(bounds)!=2:raise ValueError("invalid merged cell range")
            start,_=cell_position(bounds[0]);end,_=cell_position(bounds[1])
            if start<=last_row and end>=header_row:
                raise ValueError("merged cells intersect selected table range")
        strings=shared_strings(z)
        sheet_data=tree.find(q(NS,"sheetData"))
        if sheet_data is None:raise ValueError("worksheet has no cell data")
        collected={};cell_count=0
        for row in sheet_data.findall(q(NS,"row")):
            value=row.get("r","")
            if not re.fullmatch(r"[1-9][0-9]{0,6}",value):
                raise ValueError("explicit worksheet row positions are required")
            number=int(value)
            if not header_row<=number<=last_row:continue
            if number in collected:raise ValueError("duplicate worksheet row")
            cells={}
            for node in row.findall(q(NS,"c")):
                actual,col=cell_position(node.get("r"))
                if actual!=number or col>MAX_COLUMNS or col in cells:
                    raise ValueError("invalid, duplicate or oversized selected cell range")
                cell_count+=1
                if cell_count>MAX_CELLS:raise ValueError("selected table exceeds cell limit")
                try:
                    value=read_cell(node,strings)
                    if len(value[0])>32767:raise ValueError("cell text exceeds supported length")
                    cells[col]=value
                except ValueError as exc:raise ValueError(f"worksheet row {number}, column {col}: {exc}") from None
            collected[number]=cells
        header_cells=collected.get(header_row,{})
        width=max((c for c,(v,_) in header_cells.items() if v.strip()),default=0)
        headers=tuple(safe_text(header_cells.get(c,("",False))[0]) for c in range(1,width+1))
        validate_headers(list(headers))
        # Require explicit text headers; numeric values can indicate a mistaken header row.
        if any(header_cells[c][1] for c in range(1,width+1)) or TRACE in headers:
            raise ValueError("choose a text header row without the reserved worksheet-row column")
        if set(date_columns)-set(headers):raise ValueError("date conversion column must match an exact extracted header")
        if width*(last_row-header_row)>MAX_CELLS:
            raise ValueError("selected table exceeds cell limit")
        data=[];converted=0
        for number in range(header_row+1,last_row+1):
            cells=collected.get(number,{})
            if not any(v.strip() for v,_ in cells.values()):
                raise ValueError(f"worksheet row {number} is blank; select a contiguous data table")
            if any(col>width and v.strip() for col,(v,_) in cells.items()):
                raise ValueError(f"worksheet row {number} contains values beyond the header columns")
            values=[]
            for col,header in enumerate(headers,1):
                value,numeric=cells.get(col,("",False))
                if numeric and header in date_columns:
                    try:value=serial_date(value,date1904)
                    except ValueError as exc:raise ValueError(f"worksheet row {number}, column {col}: {exc}") from None
                    converted+=1
                values.append(value if numeric else safe_text(value))
            data.append((number,tuple(values)))
        return WorkbookTable(sheet.name,header_row,headers,tuple(data),converted)

def export_table(table,destination):
    with exclusive_csv(destination) as f:
        w=csv.writer(f)
        w.writerow([TRACE,*table.headers])
        for number,values in table.rows:w.writerow([number,*values])

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("input",type=Path)
    p.add_argument("output",type=Path,nargs="?")
    p.add_argument("--list-sheets",action="store_true")
    p.add_argument("--sheet")
    p.add_argument("--header-row",type=int)
    p.add_argument("--last-row",type=int)
    p.add_argument("--excel-date-column",action="append",default=[])
    p.add_argument("--preview",action="store_true")
    a=p.parse_args(argv)
    try:
        if a.list_sheets:
            if a.output or a.sheet or a.header_row is not None or a.last_row is not None or a.preview or a.excel_date_column:
                p.error("--list-sheets is standalone; provide only input workbook")
            print(json.dumps([{"name":s.name,"visibility":s.visibility} for s in list_sheets(a.input)],ensure_ascii=False))
            return 0
        if not a.sheet or a.header_row is None or a.last_row is None or a.preview==(a.output is not None):
            p.error("select worksheet, header row, last row, and either --preview or a new output path")
        table=read_table(a.input,a.sheet,a.header_row,a.last_row,a.excel_date_column)
        if not a.preview:export_table(table,a.output)
        print(f"{len(table.rows)} data rows | {len(table.headers)} source columns | {table.converted_dates} explicitly converted numeric dates")
        print("Columns:",json.dumps([TRACE,*table.headers],ensure_ascii=False))
        print("Only the explicitly selected range was extracted. Source workbook unchanged.")
        return 0
    except (OSError,ValueError,zipfile.BadZipFile,RuntimeError,NotImplementedError) as exc:
        print(f"Error: {exc}",file=sys.stderr);return 1

if __name__=="__main__":
    sys.exit(main())
