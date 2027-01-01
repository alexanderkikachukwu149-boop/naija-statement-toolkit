"""Private, explicit statement-review journal bound to the normalized snapshot.

A user's disposition is an annotation, not verification, reconciliation or a ledger update.
A fingerprint identifies the normalized snapshot and recipe, not authenticity of a bank file.
"""
import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from statement_toolkit import (Transaction, BalanceCheck, single_currency, is_flagged,
                              review_reason, exclusive_csv, MAX_TRANSACTIONS)

VERSION=1
MAX_NOTE=1000
MAX_DECISIONS=5000
MAX_BYTES=10*1024*1024
STATUSES={"unreviewed":"Not reviewed","reviewed":"Reviewed","follow_up":"Needs follow-up"}
def canonical(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)

def _strict_object(pairs):
    obj={}
    for key,value in pairs:
        if key in obj:raise ValueError("duplicate JSON key")
        obj[key]=value
    return obj

def _bad_constant(_):
    raise ValueError("non-finite JSON values are invalid")

@dataclass(frozen=True)
class ReviewSnapshot:
    source: Path
    rows: tuple[Transaction,...]
    checks: tuple[tuple[int,BalanceCheck],...] | None
    recipe_json: str
    fingerprint: str
    currency: str

    @classmethod
    def capture(cls,source,rows,checks,recipe):
        rows=tuple(rows)
        if not rows or len(rows)>MAX_TRANSACTIONS:raise ValueError("invalid snapshot row count")
        ids={r.source_row for r in rows}
        if len(ids)!=len(rows):raise ValueError("snapshot row identifiers must be unique")
        if checks is not None and set(checks)!=ids:raise ValueError("balance evidence must cover the exact rows")
        currency=single_currency(rows)
        recipe_json=canonical(recipe)
        if len(recipe_json.encode("utf-8"))>100000:raise ValueError("mapping recipe too large")
        evidence=None if checks is None else tuple(sorted(checks.items()))
        digest=hashlib.sha256()
        digest.update(canonical({"format":"naija-review-snapshot-v1","currency":currency,"recipe":json.loads(recipe_json),"balance_checks":checks is not None}).encode("utf-8")+b"\n")
        by_row=checks or {}
        for r in rows:
            b=by_row.get(r.source_row)
            fields=asdict(r)
            if fields.get("origin_page") is None:fields.pop("origin_page",None)  # Preserve existing v1 CSV/OFX fingerprints.
            if fields.get("origin_method") is None:fields.pop("origin_method",None)
            digest.update(canonical({"row":fields,"balance":asdict(b) if b is not None else None}).encode("utf-8")+b"\n")
        return cls(Path(source).resolve(),rows,evidence,recipe_json,digest.hexdigest(),currency)

    @property
    def metadata(self):
        return {"fingerprint":self.fingerprint,"currency":self.currency,"row_count":len(self.rows),"recipe":json.loads(self.recipe_json),
                "fingerprint_scope":"normalized_snapshot_and_import_recipe_not_original_file"}

@dataclass(frozen=True)
class Decision:
    status: str
    note: str=""

class Journal:
    def __init__(self,snapshot):
        self.snapshot=snapshot
        self.rows={r.source_row:r for r in snapshot.rows}
        self.checks=dict(snapshot.checks or ())
        self.decisions={}
        self.flagged={r.source_row for r in snapshot.rows if is_flagged(r,self.checks)}

    def decision(self,line):
        if line not in self.rows:raise ValueError("unknown source row")
        return self.decisions.get(line,Decision("unreviewed"))

    def record(self,line,status,note=""):
        if type(line) is not int or line not in self.rows:raise ValueError("unknown source row")
        if not isinstance(status,str) or status not in STATUSES:raise ValueError("invalid review disposition")
        if not isinstance(note,str) or len(note)>MAX_NOTE or "\0" in note:raise ValueError("note must be text, at most 1,000 characters, without NUL")
        # Reject malformed surrogate codepoints rather than producing an invalid UTF-8 report.
        try:note.encode("utf-8")
        except UnicodeError:raise ValueError("note must be valid UTF-8 text") from None
        if status=="unreviewed" and not note:
            self.decisions.pop(line,None);return
        if line not in self.decisions and len(self.decisions)>=MAX_DECISIONS:raise ValueError("journal has reached 5,000 annotated rows")
        self.decisions[line]=Decision(status,note)

    def summary(self):
        reviewed=sum(d.status=="reviewed" for d in self.decisions.values())
        follow_up=sum(d.status=="follow_up" for d in self.decisions.values())
        flagged_reviewed=sum(self.decision(line).status=="reviewed" for line in self.flagged)
        return {"row_count":len(self.rows),"flagged":len(self.flagged),"reviewed":reviewed,"follow_up":follow_up,
                "unreviewed":len(self.rows)-reviewed-follow_up,"flagged_reviewed":flagged_reviewed}

    def filter(self,mode="flagged",query=""):
        if mode not in {"all","flagged",*STATUSES}:raise ValueError("unknown journal filter")
        q=query.strip().casefold();out=[]
        for line,r in self.rows.items():
            d=self.decision(line)
            if mode=="flagged" and line not in self.flagged:continue
            if mode in STATUSES and d.status!=mode:continue
            if q and q not in f"{line} {r.origin_row or ''} {r.date} {r.reference} {r.description} {d.note}".casefold():continue
            out.append(r)
        return out

    def evidence(self,line):
        r=self.rows[line]
        return review_reason(r,self.checks) if line in self.flagged else "No current issue flag; review does not certify the row."

    def document(self):
        return {"journal_version":VERSION,"report_type":"statement_review_annotations",
                "snapshot":self.snapshot.metadata,
                "decisions":[{"source_row":line,"origin_row":self.rows[line].origin_row,"status":d.status,"note":d.note,**({"origin_page":self.rows[line].origin_page} if self.rows[line].origin_page is not None else {}),**({"origin_method":self.rows[line].origin_method} if self.rows[line].origin_method else {})}
                             for line,d in sorted(self.decisions.items())]}

    def save(self,destination):
        dest=Path(destination)
        if dest.suffix.lower()!=".json":raise ValueError("journal destination must be .json")
        if dest.resolve()==self.snapshot.source:raise ValueError("choose a different file from the source")
        content=json.dumps(self.document(),ensure_ascii=False,indent=2,allow_nan=False)+"\n"
        if len(content.encode("utf-8"))>MAX_BYTES:raise ValueError("journal exceeds 10 MiB")
        with exclusive_csv(dest) as f:f.write(content)

    @classmethod
    def load(cls,snapshot,source):
        # Read a bounded amount even if the input size changes after an initial check.
        with Path(source).open("rb") as f:raw=f.read(MAX_BYTES+1)
        if len(raw)>MAX_BYTES:raise ValueError("journal exceeds 10 MiB")
        try:doc=json.loads(raw.decode("utf-8"),object_pairs_hook=_strict_object,parse_constant=_bad_constant)
        except (UnicodeError,json.JSONDecodeError,RecursionError) as exc:raise ValueError(f"invalid journal JSON: {exc}") from None
        if not isinstance(doc,dict) or set(doc)!={"journal_version","report_type","snapshot","decisions"}:
            raise ValueError("invalid journal schema")
        if type(doc["journal_version"]) is not int or doc["journal_version"]!=VERSION or doc["report_type"]!="statement_review_annotations":
            raise ValueError("unsupported journal version or kind")
        # Canonical equality is stricter than Python equality (booleans are not numbers).
        try:matches=canonical(doc["snapshot"])==canonical(snapshot.metadata)
        except (ValueError,TypeError,RecursionError):matches=False
        if not matches:raise ValueError("journal does not match the exact normalized snapshot and import recipe")
        records=doc["decisions"]
        if not isinstance(records,list) or len(records)>MAX_DECISIONS:raise ValueError("invalid journal decision list")
        journal=cls(snapshot);seen=set()
        for d in records:
            if not isinstance(d,dict) or set(d) not in ({"source_row","origin_row","status","note"},{"source_row","origin_row","origin_page","status","note"},{"source_row","origin_row","origin_page","origin_method","status","note"}):raise ValueError("invalid journal decision")
            line=d["source_row"]
            if type(line) is not int or line not in journal.rows or line in seen:raise ValueError("invalid or repeated source row")
            origin=d["origin_row"]
            if (origin is not None and type(origin) is not int) or origin!=journal.rows[line].origin_row:raise ValueError("worksheet row provenance mismatch")
            page=d.get("origin_page")
            if (page is not None and type(page) is not int) or page!=journal.rows[line].origin_page:raise ValueError("PDF page provenance mismatch")
            if d.get("origin_method")!=journal.rows[line].origin_method:raise ValueError("OCR method provenance mismatch")
            seen.add(line);journal.record(line,d["status"],d["note"])
        return journal
