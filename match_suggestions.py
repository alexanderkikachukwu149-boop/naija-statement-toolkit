"""Conservative match suggestions on an exact comparison report, never auto-pairing."""
from bisect import bisect_left,bisect_right
from collections import Counter,defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path
import csv
from statement_toolkit import Transaction,format_amount,source_row_kind,spreadsheet_safe,exclusive_csv
from statement_compare import Report

STATUS={"candidate":"Review candidate","ambiguous":"Multiple possibilities","none":"No amount/date candidate","withheld":"Withheld — duplicate hint"}
SAMPLE_LIMIT=3
@dataclass(frozen=True)
class Suggestion:
    side:str
    row:Transaction
    status:str
    count:int
    examples:tuple[Transaction,...]
    reason:str

@dataclass(frozen=True)
class Suggestions:
    report:Report
    window_days:int
    results:tuple[Suggestion,...]
    @property
    def counts(self):return Counter(x.status for x in self.results)

def suggest(report,window_days):
    if type(window_days) is not int or not 0<=window_days<=7:raise ValueError("choose an explicit whole-day window from 0 to 7")
    # Only unresolved exact-report rows. Never reconsider already paired references.
    pending={"a":[],"b":[]}
    for entry in report.entries:
        if entry.status in {"aligned","changed"}:continue
        for side,row in (("a",entry.a),("b",entry.b)):
            if row is not None:pending[side].append((row,entry.status=="ambiguous" or row.possible_duplicate))
    indexed={}
    for side,items in pending.items():
        buckets=defaultdict(list)
        for row,held in items:
            if not held:buckets[(row.debit,row.credit)].append((date.fromisoformat(row.date).toordinal(),row))
        indexed[side]={key:(tuple(x[0] for x in ordered),tuple(x[1] for x in ordered))
                       for key,group in buckets.items() for ordered in [sorted(group,key=lambda x:(x[0],x[1].source_row))]}
    def span(side,row):
        days,rows=indexed[side].get((row.debit,row.credit),((),()))
        day=date.fromisoformat(row.date).toordinal()
        return rows,bisect_left(days,day-window_days),bisect_right(days,day+window_days)
    results=[]
    for side,items in pending.items():
        other="b" if side=="a" else "a"
        for row,held in items:
            if held:
                results.append(Suggestion(side,row,"withheld",0,(),"Repeated reference or existing source duplicate hint; not eligible for amount/date suggestions."));continue
            rows,start,end=span(other,row)
            count=end-start;samples=rows[start:min(end,start+SAMPLE_LIMIT)]
            if not count:
                state="none";reason="No unresolved opposite-source row with the same debit and credit amounts within the selected date window."
            elif count==1:
                reverse,lo,hi=span(side,samples[0])
                if hi-lo==1:
                    state="candidate"
                    delta=abs((date.fromisoformat(row.date)-date.fromisoformat(samples[0].date)).days)
                    reference=("Both references are missing." if not row.reference.strip() and not samples[0].reference.strip() else
                               "One reference is missing." if not row.reference.strip() or not samples[0].reference.strip() else
                               "The explicit references differ.")
                    reason=f"Mutually unique unresolved amount/date candidate ({delta} day difference). {reference} Confirm with source evidence; not a matched transaction."
                else:
                    state="ambiguous";reason=f"One opposite-source candidate, but that row has {hi-lo} possible counterparts. No pair chosen."
            else:
                state="ambiguous";reason=f"{count} opposite-source candidates. No pair chosen; showing at most {SAMPLE_LIMIT} chronological examples."
            results.append(Suggestion(side,row,state,count,tuple(samples),reason))
    return Suggestions(report,window_days,tuple(results))

def filter_suggestions(suggestions,mode="all",query=""):
    if mode not in {"all","a","b",*STATUS}:raise ValueError("unknown suggestion view")
    q=query.casefold().strip();items=[]
    for item in suggestions.results:
        if mode in {"a","b"} and item.side!=mode:continue
        if mode in STATUS and item.status!=mode:continue
        if q and q not in " ".join([STATUS[item.status],str(item.row.source_row),item.row.reference,item.row.date,item.row.description,item.reason]).casefold():continue
        items.append(item)
    return items

def export_suggestions(suggestions,destination):
    dest=Path(destination);report=suggestions.report
    if dest.suffix.lower()!=".csv":raise ValueError("suggestion report needs a .csv extension")
    if dest.resolve() in (report.a.source,report.b.source):raise ValueError("choose a different destination from the original sources")
    currency=report.a.currency
    has_ocr=any(r.origin_method for r in (*report.a.rows,*report.b.rows))
    with exclusive_csv(dest) as f:
        w=csv.writer(f)
        fields=["report_type","currency","window_days","account_scope_status","source_side","source_file","other_source_file","source_row","source_row_kind","worksheet_row","original_pdf_page","original_pdf_line","date","reference","debit","credit","finding","candidate_count","reason"]
        if has_ocr:fields.append("original_pdf_method")
        detail=["row","row_kind","worksheet_row","original_pdf_page","original_pdf_line","date","reference"]+(["original_pdf_method"] if has_ocr else [])
        w.writerow(fields+[f"example_{i}_{field}" for i in range(1,SAMPLE_LIMIT+1) for field in detail])
        for item in suggestions.results:
            r=item.row;src=report.a.source if item.side=="a" else report.b.source
            other=report.b.source if item.side=="a" else report.a.source
            row=["unresolved_suggestions_not_matches",currency,suggestions.window_days,report.account_scope_status,item.side.upper(),spreadsheet_safe(src.name),spreadsheet_safe(other.name),
                 r.source_row,source_row_kind(r),r.origin_row or "" if r.origin_page is None else "",r.origin_page or "",r.origin_row or "" if r.origin_page is not None else "",r.date,spreadsheet_safe(r.reference),format_amount(r.debit,currency),format_amount(r.credit,currency),item.status,item.count,item.reason]
            if has_ocr:row.append(r.origin_method or "")
            for sample in item.examples:
                row.extend([sample.source_row,source_row_kind(sample),sample.origin_row or "" if sample.origin_page is None else "",sample.origin_page or "",sample.origin_row or "" if sample.origin_page is not None else "",sample.date,spreadsheet_safe(sample.reference)]+([sample.origin_method or ""] if has_ocr else []))
            row.extend([""]*((SAMPLE_LIMIT-len(item.examples))*len(detail)))
            w.writerow(row)
