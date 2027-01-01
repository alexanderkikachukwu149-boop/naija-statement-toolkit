"""Observed monthly user-category movements; comparisons within one exact currency snapshot."""
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
import csv,hashlib
from review_journal import canonical
from statement_categories import UNCATEGORIZED
from statement_toolkit import exclusive_csv,format_amount,spreadsheet_safe

NOTE="Observed selected source rows only. Months may be incomplete; absent category in an observed month means no rows with that label, not proof of zero actual activity. User labels are not accounting classifications."

@dataclass(frozen=True)
class Bucket:
    label:str|None
    rows:tuple
    credits:int
    debits:int
    duplicate_hints:int
    @property
    def net(self):return self.credits-self.debits
    @property
    def count(self):return len(self.rows)

@dataclass(frozen=True)
class Period:
    month:str
    groups:tuple[Bucket,...]
    first_date:str
    last_date:str
    rows:int
    credits:int
    debits:int
    @property
    def net(self):return self.credits-self.debits

@dataclass(frozen=True)
class Trends:
    snapshot_fingerprint:str
    classification_fingerprint:str
    currency:str
    scope:str
    periods:tuple[Period,...]

@dataclass(frozen=True)
class Change:
    label:str|None
    a:Bucket
    b:Bucket
    @property
    def credit_change(self):return self.b.credits-self.a.credits
    @property
    def debit_change(self):return self.b.debits-self.a.debits
    @property
    def net_change(self):return self.b.net-self.a.net

@dataclass(frozen=True)
class Comparison:
    a:Period
    b:Period
    changes:tuple[Change,...]

def classification_fingerprint(session):
    return hashlib.sha256(canonical(session.document()).encode("utf-8")).hexdigest()

def _bucket(label,rows):
    rows=tuple(sorted(rows,key=lambda r:(r.date,r.source_row)))
    return Bucket(label,rows,sum(r.credit for r in rows),sum(r.debit for r in rows),sum(r.possible_duplicate for r in rows))

def category_trends(session):
    by_month=defaultdict(lambda:defaultdict(list))
    for row in session.rows.values():
        by_month[row.date[:7]][session.assignment(row.source_row).label].append(row)
    periods=[]
    for month,groups in sorted(by_month.items()):
        buckets=tuple(sorted((_bucket(label,rows) for label,rows in groups.items()),key=lambda g:(g.label is None,-g.debits,-g.credits,(g.label or "").casefold())))
        dates=[r.date for g in buckets for r in g.rows]
        periods.append(Period(month,buckets,min(dates),max(dates),sum(g.count for g in buckets),sum(g.credits for g in buckets),sum(g.debits for g in buckets)))
    return Trends(session.snapshot.fingerprint,classification_fingerprint(session),session.snapshot.currency,session.scope,tuple(periods))

def compare_months(report,month_a,month_b):
    by_month={m.month:m for m in report.periods}
    if month_a==month_b:raise ValueError("Select two different observed months")
    if month_a not in by_month or month_b not in by_month:raise ValueError("Both months must contain observed source rows; missing months are not zero")
    a,b=by_month[month_a],by_month[month_b]
    ma={g.label:g for g in a.groups};mb={g.label:g for g in b.groups}
    changes=[Change(key,ma.get(key,Bucket(key,(),0,0,0)),mb.get(key,Bucket(key,(),0,0,0))) for key in ma.keys()|mb.keys()]
    changes.sort(key=lambda c:(c.label is None,-abs(c.debit_change),-abs(c.credit_change),(c.label or "").casefold(),c.label or ""))
    return Comparison(a,b,tuple(changes))

def verify_current(session,report):
    if session.snapshot.fingerprint!=report.snapshot_fingerprint or classification_fingerprint(session)!=report.classification_fingerprint or session.snapshot.currency!=report.currency or session.scope!=report.scope:
        raise ValueError("Category assignments or statement changed; refresh trends")

def export_trends(session,report,destination,comparison=None):
    verify_current(session,report)
    dest=Path(destination)
    if dest.suffix.lower()!=".csv" or dest.resolve()==session.snapshot.source:raise ValueError("Choose a new trend CSV")
    # Recalculate before export rather than trusting a stale/mutated comparison object.
    if comparison is not None:comparison=compare_months(report,comparison.a.month,comparison.b.month)
    money=lambda n:format_amount(n,report.currency)
    common=["report_type","snapshot_fingerprint","classification_fingerprint","currency","scope"]
    prefix=["observed_user_category_trends",report.snapshot_fingerprint,report.classification_fingerprint,report.currency,report.scope]
    with exclusive_csv(dest) as f:
        w=csv.writer(f)
        if comparison is None:
            w.writerow(common+["observed_month","month_first_observed_date","month_last_observed_date","category","row_count","money_in","money_out","net_movement","duplicate_hints","note"])
            for m in report.periods:
                for g in m.groups:w.writerow(prefix+[m.month,m.first_date,m.last_date,spreadsheet_safe(g.label or UNCATEGORIZED),g.count,money(g.credits),money(g.debits),money(g.net),g.duplicate_hints,NOTE])
        else:
            a,b=comparison.a,comparison.b
            w.writerow(common+["month_a","a_first_observed_date","a_last_observed_date","month_b","b_first_observed_date","b_last_observed_date","category","a_rows","b_rows","a_money_in","b_money_in","money_in_change_b_minus_a","a_money_out","b_money_out","money_out_change_b_minus_a","a_net","b_net","net_change_b_minus_a","a_duplicate_hints","b_duplicate_hints","note"])
            for c in comparison.changes:
                w.writerow(prefix+[a.month,a.first_date,a.last_date,b.month,b.first_date,b.last_date,spreadsheet_safe(c.label or UNCATEGORIZED),
                            c.a.count,c.b.count,money(c.a.credits),money(c.b.credits),money(c.credit_change),money(c.a.debits),money(c.b.debits),money(c.debit_change),
                            money(c.a.net),money(c.b.net),money(c.net_change),c.a.duplicate_hints,c.b.duplicate_hints,NOTE])
    return dest
