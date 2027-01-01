"""Review explicit CSV currency groups without mixing totals or converting money."""
import argparse,csv,json,sys
from pathlib import Path
from statement_toolkit import normalize_custom,load_mapping,summary_report,export,export_summary,CURRENCY_DECIMALS
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("input",type=Path);p.add_argument("output",type=Path,nargs="?")
    p.add_argument("--mapping",type=Path,required=True);p.add_argument("--date-format",choices=["iso","dmy","mdy"],required=True)
    p.add_argument("--preview",action="store_true");p.add_argument("--currency",choices=list(CURRENCY_DECIMALS));p.add_argument("--summary",action="store_true")
    a=p.parse_intermixed_args(argv)
    if a.preview==(a.output is not None):p.error("choose --preview OR a new output path")
    if a.preview and (a.currency or a.summary):p.error("preview lists all separate groups")
    if a.output and not a.currency:p.error("export requires a selected --currency; no combined total")
    try:
        groups=normalize_custom(a.input,a.date_format,load_mapping(a.mapping),group_currencies=True)
        if a.preview:
            print(json.dumps({"scope":"currency_groups_no_conversion","groups":[summary_report(rows) for rows in groups.values()]},ensure_ascii=False,indent=2))
        else:
            if a.currency not in groups:raise ValueError("selected currency group not found")
            rows=groups[a.currency]
            if a.summary:export_summary(rows,a.output,source_metadata={"review_scope":"selected_currency_group","group_currency":a.currency,"source_currency_group_count":len(groups),"source_total_rows":sum(len(g) for g in groups.values())})
            else:export(rows,a.output)
            print(f"{a.currency}: exported {len(rows)} rows from selected group only")
    except (OSError,ValueError,csv.Error,UnicodeError) as exc:
        print("Cannot group currencies: "+str(exc),file=sys.stderr);return 1
    return 0
if __name__=="__main__":raise SystemExit(main())
