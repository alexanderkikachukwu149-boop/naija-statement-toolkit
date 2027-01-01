"""Local, non-destructive comparison of two explicitly normalized statement snapshots."""
import argparse
import csv
from collections import Counter, defaultdict
from dataclasses import dataclass,field
import hmac
from pathlib import Path
from statement_toolkit import (Transaction, normalize, load_mapping, single_currency,
                              format_amount, spreadsheet_safe, exclusive_csv, MAX_TRANSACTIONS,source_row_kind)

STATUSES = {
    "aligned": "Fields align",
    "changed": "Fields differ",
    "only_a": "Only in A",
    "only_b": "Only in B",
    "ambiguous": "Repeated reference",
    "no_reference": "No reference",
}

@dataclass(frozen=True)
class Snapshot:
    source: Path
    rows: tuple[Transaction, ...]
    currency: str
    _account_scope: bytes|None=field(default=None,repr=False,compare=False)

    @classmethod
    def from_rows(cls, source, rows, *, account_scope=None):
        rows = tuple(rows)
        if not rows or len(rows) > MAX_TRANSACTIONS:
            raise ValueError("each snapshot needs 1 to 100,000 normalized rows")
        currency = single_currency(rows)
        if len({r.source_row for r in rows}) != len(rows):
            raise ValueError("source row numbers must be unique per snapshot")
        if account_scope is not None and (not isinstance(account_scope,bytes) or len(account_scope)!=32 or any(source_row_kind(r)!="ofx_transaction_ordinal" for r in rows)):
            raise ValueError("invalid in-process OFX account scope")
        return cls(Path(source).resolve(), rows, currency, account_scope)

    @classmethod
    def from_ofx(cls,source):
        from ofx_import import read_ofx
        result=read_ofx(source)
        return cls.from_rows(source,result.rows,account_scope=result.account_scope)

    @property
    def period(self):
        return min(r.date for r in self.rows), max(r.date for r in self.rows)

@dataclass(frozen=True)
class Entry:
    a: Transaction | None
    b: Transaction | None
    status: str
    reason: str

@dataclass(frozen=True)
class Report:
    a: Snapshot
    b: Snapshot
    entries: tuple[Entry, ...]
    account_scope_status: str="user_confirmation_only"

    @property
    def counts(self):
        return Counter(e.status for e in self.entries)

def scope_status(a,b):
    if a is None or b is None:return "not_captured"
    if a._account_scope is None or b._account_scope is None:return "user_confirmation_only"
    return "source_metadata_agrees" if hmac.compare_digest(a._account_scope,b._account_scope) else "source_metadata_differs"

SCOPE_LABELS={
    "not_captured":"Capture both sources first.",
    "user_confirmation_only":"Account scope unknown from source metadata; user confirmation only.",
    "source_metadata_agrees":"Source account metadata agrees; user confirmation still required, not ownership verification.",
    "source_metadata_differs":"Source institution/account metadata differs. Comparison blocked.",
}

def compare(a, b, *, confirmed=False):
    if confirmed is not True:
        raise ValueError("explicitly confirm the same account, currency and movement direction")
    if a.source == b.source or (a.source.exists() and b.source.exists() and a.source.samefile(b.source)):
        raise ValueError("choose two different source files")
    if a.currency != b.currency:
        raise ValueError("comparison requires one shared currency; no conversion")
    scope=scope_status(a,b)
    if scope=="source_metadata_differs":
        raise ValueError("source institution/account metadata differs; compare refused even with user confirmation")
    # References are exact, case-sensitive, and never inferred from amounts or descriptions.
    a_refs, b_refs = defaultdict(list), defaultdict(list)
    for r in a.rows:
        if r.reference.strip(): a_refs[r.reference].append(r)
    for r in b.rows:
        if r.reference.strip(): b_refs[r.reference].append(r)
    result = []
    matched_b = set()
    def classify(row, side):
        is_a = side == "a"
        count_a, count_b = len(a_refs.get(row.reference, ())), len(b_refs.get(row.reference, ()))
        if not row.reference.strip():
            return Entry(row if is_a else None, None if is_a else row, "no_reference",
                         "No reference; no automatic pairing by amount or description.")
        if count_a > 1 or count_b > 1:
            return Entry(row if is_a else None, None if is_a else row, "ambiguous",
                         f"Reference occurs {count_a} time(s) in A and {count_b} time(s) in B; no pair inferred.")
        return Entry(row if is_a else None, None if is_a else row, "only_" + side,
                     "Unique reference not found in the other selected export; check date coverage and source.")
    for left in a.rows:
        other = b_refs.get(left.reference, ())
        if left.reference.strip() and len(a_refs[left.reference]) == 1 and len(other) == 1:
            right = other[0]
            matched_b.add(right.source_row)
            fields = [f for f in ("date", "debit", "credit") if getattr(left, f) != getattr(right, f)]
            if left.has_time and right.has_time and left.time != right.time: fields.append("time")
            if left.reported_balance is not None and right.reported_balance is not None and left.reported_balance != right.reported_balance:
                fields.append("reported balance")
            if fields:
                result.append(Entry(left, right, "changed", "Different: " + ", ".join(fields) + "."))
            else:
                result.append(Entry(left, right, "aligned", "Exact unique reference; date and debit/credit align. Time and balance compared only if present on both."))
        else: result.append(classify(left,"a"))
    for right in b.rows:
        if right.source_row not in matched_b: result.append(classify(right,"b"))
    return Report(a,b,tuple(result),scope)

def filter_entries(report, mode="all", query=""):
    if mode not in {"all","review",*STATUSES}:
        raise ValueError("unknown comparison filter")
    q=query.casefold().strip()
    result=[]
    for e in report.entries:
        if mode=="review" and e.status=="aligned":continue
        if mode not in {"all","review"} and e.status!=mode:continue
        if q and q not in " ".join([STATUSES[e.status],e.reason,*[f"{r.reference} {r.date} {r.source_row} {r.description}" for r in (e.a,e.b) if r]]).casefold():continue
        result.append(e)
    return result

def export_comparison(report,destination):
    dest=Path(destination)
    if dest.suffix.lower()!=".csv":raise ValueError("comparison output needs a .csv extension")
    if dest.resolve() in (report.a.source,report.b.source):raise ValueError("choose a new destination; never change source exports")
    currency=report.a.currency
    has_ocr=any(r.origin_method for r in (*report.a.rows,*report.b.rows))
    def values(r):
        if r is None:return [""]*(12+has_ocr)
        return [r.source_row,r.origin_row or "" if r.origin_page is None else "",r.date,r.time or "",spreadsheet_safe(r.reference),
                format_amount(r.debit,currency),format_amount(r.credit,currency),
                "" if r.reported_balance is None else format_amount(r.reported_balance,currency),
                "yes" if r.possible_duplicate else "no",source_row_kind(r),r.origin_page or "",r.origin_row or "" if r.origin_page is not None else ""]+([r.origin_method or ""] if has_ocr else [])
    columns=["source_row","worksheet_row","date","time","reference","debit","credit","reported_balance","source_duplicate_hint","source_row_kind","original_pdf_page","original_pdf_line"]+(["original_pdf_method"] if has_ocr else [])
    with exclusive_csv(dest) as f:
        w=csv.writer(f)
        w.writerow(["report_type","currency","status","reason","source_a","source_b","account_scope_status",
                    *["a_"+x for x in columns],*["b_"+x for x in columns]])
        for e in report.entries:
            w.writerow(["comparison_not_reconciliation",currency,e.status,e.reason,
                        spreadsheet_safe(report.a.source.name),spreadsheet_safe(report.b.source.name),report.account_scope_status,
                        *values(e.a),*values(e.b)])

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("a",type=Path);p.add_argument("b",type=Path);p.add_argument("output",type=Path,nargs="?")
    for side in ("a","b"):
        p.add_argument("--"+side+"-profile",choices=["split","signed","bankstract","custom","ofx"],required=True)
        p.add_argument("--"+side+"-date",choices=["iso","dmy","mdy"],required=True)
        p.add_argument("--"+side+"-mapping",type=Path)
    p.add_argument("--confirm-same-account",action="store_true",help="Assert same account, currency and movement direction")
    p.add_argument("--preview",action="store_true")
    p.add_argument("--suggest-window",type=int,choices=range(8),metavar="DAYS",help="Optional unresolved-match suggestions using 0–7 day window; no automatic pairing")
    args=p.parse_args(argv)
    if args.preview == (args.output is not None):p.error("choose --preview OR a new output CSV")
    if not args.confirm_same_account:p.error("--confirm-same-account is required")
    try:
        snapshots=[]
        for side in ("a","b"):
            src=getattr(args,side);mapping=getattr(args,side+"_mapping")
            profile=getattr(args,side+"_profile")
            if profile!="custom" and mapping is not None:raise ValueError("mapping requires custom profile")
            if profile=="ofx":
                if getattr(args,side+"_date")!="iso":raise ValueError("OFX requires --date iso")
                snapshots.append(Snapshot.from_ofx(src))
            else:snapshots.append(Snapshot.from_rows(src,normalize(src,profile,getattr(args,side+"_date"),load_mapping(mapping) if mapping else None)))
        report=compare(*snapshots,confirmed=True)
        print(f"{report.a.currency} | A: {len(report.a.rows)} rows | B: {len(report.b.rows)} rows | {len(report.entries)} comparison entries")
        print(SCOPE_LABELS[report.account_scope_status])
        print(" | ".join(f"{STATUSES[key]}: {report.counts[key]}" for key in STATUSES))
        if args.suggest_window is not None:
            from match_suggestions import suggest,export_suggestions,STATUS
            found=suggest(report,args.suggest_window)
            print(f"Unresolved-source suggestions (±{found.window_days} day(s), not matches): "+ " | ".join(f"{STATUS[key]}: {found.counts[key]}" for key in STATUS))
            if args.output:export_suggestions(found,args.output)
        elif args.output:export_comparison(report,args.output)
    except (ValueError,OSError,csv.Error,UnicodeError) as exc:
        p.exit(2,f"Cannot compare: {exc}\n")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
