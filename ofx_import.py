"""Restricted offline OFX/QFX checking/savings statement reader.

Supported: explicit OFX 2.x XML or bounded OFX 1.x SGML bank statements, one
account, booked movements, one supported CURDEF. No network, account identifiers
in reports, correction processing, pending/investment/credit-card feeds or FX.
"""
from collections import Counter
from dataclasses import dataclass,replace,field
from decimal import Decimal
from pathlib import Path
import datetime as dt
import hmac,json,secrets
import re
import xml.etree.ElementTree as ET
from statement_toolkit import Transaction, currency_precision, parse_currency_amount, parse_date, format_amount

MAX_BYTES=20*1024*1024
MAX_NODES=600000
MAX_ROWS=50000
MAX_DEPTH=32
# Per-process random key; never persist or export account identity tokens.
_SCOPE_KEY=secrets.token_bytes(32)
AGGREGATES={"OFX","SIGNONMSGSRSV1","SONRS","STATUS","FI","BANKMSGSRSV1","STMTTRNRS","STMTRS","BANKACCTFROM","BANKTRANLIST","STMTTRN","LEDGERBAL","AVAILBAL"}
LEAVES={"CODE","SEVERITY","MESSAGE","DTSERVER","LANGUAGE","DTPROFUP","DTACCTUP","ORG","FID","INTU.BID","INTU.USERID","TRNUID","CLTCOOKIE","CURDEF","BANKID","BRANCHID","ACCTID","ACCTTYPE","ACCTKEY","DTSTART","DTEND","TRNTYPE","DTPOSTED","TRNAMT","FITID","NAME","MEMO","DTUSER","DTAVAIL","CHECKNUM","REFNUM","SRVRTID","BALAMT","DTASOF","CORRECTFITID","CORRECTACTION","REVERSALFITID","RELFITID"}
KNOWN_TYPES={"CREDIT","DEBIT","INT","DIV","FEE","SRVCHG","DEP","ATM","POS","XFER","CHECK","PAYMENT","CASH","DIRECTDEP","DIRECTDEBIT","REPEATPMT","OTHER"}
ACCOUNTS={"CHECKING","SAVINGS","MONEYMRKT"}
TAG=re.compile(r"<(/?)([A-Z][A-Z0-9._-]{0,50})>")
STAMP=re.compile(r"([0-9]{8})(?:([0-9]{6})(\.[0-9]{1,3})?(\[([+-]?[0-9]{1,2}(?:\.[0-9]{1,2})?)(?::[A-Za-z0-9_+-]{1,12})?\])?)?\Z")
SIGNED=re.compile(r"[+-]?[0-9]+(?:\.[0-9]+)?\Z")
@dataclass(frozen=True)
class OFXResult:
    rows: tuple[Transaction,...]
    syntax: str
    currency: str
    ledger_balance: int|None
    ledger_date: str|None
    available_balance: int|None
    available_date: str|None
    _account_scope: bytes|None=field(default=None,repr=False,compare=False)

    @property
    def account_scope(self):
        """Ephemeral in-process source-metadata comparison token; never serialize."""
        return self._account_scope

def posted(value):
    m=STAMP.fullmatch(value)
    if not m:raise ValueError("unsupported OFX posted date/time")
    base,clock,fraction,zone,offset=m.groups()
    day=parse_date(base[:4]+"-"+base[4:6]+"-"+base[6:],"iso")
    if clock is None:return day,None,False
    try:dt.time.fromisoformat(clock[:2]+":"+clock[2:4]+":"+clock[4:6])
    except ValueError:raise ValueError("invalid OFX clock time") from None
    if offset is not None and abs(Decimal(offset))>14:raise ValueError("invalid OFX timezone offset")
    return day,clock[:2]+":"+clock[2:4]+":"+clock[4:6]+(fraction or "")+(zone or ""),True

def amount(value,currency):
    if not SIGNED.fullmatch(value):raise ValueError("OFX amounts require an explicit decimal-period number without grouping")
    return parse_currency_amount(value,currency)

def xml_tree(text):
    # Decode only UTF-8/ASCII before checking declarations. No DTD/entity expansion.
    if re.search(r"<!\s*(?:DOCTYPE|ENTITY)",text,re.I):raise ValueError("OFX DTD/entity declarations are not supported")
    enc=re.match(r'\s*<\?xml[^>]*encoding\s*=\s*["\']([^"\']+)["\']',text,re.I)
    if enc and enc.group(1).lower() not in {"utf-8","utf8","us-ascii","ascii"}:raise ValueError("unsupported XML character encoding")
    header=re.search(r"<\?OFX\s+(.*?)\?>",text,re.S|re.I)
    if header:
        version=re.search(r'\bVERSION\s*=\s*["\']([^"\']+)["\']',header.group(1),re.I)
        security=re.search(r'\bSECURITY\s*=\s*["\']([^"\']+)["\']',header.group(1),re.I)
        if version and not re.fullmatch(r"2[0-9]{2}",version.group(1)):raise ValueError("unsupported XML OFX version")
        if security and security.group(1).upper()!="NONE":raise ValueError("protected OFX is not supported")
    parser=ET.XMLPullParser(events=("start","end"))
    root=None;depth=nodes=0
    try:
        for i in range(0,len(text),65536):
            parser.feed(text[i:i+65536])
            for event,node in parser.read_events():
                if event=="start":
                    depth+=1;nodes+=1
                    if root is None:root=node
                    if depth>MAX_DEPTH or nodes>MAX_NODES:raise ValueError("OFX XML structural limit exceeded")
                    if node.attrib or not isinstance(node.tag,str) or "}" in node.tag:raise ValueError("unsupported XML attributes or namespaces")
                else:depth-=1
        parser.close()
    except ET.ParseError as exc:raise ValueError("invalid or unsupported OFX XML") from exc
    if root is None or depth!=0:raise ValueError("missing OFX root")
    return root

def sgml_body(raw):
    header,sep,body=raw.replace(b"\r\n",b"\n").partition(b"\n\n")
    if not sep or len(header)>4096:raise ValueError("legacy OFX header requires a blank line")
    try:lines=header.decode("ascii").splitlines()
    except UnicodeError:raise ValueError("invalid legacy OFX header") from None
    fields={}
    allowed={"OFXHEADER","DATA","VERSION","SECURITY","ENCODING","CHARSET","COMPRESSION","OLDFILEUID","NEWFILEUID"}
    for line in lines:
        key,colon,value=line.partition(":")
        if not colon or key not in allowed or key in fields:raise ValueError("unsupported or duplicate legacy OFX header")
        fields[key]=value.strip().upper()
    if fields.get("OFXHEADER")!="100" or fields.get("DATA")!="OFXSGML" or not re.fullmatch(r"1[0-9]{2}",fields.get("VERSION","")):
        raise ValueError("unsupported legacy OFX version")
    if fields.get("SECURITY","NONE")!="NONE" or fields.get("COMPRESSION","NONE")!="NONE":
        raise ValueError("encrypted/compressed OFX is not supported")
    enc=fields.get("ENCODING");charset=fields.get("CHARSET","NONE")
    if enc in {"USASCII","ASCII"} and charset in {"1252","WINDOWS-1252"}:codec="cp1252"
    elif enc in {"USASCII","ASCII"} and charset in {"NONE","USASCII","ASCII"}:codec="ascii"
    elif enc in {"UTF-8","UTF8"} and charset in {"NONE","UTF-8","UTF8"}:codec="utf-8"
    else:raise ValueError("unsupported legacy OFX encoding/charset")
    try:return body.decode(codec)
    except UnicodeError:raise ValueError("invalid legacy OFX text encoding") from None

def sgml_tree(text):
    # A known-tag tokenizer, not HTML recovery or arbitrary SGML. Aggregates
    # require explicit closing tags; known scalar values may omit theirs.
    root=None;stack=[];pending=None;last=0;nodes=0
    def content(segment):
        nonlocal pending
        if "<" in segment or "\x00" in segment:raise ValueError("unsupported legacy OFX markup")
        if pending is not None:
            # Decode only predefined entities once. No entity definitions, no external fetch.
            entities={"amp":"&","lt":"<","gt":">","quot":'"',"apos":"'"}
            pending.text=re.sub(r"&(?:amp|lt|gt|quot|apos);",lambda m:entities[m.group()[1:-1]],segment.strip())
            pending=None
        elif segment.strip():raise ValueError("unexpected text outside OFX scalar")
    for m in TAG.finditer(text):
        segment=text[last:m.start()]
        old_pending=pending
        content(segment);last=m.end()
        close,name=m.groups()
        if close:
            if old_pending is not None and old_pending.tag==name:continue
            if not stack or stack[-1].tag!=name:raise ValueError("unbalanced or unsupported legacy OFX tag")
            stack.pop();continue
        nodes+=1
        if nodes>MAX_NODES or len(stack)>=MAX_DEPTH:raise ValueError("legacy OFX structural limit exceeded")
        if name not in AGGREGATES and name not in LEAVES:raise ValueError("unsupported legacy OFX element (possibly another message or transaction type)")
        node=ET.Element(name)
        if stack:stack[-1].append(node)
        elif root is None and name=="OFX":root=node
        else:raise ValueError("unexpected legacy OFX root or trailing element")
        if name in AGGREGATES:stack.append(node)
        else:pending=node
    content(text[last:])
    if root is None or stack:raise ValueError("unclosed legacy OFX aggregate")
    return root

def one(parent,tag,required=True):
    values=parent.findall(tag)
    if len(values)>1 or (required and len(values)!=1):raise ValueError("missing or repeated OFX "+tag)
    return values[0] if values else None

def scalar(parent,tag,required=True,limit=1024):
    node=one(parent,tag,required)
    if node is None:return ""
    if len(node):raise ValueError("unexpected nested OFX "+tag)
    value=(node.text or "").strip()
    if (required and not value) or len(value)>limit or "\0" in value:raise ValueError("invalid OFX "+tag)
    return value

def only(parent,allowed):
    if (parent.text or "").strip():raise ValueError("unexpected OFX aggregate text")
    for node in parent:
        if node.tag not in allowed:raise ValueError("unsupported OFX element "+str(node.tag))
        if (node.tail or "").strip():raise ValueError("unexpected OFX aggregate tail")

def status(parent):
    s=one(parent,"STATUS")
    only(s,{"CODE","SEVERITY","MESSAGE"})
    if scalar(s,"CODE")!="0":raise ValueError("OFX response status is not successful")

def balance(statement,tag,currency):
    node=one(statement,tag,False)
    if node is None:return None,None
    only(node,{"BALAMT","DTASOF"})
    value=amount(scalar(node,"BALAMT"),currency)
    date,_,_=posted(scalar(node,"DTASOF"))
    return value,date

def read_ofx(path):
    with Path(path).open("rb") as f:raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError("OFX exceeds 20 MiB")
    if b"\x00" in raw:raise ValueError("unsupported OFX binary or UTF-16 encoding")
    if raw.startswith(b"OFXHEADER:100"):
        syntax="OFX 1.x SGML";root=sgml_tree(sgml_body(raw))
    else:
        try:text=raw.decode("utf-8-sig")
        except UnicodeError:raise ValueError("XML OFX requires UTF-8/ASCII encoding") from None
        syntax="OFX 2.x XML";root=xml_tree(text)
    if root.tag!="OFX":raise ValueError("expected OFX root")
    only(root,{"SIGNONMSGSRSV1","BANKMSGSRSV1"})
    signon=one(root,"SIGNONMSGSRSV1",False)
    if signon is not None:
        only(signon,{"SONRS"});sonrs=one(signon,"SONRS");status(sonrs)
        only(sonrs,{"STATUS","DTSERVER","LANGUAGE","DTPROFUP","DTACCTUP","FI","INTU.BID","INTU.USERID"})
        for tag in ("DTSERVER","LANGUAGE","DTPROFUP","DTACCTUP","INTU.BID","INTU.USERID"):scalar(sonrs,tag,False)
        fi=one(sonrs,"FI",False)
        if fi is not None:
            only(fi,{"ORG","FID"});scalar(fi,"ORG",False);scalar(fi,"FID",False)
    bank=one(root,"BANKMSGSRSV1");only(bank,{"STMTTRNRS"})
    response=one(bank,"STMTTRNRS");only(response,{"TRNUID","STATUS","STMTRS","CLTCOOKIE"});status(response)
    scalar(response,"TRNUID",False);scalar(response,"CLTCOOKIE",False)
    statement=one(response,"STMTRS")
    only(statement,{"CURDEF","BANKACCTFROM","BANKTRANLIST","LEDGERBAL","AVAILBAL"})
    currency=scalar(statement,"CURDEF",limit=3);currency_precision(currency)
    account=one(statement,"BANKACCTFROM");only(account,{"BANKID","BRANCHID","ACCTID","ACCTTYPE","ACCTKEY"})
    # Account scope is metadata as supplied by the file, not proof of ownership.
    # Keep raw identifiers only as local parser variables, then create a keyed,
    # non-persistent comparison token. Missing BANKID means scope unknown.
    account_id=scalar(account,"ACCTID",limit=256)
    institution=scalar(account,"BANKID",False,limit=256)
    branch=scalar(account,"BRANCHID",False,limit=256)
    account_key=scalar(account,"ACCTKEY",False,limit=256)
    account_type=scalar(account,"ACCTTYPE")
    if account_type not in ACCOUNTS:raise ValueError("only checking, savings and money-market bank statements are supported")
    scope=None
    if institution:
        # JSON tuple framing preserves leading zeros, exact case and separators.
        # Optional branch/key disagreement is intentionally conservative.
        payload=json.dumps([institution,account_id,account_type,branch,account_key],ensure_ascii=False,separators=(",",":")).encode("utf-8")
        scope=hmac.digest(_SCOPE_KEY,payload,"sha256")
    transactions=one(statement,"BANKTRANLIST")
    only(transactions,{"DTSTART","DTEND","STMTTRN"})
    for tag in ("DTSTART","DTEND"):posted(scalar(transactions,tag))
    rows=[]
    for ordinal,node in enumerate(transactions.findall("STMTTRN"),1):
        if ordinal>MAX_ROWS:raise ValueError("OFX exceeds 50,000 transaction limit")
        only(node,{"TRNTYPE","DTPOSTED","TRNAMT","FITID","NAME","MEMO","DTUSER","DTAVAIL","CHECKNUM","REFNUM","SRVRTID"})
        kind=scalar(node,"TRNTYPE")
        if kind not in KNOWN_TYPES:raise ValueError("unsupported OFX transaction type")
        day,clock,has_time=posted(scalar(node,"DTPOSTED"))
        signed=amount(scalar(node,"TRNAMT"),currency)
        if not signed:raise ValueError("zero OFX transaction amount is outside the movement subset")
        fitid=scalar(node,"FITID",limit=255)
        name=scalar(node,"NAME",False);memo=scalar(node,"MEMO",False)
        # Other recognized metadata is not normalized; reject nested/duplicate values.
        for tag in ("DTUSER","DTAVAIL","CHECKNUM","REFNUM","SRVRTID"):scalar(node,tag,False)
        description=" · ".join(x for x in (name,memo) if x) or kind
        rows.append(Transaction(ordinal,day,description,fitid,max(-signed,0),max(signed,0),
                                time=clock,has_time=has_time,currency_basis="ofx_curdef",currency=currency))
    if not rows:raise ValueError("OFX contains no booked transactions")
    if sum(1 for _ in root.iter("STMTTRN"))!=len(rows):raise ValueError("unexpected OFX transaction outside the selected bank statement")
    counts=Counter(r.reference for r in rows)
    rows=tuple(replace(r,possible_duplicate=counts[r.reference]>1) for r in rows)
    ledger,ledger_date=balance(statement,"LEDGERBAL",currency)
    available,available_date=balance(statement,"AVAILBAL",currency)
    return OFXResult(rows,syntax,currency,ledger,ledger_date,available,available_date,scope)

def metadata(result):
    return {"syntax":result.syntax,"currency":result.currency,
            "reported_ledger_balance":None if result.ledger_balance is None else format_amount(result.ledger_balance,result.currency),
            "ledger_date":result.ledger_date,"reported_available_balance":None if result.available_balance is None else format_amount(result.available_balance,result.currency),
            "available_date":result.available_date,"source_row_kind":"ofx_transaction_ordinal"}

def main(argv=None):
    import argparse,csv,sys,json
    from statement_toolkit import export,export_summary,export_issues,summarize
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("input",type=Path);p.add_argument("output",type=Path,nargs="?")
    p.add_argument("--preview",action="store_true")
    p.add_argument("--output-kind",choices=["transactions","summary","issues"],default="transactions")
    a=p.parse_args(argv)
    if a.preview==(a.output is not None):p.error("choose --preview OR a new output file")
    if a.preview and a.output_kind!="transactions":p.error("--output-kind applies only to saved reports")
    try:
        result=read_ofx(a.input);meta=metadata(result)
        if a.output:
            if a.output.resolve()==a.input.resolve():raise ValueError("choose a different output from the original OFX/QFX")
            if a.output_kind=="summary":export_summary(result.rows,a.output,source_metadata=meta)
            elif a.output_kind=="issues":export_issues(result.rows,a.output)
            else:export(result.rows,a.output)
        print(summarize(result.rows))
        print(json.dumps(meta,ensure_ascii=False))
        print("Reported statement balances are not verified; per-transaction balance checks are unavailable.")
    except (OSError,ValueError,csv.Error,UnicodeError) as exc:
        print(f"Cannot import OFX/QFX: {exc}",file=sys.stderr);return 1
    return 0

if __name__=="__main__":raise SystemExit(main())
