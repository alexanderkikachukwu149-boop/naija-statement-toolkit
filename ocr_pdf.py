"""Optional offline OCR for one explicit scanned PDF page. Recognition is not verification."""
from dataclasses import dataclass
from pathlib import Path
from collections import defaultdict
from functools import lru_cache
import csv,hashlib,io,math,re,subprocess,tempfile
from pdf_import import MAX_PDF,MAX_PAGE,TRACE_PAGE,TRACE_LINE
from statement_toolkit import exclusive_csv,validate_headers,spreadsheet_safe
from xlsx_import import safe_text
from local_isolation import executable,sandbox_command,sandbox_status

TRACE_METHOD="__pdf_method"
METHOD="ocr_reviewed"
MAX_PIXELS=2200
MAX_SCAN_ROWS=300
MAX_SCAN_COLS=20
MAX_TSV=3*1024*1024
@dataclass(frozen=True)
class Word:
    x:int
    y:int
    w:int
    h:int
    confidence:float
    text:str

@dataclass(frozen=True)
class ScanPage:
    source:Path
    page:int
    digest:str
    width:int
    height:int
    pixels:bytes
    lines:tuple[tuple[Word,...],...]

def engine_paths():
    system=Path('/usr/bin/tesseract')
    model=Path('/usr/share/tesseract-ocr/5/tessdata/eng.traineddata')
    local=Path.home()/'.local/share/naija-statement-toolkit/ocr/usr'
    if system.is_file() and model.is_file():return system,model
    exe=local/'bin/tesseract';data=local/'share/tesseract-ocr/5/tessdata/eng.traineddata'
    if exe.is_file() and data.is_file():return exe,data
    raise ValueError("Offline OCR requires Tesseract and English language data; no cloud fallback.")

@lru_cache(maxsize=1)
def ocr_status():
    try:exe,model=engine_paths()
    except ValueError:return False,"Offline OCR is not installed (Tesseract or English language data missing)"
    if not executable('/usr/bin/pdftoppm'):return False,"Poppler pdftoppm is not installed/executable"
    ready,reason=sandbox_status()
    if not ready:return False,reason
    # Check the actual engine/model mounts inside the same isolation, no user input.
    extra=['--dir','/ocr','--ro-bind',str(exe),'/ocr/tesseract','--ro-bind',str(model),'/ocr/eng.traineddata']
    try:
        output=isolated(['/ocr/tesseract','--list-langs','--tessdata-dir','/ocr'],b'',65536,8,extra)
        if b'eng' not in output.splitlines():return False,"English OCR model unavailable inside the restricted namespace"
    except (OSError,ValueError):return False,"OCR engine/model could not initialize inside the restricted namespace"
    return True,"restricted namespace and English OCR model probe passed"

def available():return ocr_status()[0]

def isolated(args,raw,maximum,timeout,extra=()):
    argv=sandbox_command(args,cpu=35,memory=805306368,extra=extra,single_thread=True)
    try:
        with tempfile.TemporaryFile() as out,tempfile.TemporaryFile() as err:
            res=subprocess.run(argv,input=raw,stdout=out,stderr=err,timeout=timeout,check=False,env={'PATH':'/usr/bin','LANG':'C.UTF-8'})
            out.seek(0);data=out.read(maximum+1);err.seek(0);diagnostic=err.read(65536)
    except (OSError,subprocess.TimeoutExpired) as exc:raise ValueError("Local scan operation unavailable or timed out; no unsafe fallback.") from exc
    if res.returncode!=0 or len(data)>maximum or re.search(rb'(?:Syntax Error|Error:|Error opening data file)',diagnostic,re.I):
        raise ValueError("Isolated scan operation refused, exceeded limits, or failed; no partial extraction.")
    return data

def read_pgm(raw):
    m=re.match(rb'P5\n([0-9]{1,5}) ([0-9]{1,5})\n255\n',raw)
    if not m:raise ValueError("Unexpected raster format")
    w,h=map(int,m.groups());pixels=raw[m.end():]
    if not 1<=w<=MAX_PIXELS or not 1<=h<=MAX_PIXELS or len(pixels)!=w*h:raise ValueError("Raster dimensions exceed bounds")
    return w,h,pixels

def parse_words(tsv,w,h):
    try:
        records=csv.DictReader(io.StringIO(tsv.decode('utf-8')),delimiter='\t',quoting=csv.QUOTE_NONE)
        expected='level page_num block_num par_num line_num word_num left top width height conf text'.split()
        if records.fieldnames!=expected:raise ValueError("Unrecognized OCR data fields")
        lines=defaultdict(list);words=0
        for r in records:
            if None in r or any(v is None for v in r.values()):raise ValueError("Invalid OCR record")
            if r['level']!='5':continue
            v=r['text'].strip()
            if not v:continue
            words+=1
            if words>10000 or len(v)>256 or any(ord(c)<32 for c in v):raise ValueError("OCR word bounds exceeded")
            x,y,ww,hh=map(int,(r['left'],r['top'],r['width'],r['height']));confidence=float(r['conf'])
            if not (0<=x<w and 0<=y<h and 0<ww<=w-x and 0<hh<=h-y and math.isfinite(confidence) and 0<=confidence<=100):raise ValueError("Invalid OCR word geometry or confidence")
            key=tuple(int(r[k]) for k in ('block_num','par_num','line_num'))
            if any(k<1 for k in key):raise ValueError("Invalid OCR grouping")
            lines[key].append(Word(x,y,ww,hh,confidence,v))
    except (ValueError,UnicodeError,csv.Error) as exc:raise ValueError("Invalid or unsupported OCR output") from exc
    if not 1<=len(lines)<=2000:raise ValueError("No readable OCR lines, or too many")
    return tuple(tuple(sorted(line,key=lambda p:p.x)) for line in sorted(lines.values(),key=lambda l:(min(p.y for p in l),min(p.x for p in l))))

def read_scan(path,page):
    if type(page) is not int or not 1<=page<=MAX_PAGE:raise ValueError("Choose PDF page 1–500")
    if not available():raise ValueError("OCR, Poppler and working isolation tools are required; no cloud fallback")
    src=Path(path).resolve()
    with src.open('rb') as f:raw=f.read(MAX_PDF+1)
    if len(raw)>MAX_PDF or not raw.startswith(b'%PDF-'):raise ValueError("Choose a PDF within 15 MiB")
    raster=isolated(['/usr/bin/pdftoppm','-f',str(page),'-l',str(page),'-singlefile','-gray','-scale-to',str(MAX_PIXELS),'-'],raw,MAX_PIXELS**2+128,25)
    w,h,pixels=read_pgm(raster)
    exe,model=engine_paths()
    # Mount only these two files from the optional local package, not the home directory.
    extra=['--dir','/ocr','--ro-bind',str(exe),'/ocr/tesseract','--ro-bind',str(model),'/ocr/eng.traineddata']
    tsv=isolated(['/ocr/tesseract','stdin','stdout','--tessdata-dir','/ocr','-l','eng','--oem','1','--psm','6','-c','tessedit_create_tsv=1'],raster,MAX_TSV,45,extra)
    return ScanPage(src,page,hashlib.sha256(raw).hexdigest(),w,h,pixels,parse_words(tsv,w,h))

def suggest_starts(page,header):
    if type(header) is not int or not 1<=header<=len(page.lines):raise ValueError("Choose a valid OCR header line")
    words=page.lines[header-1]
    # Candidate starts based on wider gaps between header words, not semantic inference.
    widths=sorted(max(1,w.w//len(w.text)) for w in words)
    gap=max(12,widths[len(widths)//2]*2)
    starts=[max(0,words[0].x-8)]
    for previous,word in zip(words,words[1:]):
        if word.x-(previous.x+previous.w)>=gap:starts.append(max(0,word.x-8))
    if not 2<=len(starts)<=MAX_SCAN_COLS:raise ValueError("Set explicit pixel starts from the recognized text")
    return tuple(starts)

def select_table(page,header,last,starts):
    starts=tuple(starts)
    if type(header) is not int or type(last) is not int or not 1<=header<last<=len(page.lines) or last-header>MAX_SCAN_ROWS:
        raise ValueError("Select a header and at most 300 contiguous OCR rows")
    if not 2<=len(starts)<=MAX_SCAN_COLS or any(type(x) is not int or not 0<=x<page.width for x in starts) or tuple(sorted(set(starts)))!=starts:
        raise ValueError("Choose increasing pixel starts for 2–20 columns")
    def split(words,n):
        cells=[[] for _ in starts]
        for w in words:
            i=next((i for i in range(len(starts)-1,-1,-1) if w.x>=starts[i]),None)
            if i is None:raise ValueError(f"OCR line {n}: word before first column")
            if i+1<len(starts) and w.x+w.w>starts[i+1]:raise ValueError(f"OCR line {n}: column boundary crosses a word")
            cells[i].append(w.text)
        return tuple(' '.join(c) for c in cells)
    headers=tuple(validate_headers(split(page.lines[header-1],header)))
    if set(headers)&{TRACE_PAGE,TRACE_LINE,TRACE_METHOD} or any(spreadsheet_safe(h)!=h for h in headers):raise ValueError("Unsafe or reserved OCR header")
    rows=[]
    for n in range(header+1,last+1):
        words=page.lines[n-1];values=split(words,n)
        if not any(values) or values==headers:raise ValueError(f"OCR line {n}: empty or repeated header")
        rows.append((n,values,min(w.confidence for w in words)))
    return ScanReview(page,headers,rows)

class ScanReview:
    def __init__(self,page,headers,rows):
        self.page=page;self.headers=headers;self.rows=list(rows);self.confirmed=set();self.coverage=False
    def edit(self,index,column,value):
        if not 0<=index<len(self.rows) or not 0<=column<len(self.headers) or not isinstance(value,str) or len(value)>4096 or any(ord(c)<32 for c in value):
            raise ValueError("Invalid edit")
        n,values,confidence=self.rows[index];cells=list(values);cells[column]=value.strip()
        self.rows[index]=(n,tuple(cells),confidence);self.confirmed.discard(index);self.coverage=False
    def confirm(self,index,checked):
        if type(index) is not int or not 0<=index<len(self.rows) or type(checked) is not bool:raise ValueError("Invalid review selection")
        if checked:self.confirmed.add(index)
        else:self.confirmed.discard(index)
    def confirm_coverage(self,checked):
        if type(checked) is not bool:raise ValueError("Invalid coverage confirmation")
        self.coverage=checked
    @property
    def ready(self):return self.coverage and bool(self.rows) and len(self.confirmed)==len(self.rows)
    def export(self,dest):
        if not self.ready:raise ValueError("Confirm scan coverage and individually check every selected row against the scan")
        dest=Path(dest)
        if dest.suffix.lower()!='.csv' or dest.resolve()==self.page.source:raise ValueError("Choose a new CSV destination")
        with self.page.source.open('rb') as f:raw=f.read(MAX_PDF+1)
        if hashlib.sha256(raw).hexdigest()!=self.page.digest:raise ValueError("Source changed since review; read again")
        with exclusive_csv(dest) as f:
            writer=csv.writer(f);writer.writerow([TRACE_PAGE,TRACE_LINE,TRACE_METHOD,*self.headers])
            for n,values,_ in self.rows:writer.writerow([self.page.page,n,METHOD,*[safe_text(v) for v in values]])
        return dest
