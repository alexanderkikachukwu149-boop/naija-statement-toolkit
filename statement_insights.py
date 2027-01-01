"""Read-only movement analysis: exact gross amounts and conservative recurring candidates."""
import argparse,csv,json,sys
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from statement_toolkit import (Transaction,single_currency,format_amount,spreadsheet_safe,
                               source_row_kind,exclusive_csv,MAX_TRANSACTIONS,PROFILES)

@dataclass(frozen=True)
class Month:
    key:str
    rows:tuple[Transaction,...]
    credits:int
    debits:int
    duplicate_hints:int
    @property
    def net(self):return self.credits-self.debits

@dataclass(frozen=True)
class Outflow:
    key:str
    description:str
    rows:tuple[Transaction,...]
    total:int
    duplicate_hints:int

@dataclass(frozen=True)
class Repeat:
    description:str
    amount:int
    rows:tuple[Transaction,...]
    @property
    def total(self):return self.amount*len(self.rows)

@dataclass(frozen=True)
class Insights:
    snapshot:object
    months:tuple[Month,...]
    outflows:tuple[Outflow,...]
    repeats:tuple[Repeat,...]
    @property
    def currency(self):return self.snapshot.currency
    @property
    def scope(self):return "selected_currency_group" if json.loads(self.snapshot.recipe_json).get("group_scope") else "selected_normalized_rows"
    @property
    def credits(self):return sum(m.credits for m in self.months)
    @property
    def debits(self):return sum(m.debits for m in self.months)

def description_key(text):
    return " ".join(text.casefold().split())

def month_index(value):
    d=date.fromisoformat(value)
    return d.year*12+d.month

def insights(snapshot):
    rows=snapshot.rows
    if not rows or len(rows)>MAX_TRANSACTIONS:raise ValueError("Invalid statement snapshot")
    if single_currency(rows)!=snapshot.currency:raise ValueError("Invalid currency scope")
    periods=defaultdict(list);descriptions=defaultdict(list);repeat_groups=defaultdict(list)
    for r in rows:
        periods[r.date[:7]].append(r)
        if r.debit>0:
            key=description_key(r.description)
            descriptions[key].append(r)
            # A dual-direction row is not a recurring debit candidate. No guessing
            # that an outflow is a subscription, purchase or expense.
            if key and r.credit==0:repeat_groups[(key,r.debit)].append(r)
    months=tuple(Month(key,tuple(sorted(group,key=lambda r:(r.date,r.source_row))),
                       sum(r.credit for r in group),sum(r.debit for r in group),sum(r.possible_duplicate for r in group))
                 for key,group in sorted(periods.items()))
    outflows=[]
    for key,group in descriptions.items():
        ordered=tuple(sorted(group,key=lambda r:(r.date,r.source_row)))
        outflows.append(Outflow(key,ordered[0].description,ordered,sum(r.debit for r in ordered),sum(r.possible_duplicate for r in ordered)))
    outflows.sort(key=lambda g:(-g.total,g.key))
    candidates=[]
    for (_key,amount),group in repeat_groups.items():
        if len(group)<3 or any(r.possible_duplicate for r in group):continue
        ordered=sorted(group,key=lambda r:(r.date,r.source_row))
        # More than one same-description/amount debit in a month is ambiguous;
        # withhold the entire group rather than select favorable occurrences.
        if len({r.date[:7] for r in ordered})!=len(ordered):continue
        run=[]
        def finish():
            if len(run)>=3:candidates.append(Repeat(run[0].description,amount,tuple(run)))
        for r in ordered:
            if run and (month_index(r.date)-month_index(run[-1].date)!=1 or not 25<=(date.fromisoformat(r.date)-date.fromisoformat(run[-1].date)).days<=35):
                finish();run=[]
            run.append(r)
        finish()
    candidates.sort(key=lambda c:(-len(c.rows),-c.amount,description_key(c.description),c.rows[0].date))
    return Insights(snapshot,months,tuple(outflows),tuple(candidates))

REPORTS={"months","outflows","repeats"}
def export_report(report,mode,destination):
    if mode not in REPORTS:raise ValueError("Choose months, outflows or repeats")
    dest=Path(destination)
    if dest.suffix.lower()!=".csv" or dest.resolve()==report.snapshot.source:raise ValueError("Choose a new insights CSV")
    currency=report.currency
    money=lambda value:format_amount(value,currency)
    common=["report_type","currency","scope","snapshot_fingerprint"]
    prefix=["statement_movement_insights_not_profit",currency,report.scope,report.snapshot.fingerprint]
    with exclusive_csv(dest) as f:
        writer=csv.writer(f)
        if mode=="months":
            writer.writerow(common+["month","first_observed_date","last_observed_date","row_count","money_in","money_out","net_movement","duplicate_hints","note"])
            for m in report.months:
                writer.writerow(prefix+[m.key,m.rows[0].date,m.rows[-1].date,len(m.rows),money(m.credits),money(m.debits),money(m.net),m.duplicate_hints,
                    "Observed rows only; not month completeness, income, expense or profit. Duplicate hints retained."])
        elif mode=="outflows":
            writer.writerow(common+["description_group","row_count","gross_money_out","duplicate_hints","note"])
            for g in report.outflows:
                writer.writerow(prefix+[spreadsheet_safe(g.description),len(g.rows),money(g.total),g.duplicate_hints,
                    "Case/whitespace-normalized description, not merchant or spending category; dual-sided rows retained."])
        else:
            writer.writerow(common+["candidate_number","description","exact_amount","occurrences","first_date","last_date","source_row","source_row_kind","origin_page","origin_line_or_sheet_row","origin_method","date","reference","note"])
            for i,g in enumerate(report.repeats,1):
                for r in g.rows:
                    writer.writerow(prefix+[i,spreadsheet_safe(g.description),money(g.amount),len(g.rows),g.rows[0].date,g.rows[-1].date,r.source_row,source_row_kind(r),r.origin_page or "",r.origin_row or "",r.origin_method or "",r.date,spreadsheet_safe(r.reference),
                        "Candidate only: exact description and debit-only amount, at least three consecutive months with 25–35 day gaps; not confirmed subscription."])
    return dest

def main(argv=None):
    from statement_toolkit import normalize,load_mapping,check_balances
    from review_journal import ReviewSnapshot
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("input",type=Path);p.add_argument("output",type=Path,nargs="?")
    p.add_argument("--profile",choices=[*PROFILES,"custom","ofx"],required=True)
    p.add_argument("--date-format",choices=["iso","dmy","mdy"],required=True)
    p.add_argument("--mapping",type=Path);p.add_argument("--balance-order",choices=["none","oldest-first","newest-first"],default="none")
    p.add_argument("--report",choices=sorted(REPORTS),default="months")
    p.add_argument("--preview",action="store_true",help="Print counts and financial totals locally, without writing a file")
    a=p.parse_intermixed_args(argv)
    if (a.profile=="custom")!=(a.mapping is not None):p.error("custom profile requires mapping")
    if a.preview==(a.output is not None):p.error("choose output or preview")
    try:
        mapping=load_mapping(a.mapping) if a.mapping else None
        if a.profile=="ofx":
            from ofx_import import read_ofx,metadata
            if a.date_format!="iso":raise ValueError("OFX requires ISO date")
            data=read_ofx(a.input);rows=data.rows;meta=metadata(data)
        else:rows=normalize(a.input,a.profile,a.date_format,mapping);meta=None
        if a.balance_order!="none" and mapping is not None and "balance" not in mapping:raise ValueError("Balance checks require mapped balance")
        checks=check_balances(rows,a.balance_order) if a.balance_order!="none" else None
        recipe={"profile":a.profile,"date_format":a.date_format,"balance_order":a.balance_order,"delimiter":(mapping or {}).get("delimiter","comma"),"mapping":mapping}
        if meta is not None:recipe["ofx_metadata"]=meta
        report=insights(ReviewSnapshot.capture(a.input,rows,checks,recipe))
        if a.preview:
            print(json.dumps({"currency":report.currency,"months_observed":len(report.months),"outflow_description_groups":len(report.outflows),
                  "recurring_candidates":len(report.repeats),"money_in":format_amount(report.credits,report.currency),"money_out":format_amount(report.debits,report.currency),
                  "net_movement":format_amount(report.credits-report.debits,report.currency),"note":"Observed source rows only, not income/expenses or confirmed subscriptions."},indent=2))
        else:export_report(report,a.report,a.output);print("Saved separate insights report:",a.report)
    except (OSError,ValueError,csv.Error,UnicodeError) as exc:print("Insights refused:",exc,file=sys.stderr);return 2
    return 0
if __name__=="__main__":raise SystemExit(main())
