"""Explicit local user labels; no automatic accounting/tax classification."""
from dataclasses import dataclass
from pathlib import Path
from collections import defaultdict
import csv,json
from statement_insights import description_key
from statement_toolkit import (currency_precision,format_amount,exclusive_csv,spreadsheet_safe,source_row_kind)
VERSION=1
MAX_RULES=1000
MAX_OVERRIDES=10000
MAX_BYTES=2*1024*1024
UNCATEGORIZED="Uncategorized"

def clean_label(value):
    if value is None:return None
    if not isinstance(value,str) or any(ord(c)<32 or ord(c)==127 for c in value):raise ValueError("Use a plain-text category label")
    value=" ".join(value.split())
    if not 1<=len(value)<=48 or value.casefold()==UNCATEGORIZED.casefold():raise ValueError("Choose a category of 1–48 characters, or explicitly leave uncategorized")
    return value

def direction(row):
    return "both" if row.debit and row.credit else "out" if row.debit else "in"

def rule_key(row):
    return row.currency,direction(row),description_key(row.description)

@dataclass(frozen=True)
class Rule:
    currency:str
    direction:str
    description_key:str
    label:str
    @property
    def key(self):return self.currency,self.direction,self.description_key
    def document(self):return {"currency":self.currency,"direction":self.direction,"description_key":self.description_key,"label":self.label}

def checked_rule(value):
    if not isinstance(value,dict) or set(value)!={"currency","direction","description_key","label"}:raise ValueError("Invalid category rule")
    currency_precision(value["currency"])
    if value["direction"] not in ("in","out","both"):raise ValueError("Invalid rule movement direction")
    key=value["description_key"]
    if not isinstance(key,str) or not 1<=len(key)<=256 or any(ord(c)<32 or ord(c)==127 for c in key) or key!=description_key(key):
        raise ValueError("Rule description must be exact normalized text, 1–256 characters")
    label=clean_label(value["label"])
    if label is None:raise ValueError("Rules must assign an explicit category")
    return Rule(value["currency"],value["direction"],key,label)

def validate_rules(records):
    if not isinstance(records,list) or len(records)>MAX_RULES:raise ValueError("Invalid rule list or too many rules")
    rules={}
    for item in records:
        rule=checked_rule(item)
        if rule.key in rules:raise ValueError("Duplicate or conflicting category rule")
        rules[rule.key]=rule
    return rules

@dataclass(frozen=True)
class Assignment:
    label:str|None
    method:str

@dataclass(frozen=True)
class CategoryTotal:
    label:str|None
    rows:tuple
    credits:int
    debits:int
    duplicate_hints:int
    manual_rows:int
    rule_rows:int

def read_document(path):
    def unique(pairs):
        d={}
        for k,v in pairs:
            if k in d:raise ValueError("Duplicate category JSON key")
            d[k]=v
        return d
    def nonfinite(_):raise ValueError("Invalid numeric constant")
    with Path(path).open("rb") as f:raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError("Category document exceeds 2 MiB")
    try:return json.loads(raw.decode("utf-8"),object_pairs_hook=unique,parse_constant=nonfinite)
    except (ValueError,UnicodeError,RecursionError):raise ValueError("Invalid category JSON document") from None

def write_document(document,dest,source):
    dest=Path(dest)
    if dest.suffix.lower()!=".json" or dest.resolve()==source:raise ValueError("Choose a new JSON file, not the statement")
    payload=json.dumps(document,ensure_ascii=False,indent=2,allow_nan=False)+"\n"
    if len(payload.encode("utf-8"))>MAX_BYTES:raise ValueError("Category document exceeds 2 MiB")
    with exclusive_csv(dest) as f:f.write(payload)
    return dest

class CategorySession:
    def __init__(self,snapshot):
        self.snapshot=snapshot;self.rows={r.source_row:r for r in snapshot.rows}
        self.rules={};self.overrides={};self.dirty=False
    def row(self,line):
        if type(line) is not int or line not in self.rows:raise ValueError("Select an existing source row")
        return self.rows[line]
    def assignment(self,line):
        row=self.row(line)
        if line in self.overrides:
            label=self.overrides[line];return Assignment(label,"manual_override" if label is not None else "manual_uncategorized")
        rule=self.rules.get(rule_key(row))
        return Assignment(rule.label,"user_rule") if rule else Assignment(None,"unclassified")
    def set_override(self,line,label):
        self.row(line);label=clean_label(label)
        if line not in self.overrides and len(self.overrides)>=MAX_OVERRIDES:raise ValueError("Manual override limit reached")
        self.overrides[line]=label;self.dirty=True
    def clear_override(self,line):
        self.row(line)
        if line in self.overrides:del self.overrides[line];self.dirty=True
    def preview_rule(self,line,label):
        row=self.row(line);rule=checked_rule({"currency":row.currency,"direction":direction(row),"description_key":description_key(row.description),"label":label})
        matches=[r.source_row for r in self.rows.values() if rule_key(r)==rule.key]
        return rule,len(matches),sum(i in self.overrides for i in matches)
    def add_rule(self,line,label):
        rule,count,overrides=self.preview_rule(line,label)
        old=self.rules.get(rule.key)
        if old is not None and old!=rule:raise ValueError("A conflicting rule exists. Remove it explicitly before creating a replacement.")
        if old is None:
            if len(self.rules)>=MAX_RULES:raise ValueError("Rule limit reached")
            self.rules[rule.key]=rule;self.dirty=True
        return count,overrides
    def remove_rule(self,key):
        if key not in self.rules:raise ValueError("Select an existing rule")
        del self.rules[key];self.dirty=True
    def rule_counts(self):
        counts=defaultdict(int)
        for r in self.rows.values():counts[rule_key(r)]+=1
        return counts
    def totals(self):
        groups=defaultdict(list)
        for row in self.rows.values():groups[self.assignment(row.source_row).label].append(row)
        result=[]
        for label,rows in groups.items():
            methods=[self.assignment(r.source_row).method for r in rows]
            result.append(CategoryTotal(label,tuple(rows),sum(r.credit for r in rows),sum(r.debit for r in rows),
                                        sum(r.possible_duplicate for r in rows),sum(m.startswith("manual_") for m in methods),methods.count("user_rule")))
        return tuple(sorted(result,key=lambda g:(g.label is None,-g.debits,-g.credits,(g.label or "").casefold())))
    def rules_document(self):
        return {"version":VERSION,"kind":"naija_category_rules","rules":[self.rules[k].document() for k in sorted(self.rules)]}
    def save_rules(self,dest):
        return write_document(self.rules_document(),dest,self.snapshot.source)
    def read_rules(self,path):
        doc=read_document(path)
        if not isinstance(doc,dict) or set(doc)!={"version","kind","rules"} or type(doc["version"]) is not int or doc["version"]!=VERSION or doc["kind"]!="naija_category_rules":
            raise ValueError("Invalid category rule template")
        return validate_rules(doc["rules"])
    def apply_rules(self,rules):
        # Caller must explicitly approve template replacement. Validate again
        # before mutation; manual row overrides remain untouched.
        checked=validate_rules([r.document() for r in rules.values()])
        self.rules=checked;self.dirty=True
    def document(self):
        return {"version":VERSION,"kind":"naija_category_session","snapshot_fingerprint":self.snapshot.fingerprint,"currency":self.snapshot.currency,
                "rules":self.rules_document()["rules"],"overrides":[{"source_row":i,"label":self.overrides[i]} for i in sorted(self.overrides)]}
    def save(self,dest):
        out=write_document(self.document(),dest,self.snapshot.source);self.dirty=False;return out
    @classmethod
    def load(cls,snapshot,path):
        doc=read_document(path)
        keys={"version","kind","snapshot_fingerprint","currency","rules","overrides"}
        if not isinstance(doc,dict) or set(doc)!=keys or type(doc["version"]) is not int or doc["version"]!=VERSION or doc["kind"]!="naija_category_session":raise ValueError("Invalid category session")
        if doc["snapshot_fingerprint"]!=snapshot.fingerprint or doc["currency"]!=snapshot.currency:raise ValueError("Category session does not match the exact statement snapshot")
        obj=cls(snapshot);obj.rules=validate_rules(doc["rules"])
        entries=doc["overrides"]
        if not isinstance(entries,list) or len(entries)>MAX_OVERRIDES:raise ValueError("Invalid override list")
        for item in entries:
            if not isinstance(item,dict) or set(item)!={"source_row","label"}:raise ValueError("Invalid row override")
            line=item["source_row"];obj.row(line)
            if line in obj.overrides:raise ValueError("Duplicate row override")
            obj.overrides[line]=clean_label(item["label"])
        return obj
    @property
    def scope(self):return "selected_currency_group" if json.loads(self.snapshot.recipe_json).get("group_scope") else "selected_normalized_rows"
    def export(self,mode,dest):
        if mode not in {"summary","labels"}:raise ValueError("Choose category summary or row labels")
        dest=Path(dest)
        if dest.suffix.lower()!=".csv" or dest.resolve()==self.snapshot.source:raise ValueError("Choose a new category CSV")
        currency=self.snapshot.currency;money=lambda n:format_amount(n,currency)
        common=["report_type","snapshot_fingerprint","currency","scope"]
        prefix=["user_statement_labels_not_accounting_classification",self.snapshot.fingerprint,currency,self.scope]
        with exclusive_csv(dest) as f:
            w=csv.writer(f)
            if mode=="summary":
                w.writerow(common+["category","row_count","money_in","money_out","net_movement","duplicate_hints","manual_rows","rule_rows"])
                for g in self.totals():
                    w.writerow(prefix+[spreadsheet_safe(g.label or UNCATEGORIZED),len(g.rows),money(g.credits),money(g.debits),money(g.credits-g.debits),g.duplicate_hints,g.manual_rows,g.rule_rows])
            else:
                w.writerow(common+["source_row","source_row_kind","origin_page","origin_line_or_sheet_row","origin_method","date","money_in","money_out","category","assignment_method","duplicate_hint"])
                for row in self.rows.values():
                    a=self.assignment(row.source_row)
                    w.writerow(prefix+[row.source_row,source_row_kind(row),row.origin_page or "",row.origin_row or "",row.origin_method or "",row.date,money(row.credit),money(row.debit),spreadsheet_safe(a.label or UNCATEGORIZED),a.method,"yes" if row.possible_duplicate else "no"])
        return dest

def main(argv=None):
    """Explicit category template/session application against a local statement."""
    import argparse,sys
    from statement_toolkit import normalize,load_mapping,check_balances,PROFILES
    from review_journal import ReviewSnapshot
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("input",type=Path);p.add_argument("output",type=Path,nargs="?")
    p.add_argument("--profile",choices=[*PROFILES,"custom","ofx"],required=True)
    p.add_argument("--date-format",choices=["iso","dmy","mdy"],required=True)
    p.add_argument("--mapping",type=Path);p.add_argument("--balance-order",choices=["none","oldest-first","newest-first"],default="none")
    source=p.add_mutually_exclusive_group(required=True);source.add_argument("--rules",type=Path);source.add_argument("--session",type=Path)
    p.add_argument("--report",choices=["summary","labels","session","trends","compare"],default="summary")
    p.add_argument("--month-a");p.add_argument("--month-b")
    p.add_argument("--preview",action="store_true",help="Print assignment counts and gross totals locally")
    args=p.parse_intermixed_args(argv)
    if (args.profile=="custom")!=(args.mapping is not None):p.error("custom profile requires mapping; other profiles do not")
    if args.preview==(args.output is not None):p.error("choose output or preview")
    if args.report=="compare" and not (args.month_a and args.month_b):p.error("compare requires --month-a and --month-b")
    if args.report!="compare" and (args.month_a or args.month_b):p.error("month choices apply only to compare")
    try:
        mapping=load_mapping(args.mapping) if args.mapping else None
        if args.profile=="ofx":
            from ofx_import import read_ofx,metadata
            if args.date_format!="iso":raise ValueError("OFX requires ISO date")
            data=read_ofx(args.input);rows=data.rows;meta=metadata(data)
        else:rows=normalize(args.input,args.profile,args.date_format,mapping);meta=None
        if args.balance_order!="none" and mapping is not None and "balance" not in mapping:raise ValueError("Balance checks require mapped balance")
        checks=check_balances(rows,args.balance_order) if args.balance_order!="none" else None
        recipe={"profile":args.profile,"date_format":args.date_format,"balance_order":args.balance_order,"delimiter":(mapping or {}).get("delimiter","comma"),"mapping":mapping}
        if meta is not None:recipe["ofx_metadata"]=meta
        snap=ReviewSnapshot.capture(args.input,rows,checks,recipe)
        if args.session:s=CategorySession.load(snap,args.session)
        else:s=CategorySession(snap);s.apply_rules(s.read_rules(args.rules))
        if args.report in {"trends","compare"}:
            from category_trends import category_trends,compare_months,export_trends
            trend=category_trends(s)
            comp=compare_months(trend,args.month_a,args.month_b) if args.report=="compare" else None
            if args.preview:
                if comp:
                    result={"currency":snap.currency,"month_a":comp.a.month,"month_b":comp.b.month,"a_rows":comp.a.rows,"b_rows":comp.b.rows,
                            "money_in_change":format_amount(comp.b.credits-comp.a.credits,snap.currency),"money_out_change":format_amount(comp.b.debits-comp.a.debits,snap.currency),
                            "net_change":format_amount(comp.b.net-comp.a.net,snap.currency),"note":"Observed periods only; no completeness claim."}
                else:result={"currency":snap.currency,"observed_months":len(trend.periods),"month_category_groups":sum(len(m.groups) for m in trend.periods),"note":"Observed periods only; no completeness claim."}
                print(json.dumps(result,indent=2))
            else:export_trends(s,trend,args.output,comp);print("Saved user category trend report:",args.report)
        elif args.preview:
            groups=s.totals();classified=sum(len(g.rows) for g in groups if g.label is not None)
            print(json.dumps({"currency":snap.currency,"source_rows":len(s.rows),"labeled_rows":classified,"uncategorized_rows":len(s.rows)-classified,
                  "money_in":format_amount(sum(g.credits for g in groups),snap.currency),"money_out":format_amount(sum(g.debits for g in groups),snap.currency),
                  "note":"User labels only; no accounting classification."},indent=2))
        elif args.report=="session":s.save(args.output);print("Saved source-bound category session")
        else:s.export(args.report,args.output);print("Saved user category report:",args.report)
    except (OSError,ValueError,csv.Error,UnicodeError) as exc:print("Category operation refused:",exc,file=sys.stderr);return 2
    return 0
if __name__=="__main__":raise SystemExit(main())
