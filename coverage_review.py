"""Independent statement control comparisons; never a completeness certificate."""
import csv,json,re
from pathlib import Path
from statement_toolkit import parse_currency_amount,format_amount,exclusive_csv,MAX_TRANSACTIONS
from review_journal import canonical

VERSION=1
MAX_BYTES=65536
FIELDS=("row_count","gross_credits","gross_debits","opening_balance","closing_balance","pdf_pages")
NOTES="User-supplied source controls are compared against all rows in the selected normalized snapshot. Agreement does not prove completeness, accuracy, bank authenticity, or absence of omitted offsetting movements. Source inputs are not independently authenticated."

def pages_from_text(value):
    if not isinstance(value,str) or len(value)>2048:raise ValueError("PDF page list is too long")
    pages=set()
    for item in value.split(","):
        match=re.fullmatch(r"\s*([1-9][0-9]{0,2})(?:\s*-\s*([1-9][0-9]{0,2}))?\s*",item)
        if not match:raise ValueError("Use PDF page numbers/ranges, e.g. 1,3-5")
        first=int(match.group(1));last=int(match.group(2) or match.group(1))
        if not 1<=first<=last<=500:raise ValueError("PDF pages must be 1–500 in increasing ranges")
        values=set(range(first,last+1))
        if pages&values:raise ValueError("PDF page ranges overlap or repeat")
        pages|=values
    return sorted(pages)

def parse_controls(raw,currency,decimal_style="period"):
    if not isinstance(raw,dict) or set(raw)-set(FIELDS):raise ValueError("Unexpected coverage control field")
    if decimal_style not in {"period","comma"}:raise ValueError("Choose the original source number convention")
    cleaned={}
    for key,value in raw.items():
        if not isinstance(value,str) or len(value)>2048:raise ValueError("Enter source controls as text")
        value=value.strip()
        if not value:continue
        if key=="row_count":
            if not re.fullmatch(r"[0-9]{1,6}",value) or int(value)>MAX_TRANSACTIONS:raise ValueError("Source row count must be 0–100,000")
            cleaned[key]=int(value)
        elif key=="pdf_pages":cleaned[key]=pages_from_text(value)
        else:
            n=parse_currency_amount(value,currency,decimal_style=decimal_style)
            if key.startswith("gross_") and n<0:raise ValueError("Gross money in/out totals must be nonnegative")
            cleaned[key]=n
    if ("opening_balance" in cleaned)!=("closing_balance" in cleaned):raise ValueError("Supply both opening and closing balances or leave both blank")
    if not cleaned:raise ValueError("Enter at least one independently observed source control")
    return cleaned

def validate_controls(controls,currency):
    if not isinstance(controls,dict) or not controls or set(controls)-set(FIELDS):raise ValueError("Invalid source controls")
    for k,v in controls.items():
        if k=="pdf_pages":
            if not isinstance(v,list) or not v or len(v)>500 or any(type(n) is not int or not 1<=n<=500 for n in v) or v!=sorted(set(v)):raise ValueError("Invalid PDF page controls")
        else:
            if type(v) is not int:raise ValueError("Control values must use exact integer units")
            if k=="row_count":
                if not 0<=v<=MAX_TRANSACTIONS:raise ValueError("Invalid row count")
            elif (k.startswith("gross_") and v<0) or abs(v)>10**38:raise ValueError("Invalid monetary control")
    if ("opening_balance" in controls)!=("closing_balance" in controls):raise ValueError("Opening and closing must be supplied together")
    return controls.copy()

def evaluate(snapshot,controls):
    controls=validate_controls(controls,snapshot.currency)
    rows=snapshot.rows
    credits=sum(r.credit for r in rows);debits=sum(r.debit for r in rows)
    actual={"row_count":len(rows),"gross_credits":credits,"gross_debits":debits}
    seen=sorted({r.origin_page for r in rows if r.origin_page is not None})
    if "pdf_pages" in controls:
        if not seen or any(r.origin_page is None for r in rows):raise ValueError("PDF page comparison requires page provenance on every selected row")
        actual["pdf_pages"]=seen
    checks=[]
    for k in ("row_count","gross_credits","gross_debits","pdf_pages"):
        if k not in controls:continue
        expected=controls[k];observed=actual[k]
        difference=({"missing":sorted(set(expected)-set(observed)),"unexpected":sorted(set(observed)-set(expected))} if k=="pdf_pages" else observed-expected)
        checks.append({"control":k,"expected":expected,"observed":observed,"difference":difference,"result":"agrees" if expected==observed else "differs"})
    if "opening_balance" in controls:
        expected=controls["closing_balance"]-controls["opening_balance"];observed=credits-debits
        checks.append({"control":"net_from_balances","expected":expected,"observed":observed,"difference":observed-expected,"result":"agrees" if expected==observed else "differs"})
    missing=[k for k in ("row_count","gross_credits","gross_debits") if k not in controls]
    if seen and "pdf_pages" not in controls:missing.append("pdf_pages")
    missing_optional=[] if "opening_balance" in controls else ["opening_and_closing_balance"]
    status="differences_found" if any(c["result"]=="differs" for c in checks) else "limited_checks_agree" if missing else "supplied_coverage_controls_agree"
    recipe=json.loads(snapshot.recipe_json)
    scope="selected_currency_group" if recipe.get("group_scope") else "selected_normalized_rows"
    return {"version":VERSION,"report_type":"statement_coverage_control_review","snapshot_fingerprint":snapshot.fingerprint,
            "currency":snapshot.currency,"scope":scope,"source_basis":"user_entered_independent_source_controls",
            "observed":{"row_count":len(rows),"gross_credits":credits,"gross_debits":debits,"net_movement":credits-debits,
                        "pdf_pages":seen,"ocr_reviewed_rows":sum(r.origin_method=="ocr_reviewed" for r in rows)},
            "controls":controls,"checks":checks,"status":status,"missing_recommended_controls":missing,
            "missing_optional_controls":missing_optional,"money_unit":"integer_minor_units","note":NOTES}

def display_value(key,value,currency):
    if key=="pdf_pages":return ", ".join(map(str,value)) or "None"
    if key=="row_count":return str(value)
    return format_amount(value,currency)

def display_difference(key,value,currency):
    if key=="pdf_pages":
        return "; ".join(label+": "+", ".join(map(str,value[key])) for key,label in (("missing","Missing"),("unexpected","Unexpected")) if value[key]) or "None"
    v=display_value(key,value,currency)
    return "+"+v if value>0 else v

def verify_report(snapshot,report):
    if not isinstance(report,dict) or report.get("snapshot_fingerprint")!=snapshot.fingerprint:raise ValueError("Coverage report does not match the current exact snapshot")
    calculated=evaluate(snapshot,report.get("controls"))
    try:matches=canonical(report)==canonical(calculated)
    except (TypeError,ValueError,RecursionError):matches=False
    if not matches:raise ValueError("Coverage report fields do not match recalculated controls")
    return calculated

def save_report(snapshot,report,dest):
    report=verify_report(snapshot,report);dest=Path(dest)
    if dest.suffix.lower()!=".json" or dest.resolve()==snapshot.source:raise ValueError("Choose a new coverage JSON file")
    content=json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+"\n"
    if len(content.encode("utf-8"))>MAX_BYTES:raise ValueError("Coverage report exceeds size limit")
    with exclusive_csv(dest) as f:f.write(content)
    return dest

def save_table(snapshot,report,dest):
    """Readable CSV for spreadsheet review; JSON remains the restore format."""
    report=verify_report(snapshot,report);dest=Path(dest)
    if dest.suffix.lower()!=".csv" or dest.resolve()==snapshot.source:raise ValueError("Choose a new coverage CSV file")
    with exclusive_csv(dest) as f:
        writer=csv.writer(f)
        writer.writerow(["report_type","snapshot_fingerprint","currency","scope","coverage_status","control","source_value","imported_value","difference","result","missing_recommended_controls","note"])
        for c in report["checks"]:
            key=c["control"]
            writer.writerow([report["report_type"],report["snapshot_fingerprint"],report["currency"],report["scope"],report["status"],key,
                             display_value(key,c["expected"],snapshot.currency),display_value(key,c["observed"],snapshot.currency),
                             display_difference(key,c["difference"],snapshot.currency),c["result"],"; ".join(report["missing_recommended_controls"]),NOTES])
    return dest

def load_report(snapshot,path):
    def unique(pairs):
        result={}
        for key,value in pairs:
            if key in result:raise ValueError("Duplicate report key")
            result[key]=value
        return result
    def bad_constant(value):raise ValueError("Nonfinite report value")
    with Path(path).open("rb") as f:raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError("Coverage report exceeds size limit")
    try:report=json.loads(raw.decode("utf-8"),object_pairs_hook=unique,parse_constant=bad_constant)
    except (ValueError,UnicodeError,RecursionError) as exc:raise ValueError("Invalid coverage report JSON") from exc
    return verify_report(snapshot,report)

def main(argv=None):
    """Compare a local normalized statement to independently entered source controls."""
    import argparse,sys,csv
    from statement_toolkit import normalize,load_mapping,check_balances,PROFILES
    from review_journal import ReviewSnapshot
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input",type=Path);parser.add_argument("output",type=Path,nargs="?")
    parser.add_argument("--profile",choices=[*PROFILES,"custom","ofx"],required=True)
    parser.add_argument("--date-format",choices=["iso","dmy","mdy"],required=True)
    parser.add_argument("--mapping",type=Path);parser.add_argument("--balance-order",choices=["none","oldest-first","newest-first"],default="none")
    parser.add_argument("--controls",type=Path,help="JSON object containing independent source controls as text")
    parser.add_argument("--decimal-style",choices=["period","comma"],default="period")
    parser.add_argument("--preview",action="store_true",help="Print aggregate financial controls locally, without creating a file")
    parser.add_argument("--verify-report",type=Path,help="Recalculate an existing coverage JSON against this exact snapshot")
    args=parser.parse_intermixed_args(argv)
    if (args.profile=="custom")!=(args.mapping is not None):parser.error("custom profile requires mapping; other profiles do not use one")
    if args.verify_report:
        if args.controls or args.output or args.preview:parser.error("verify-report is a separate read-only operation")
    elif args.controls is None or ((args.output is None)==(not args.preview)):
        parser.error("provide source controls and exactly one of output or --preview")
    try:
        mapping=load_mapping(args.mapping) if args.mapping else None
        if args.profile=="ofx":
            from ofx_import import read_ofx,metadata
            if args.date_format!="iso":raise ValueError("OFX requires ISO date format")
            data=read_ofx(args.input);rows=data.rows;meta=metadata(data)
        else:rows=normalize(args.input,args.profile,args.date_format,mapping);meta=None
        if args.balance_order!="none" and mapping is not None and "balance" not in mapping:raise ValueError("Balance checks require mapped balance")
        checks=check_balances(rows,args.balance_order) if args.balance_order!="none" else None
        recipe={"profile":args.profile,"date_format":args.date_format,"balance_order":args.balance_order,"delimiter":(mapping or {}).get("delimiter","comma"),"mapping":mapping}
        if meta is not None:recipe["ofx_metadata"]=meta
        snapshot=ReviewSnapshot.capture(args.input,rows,checks,recipe)
        if args.verify_report:
            report=load_report(snapshot,args.verify_report);print("Verified coverage report against exact snapshot:",report["status"])
        else:
            with args.controls.open("rb") as f:raw=f.read(MAX_BYTES+1)
            if len(raw)>MAX_BYTES:raise ValueError("Controls file too large")
            def unique(pairs):
                out={}
                for key,value in pairs:
                    if key in out:raise ValueError("Duplicate source control")
                    out[key]=value
                return out
            controls=parse_controls(json.loads(raw.decode("utf-8"),object_pairs_hook=unique),snapshot.currency,args.decimal_style)
            report=evaluate(snapshot,controls)
            if args.preview:print(json.dumps(report,ensure_ascii=False,indent=2))
            else:
                (save_table if args.output.suffix.lower()==".csv" else save_report)(snapshot,report,args.output);print("Saved coverage report:",report["status"])
    except (OSError,ValueError,UnicodeError,csv.Error,RecursionError) as exc:
        print("Coverage check refused:",exc,file=sys.stderr);return 2
    return 3 if report["status"]=="differences_found" else 0

if __name__=="__main__":raise SystemExit(main())
