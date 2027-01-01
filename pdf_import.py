"""Bounded, local extraction of an explicitly selected PDF text table.

Uses installed Poppler under a fail-closed Linux bubblewrap namespace with no
network or user home mounted. No OCR, password handling, arbitrary bank layout
inference or automatic acceptance. Only explicitly selected text ranges.
"""
from dataclasses import dataclass
from pathlib import Path
import argparse,csv,hashlib,json,os,re,subprocess,tempfile
from statement_toolkit import exclusive_csv,validate_headers,spreadsheet_safe
from xlsx_import import safe_text
from local_isolation import executable,sandbox_command,sandbox_status
MAX_PDF=15*1024*1024
MAX_TEXT=5*1024*1024
MAX_PAGE=500
MAX_LINES=10000
MAX_ROWS=5000
MAX_COLS=50
MAX_BATCH_PAGES=30
MAX_BATCH_ROWS=20000
MAX_BATCH_CHARS=5000000
TRACE_PAGE="__pdf_page"
TRACE_LINE="__pdf_line"

@dataclass(frozen=True)
class PdfPage:
    source:Path
    page:int
    lines:tuple[str,...]
    source_digest:str|None=None

@dataclass(frozen=True)
class PdfTable:
    source:Path
    page:int
    header_line:int
    last_line:int
    starts:tuple[int,...]
    headers:tuple[str,...]
    rows:tuple[tuple[int,tuple[str,...]],...]
    source_digest:str|None=None

def extraction_status():
    if not executable("/usr/bin/pdftotext"):return False,"Poppler pdftotext is not installed/executable"
    return sandbox_status()

def extractor_available():return extraction_status()[0]

def read_page(path,page):
    if type(page) is not int or not 1<=page<=MAX_PAGE:raise ValueError("choose one PDF page from 1 to 500")
    if not extractor_available():raise ValueError("PDF extraction requires installed Poppler pdftotext, bubblewrap, prlimit and a working restricted namespace; no unsafe fallback")
    path=Path(path).resolve()
    with path.open("rb") as f:raw=f.read(MAX_PDF+1)
    if len(raw)>MAX_PDF:raise ValueError("PDF exceeds 15 MiB")
    if not raw.startswith(b"%PDF-"):raise ValueError("not a recognizable PDF header")
    argv=sandbox_command(["/usr/bin/pdftotext","-layout","-enc","UTF-8","-eol","unix","-f",str(page),"-l",str(page),"-","-"])
    # Input arrives through stdin; no user PDF path or user home is mounted.
    # Temp outputs are mode 0600 and removed even on failure.
    try:
        with tempfile.TemporaryFile() as output,tempfile.TemporaryFile() as errors:
            result=subprocess.run(argv,input=raw,stdout=output,stderr=errors,timeout=20,check=False,
                                  env={"PATH":"/usr/bin","LANG":"C.UTF-8"})
            if result.returncode!=0:raise ValueError("isolated PDF extraction refused or failed (protected, malformed, missing page, resource limit or unavailable sandbox)")
            output.seek(0);data=output.read(MAX_TEXT+1)
            errors.seek(0);diagnostics=errors.read(65537)
    except (subprocess.TimeoutExpired,OSError) as exc:
        raise ValueError("isolated PDF extractor unavailable or timed out; no fallback") from exc
    if len(data)>MAX_TEXT:raise ValueError("extracted PDF text exceeds 5 MiB")
    # Refuse reported parser errors rather than persist a possibly partial extraction.
    if re.search(rb"(?:Syntax Error|Error:)",diagnostics,re.I):raise ValueError("PDF extractor reported a document error; no partial extraction")
    try:text=data.decode("utf-8")
    except UnicodeError:raise ValueError("PDF extractor produced invalid UTF-8") from None
    pages=text.split("\f")
    if len(pages)>2 or any(x.strip() for x in pages[1:]):raise ValueError("unexpected multiple-page output")
    lines=tuple(pages[0].splitlines())
    if not any(line.strip() for line in lines):raise ValueError("page has no extractable text; use the optional Scan OCR workflow for image-only pages")
    if len(lines)>MAX_LINES or any(len(line)>4096 or any(ord(c)<32 and c!="\t" for c in line) for line in lines):
        raise ValueError("PDF text layout exceeds supported bounds")
    # Character columns are from the extractor's text, not pixel coordinates.
    # Tabs have no unambiguous fixed character width; require other input.
    if any("\t" in line for line in lines):raise ValueError("tabbed PDF text layout is outside fixed-column support")
    return PdfPage(path,page,lines,hashlib.sha256(raw).hexdigest())

def suggest_starts(page,header_line):
    if type(header_line) is not int or not 1<=header_line<=len(page.lines):raise ValueError("choose a valid extracted header line")
    header=page.lines[header_line-1]
    starts=tuple(m.start()+1 for m in re.finditer(r"\S.*?(?=\s{2,}|$)",header.rstrip()))
    if not 2<=len(starts)<=MAX_COLS:raise ValueError("header needs clearly separated columns; enter explicit column starts or use another source format")
    return starts

def parse_starts(value):
    try:starts=tuple(int(x.strip()) for x in value.split(","))
    except (ValueError,AttributeError):raise ValueError("enter comma-separated positive column start positions") from None
    return starts

def extract_table(page,header_line,last_line,starts):
    if type(header_line) is not int or type(last_line) is not int or not 1<=header_line<last_line<=len(page.lines):raise ValueError("select a header and contiguous data range on the extracted page")
    if last_line-header_line>MAX_ROWS:raise ValueError("selected PDF table exceeds 5,000 rows")
    starts=tuple(starts)
    if not 2<=len(starts)<=MAX_COLS or any(type(x) is not int or not 1<=x<=4096 for x in starts) or tuple(sorted(set(starts)))!=starts:
        raise ValueError("column starts must be distinct increasing positive positions, two to fifty")
    def cells(line,number):
        positions=[x-1 for x in starts]
        if line[:positions[0]].strip():raise ValueError(f"PDF line {number}: text before first column")
        for p in positions[1:]:
            if 0<p<len(line) and not line[p-1].isspace() and not line[p].isspace():
                raise ValueError(f"PDF line {number}: column boundary cuts through text; adjust starts")
        return tuple(line[p:positions[i+1] if i+1<len(positions) else len(line)].strip() for i,p in enumerate(positions))
    headers=tuple(validate_headers(cells(page.lines[header_line-1],header_line)))
    if TRACE_PAGE in headers or TRACE_LINE in headers:raise ValueError("reserved PDF trace column conflicts with source header")
    if any(spreadsheet_safe(h)!=h for h in headers):raise ValueError("formula-like PDF header refused")
    rows=[]
    for number in range(header_line+1,last_line+1):
        values=cells(page.lines[number-1],number)
        if not any(values):raise ValueError(f"PDF line {number}: blank selected line; choose exact data range instead")
        if values==headers:raise ValueError(f"PDF line {number}: repeated header; select one contiguous data block")
        rows.append((number,values))
    return PdfTable(page.source,page.page,header_line,last_line,starts,headers,tuple(rows),page.source_digest)

def validate_collection(tables):
    """One explicit range per page, one source version and identical headers."""
    tables=tuple(sorted(tables,key=lambda t:t.page))
    if not 1<=len(tables)<=MAX_BATCH_PAGES:raise ValueError("collect 1 to 30 PDF pages")
    first=tables[0]
    if not first.source_digest:raise ValueError("collection requires a verified source digest")
    if len({t.page for t in tables})!=len(tables):raise ValueError("a page is already collected; clear collection to select it again")
    if any(t.source!=first.source or t.source_digest!=first.source_digest for t in tables):
        raise ValueError("PDF source changed or differs; clear collection and read again")
    if any(t.headers!=first.headers for t in tables):raise ValueError("PDF page headers differ; select matching columns or extract separately")
    if sum(len(t.rows) for t in tables)>MAX_BATCH_ROWS:raise ValueError("collection exceeds 20,000 selected rows")
    if sum(len(v) for t in tables for _,row in t.rows for v in row)>MAX_BATCH_CHARS:raise ValueError("collection text exceeds supported bounds")
    return tables

def export_collection(tables,destination):
    tables=validate_collection(tables)
    with tables[0].source.open("rb") as f:current=f.read(MAX_PDF+1)
    if len(current)>MAX_PDF or hashlib.sha256(current).hexdigest()!=tables[0].source_digest:
        raise ValueError("PDF source changed since collection; clear collection and read again")
    dest=Path(destination)
    if dest.suffix.lower()!=".csv":raise ValueError("PDF extraction output must be CSV")
    if dest.resolve()==tables[0].source:raise ValueError("choose a new file, never alter original PDF")
    with exclusive_csv(dest) as f:
        w=csv.writer(f);w.writerow([TRACE_PAGE,TRACE_LINE,*tables[0].headers])
        for table in tables:
            for line,values in table.rows:w.writerow([table.page,line,*[safe_text(v) for v in values]])
    return dest

def read_collection(path,selections):
    if not isinstance(selections,list) or not 1<=len(selections)<=MAX_BATCH_PAGES:raise ValueError("selection file must contain 1 to 30 page selections")
    pages=set();tables=[]
    for spec in selections:
        if not isinstance(spec,dict) or set(spec)!={"page","header_line","last_line","starts"}:raise ValueError("each selection requires page, header_line, last_line and starts")
        if type(spec["page"]) is not int or spec["page"] in pages:raise ValueError("each selected page must be a distinct integer")
        if not isinstance(spec["starts"],list):raise ValueError("starts must be an array of column positions")
        pages.add(spec["page"])
        tables.append(extract_table(read_page(path,spec["page"]),spec["header_line"],spec["last_line"],spec["starts"]))
        validate_collection(tables)
    return validate_collection(tables)

def export_table(table,destination):
    dest=Path(destination)
    if dest.suffix.lower()!=".csv":raise ValueError("PDF extraction output must be CSV")
    if dest.resolve()==table.source:raise ValueError("choose a new file, never alter original PDF")
    with exclusive_csv(dest) as f:
        w=csv.writer(f);w.writerow([TRACE_PAGE,TRACE_LINE,*table.headers])
        # Numeric literals stay literal; text resembling an executable sheet
        # formula is prefixed with an apostrophe as in XLSX extraction.
        for line,values in table.rows:w.writerow([table.page,line,*[safe_text(v) for v in values]])
    return dest

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("input",type=Path);p.add_argument("--page",type=int);p.add_argument("--selection-file",type=Path,help="JSON list of explicitly reviewed page/range selections")
    p.add_argument("--header-line",type=int);p.add_argument("--last-line",type=int);p.add_argument("--starts")
    p.add_argument("--output",type=Path)
    p.add_argument("--inspect-local-text",action="store_true",help="Explicitly print extracted text in your local terminal (may contain private information)")
    args=p.parse_args(argv)
    if args.selection_file is not None:
        if args.output is None or args.page is not None or args.inspect_local_text or any(v is not None for v in (args.header_line,args.last_line,args.starts)):p.error("collection requires only selection-file and output")
        try:
            with args.selection_file.open("rb") as f:raw=f.read(65537)
            if len(raw)>65536:raise ValueError("selection file exceeds 64 KiB")
            tables=read_collection(args.input,json.loads(raw))
            export_collection(tables,args.output);print(f"Exported {sum(len(t.rows) for t in tables)} selected rows from {len(tables)} pages. Verify all amounts against original.")
        except (OSError,ValueError,csv.Error) as exc:p.exit(2,f"PDF collection refused: {exc}\n")
        return 0
    if args.page is None:p.error("choose a page or selection-file")
    if args.inspect_local_text and any(v is not None for v in (args.header_line,args.last_line,args.starts,args.output)):p.error("inspection and extraction are separate actions")
    if not args.inspect_local_text and any(v is None for v in (args.header_line,args.last_line,args.starts,args.output)):p.error("provide exact header/last/starts/output, or --inspect-local-text")
    try:
        page=read_page(args.input,args.page)
        if args.inspect_local_text:
            for i,line in enumerate(page.lines,1):print(f"{i:4d} | {line}")
        else:
            table=extract_table(page,args.header_line,args.last_line,parse_starts(args.starts))
            export_table(table,args.output);print(f"Exported {len(table.rows)} explicitly selected rows, PDF page {table.page}; verify extracted data against original.")
    except (OSError,ValueError,csv.Error) as exc:p.exit(2,f"PDF extraction refused: {exc}\n")
    return 0

if __name__=="__main__":raise SystemExit(main())
