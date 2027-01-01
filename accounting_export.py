"""Local signed-amount CSV preparation and auditable export bundle.

Target columns follow the documented QuickBooks Online three-column layout.
No connection, posting, conversion, or independent QuickBooks acceptance claim.
"""
import argparse
import csv
import hashlib
import io
import json
import os
import re
import stat
import sys
import tempfile
import zipfile
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from review_journal import ReviewSnapshot, _strict_object, _bad_constant
from statement_toolkit import (
    PROFILES, MAX_TRANSACTIONS, normalize, load_mapping, check_balances,
    currency_precision, single_currency, format_amount, parse_currency_amount,
    parse_date, source_row_kind, spreadsheet_safe,
)

VERSION = 1
MAX_PACKAGE = 64 * 1024 * 1024
HEADERS = ["Date", "Description", "Amount"]
FILES = {"transactions.csv", "reconciliation.json", "README.txt"}
README = """Naija accounting import preparation, v1 (signed three-column layout)
Extract transactions.csv and import only that CSV after verifying the selected
bank account, currency and date order in your accounting application.
Positive amounts are money in; negative amounts are money out. This is not a
credit-card export, an automatic ledger posting, or a verified bank statement.
All selected source rows are retained; possible duplicates are NOT removed.
The separate reconciliation.json identifies source-row pointers and exact totals.
It may contain sensitive financial amounts. Keep the bundle private; it is not
encrypted. Its checksum is not a signature or proof of statement completeness.
The layout follows publicly documented QuickBooks Online columns. Actual import
into QuickBooks has not been independently verified.
"""

@dataclass(frozen=True)
class ExportPlan:
    snapshot: ReviewSnapshot
    date_style: str
    rows: tuple
    report: dict

def _money(value, currency):
    return format_amount(value, currency)

def _sha(raw):
    return hashlib.sha256(raw).hexdigest()

def prepare(snapshot, date_style, confirmed_currency):
    """Validate every selected row, without writing anything or netting dual-sided rows."""
    rows=snapshot.rows
    currency=single_currency(rows)
    if currency!=snapshot.currency or confirmed_currency!=currency:
        raise ValueError("confirm the same destination bank-account currency as the selected statement")
    if currency_precision(currency)>2:
        raise ValueError("this draft target supports at most two decimal places; no rounding or conversion")
    if date_style not in {"dmy","mdy"}:
        raise ValueError("choose target date order DMY or MDY explicitly")
    if len(rows)>MAX_TRANSACTIONS or not rows:
        raise ValueError("invalid selected row count")
    if any(check.status=="mismatch" for _,check in (snapshot.checks or ())):
        raise ValueError("reported balance mismatches need review before target export")
    seen=set();output=[];trace=[];debits=credits=0;escaped=0
    for ordinal,r in enumerate(rows,1):
        if type(r.source_row) is not int or r.source_row<1 or r.source_row in seen:
            raise ValueError("invalid or repeated source row identity")
        seen.add(r.source_row)
        if type(r.debit) is not int or type(r.credit) is not int or r.debit<0 or r.credit<0 or bool(r.debit)==bool(r.credit):
            raise ValueError(f"source row {r.source_row} is dual-sided or zero; target export refused rather than netting or dropping it")
        if not isinstance(r.description,str) or not r.description.strip() or "\x00" in r.description:
            raise ValueError("invalid source description")
        iso=parse_date(r.date,"iso")
        outgoing=r.credit-r.debit
        out_date=date.fromisoformat(iso).strftime("%d/%m/%Y" if date_style=="dmy" else "%m/%d/%Y")
        desc=spreadsheet_safe(r.description)
        escaped+=desc!=r.description
        output.append((out_date,desc,_money(outgoing,currency)))
        trace.append({"output_record":ordinal,"source_row":r.source_row,"source_row_kind":source_row_kind(r),
                      "origin_page":r.origin_page,"origin_row":r.origin_row,"origin_method":r.origin_method,
                      "signed_minor":outgoing,"possible_duplicate":bool(r.possible_duplicate),
                      "description_escaped":desc!=r.description})
        debits+=r.debit;credits+=r.credit
    recipe=json.loads(snapshot.recipe_json)
    report={"schema_version":VERSION,"target":"quickbooks_documented_signed_csv",
            "currency":currency,"target_date_order":date_style,
            "scope":"selected_currency_group" if recipe.get("group_scope") else "selected_normalized_rows",
            "snapshot_fingerprint":snapshot.fingerprint,
            "source_row_count":len(rows),"export_row_count":len(output),
            "gross_in_minor":credits,"gross_out_minor":debits,"net_minor":credits-debits,
            "gross_in":_money(credits,currency),"gross_out":_money(debits,currency),"net":_money(credits-debits,currency),
            "duplicate_hints_retained":sum(r.possible_duplicate for r in rows),
            "escaped_descriptions":escaped,"balance_checks_requested":snapshot.checks is not None,
            "coverage_status":"not_verified_by_this_export","actual_target_import_verified":False,
            "note":"All selected rows exported once; no ledger posting, currency conversion, duplicate deletion or completeness certification.",
            "trace":trace}
    return ExportPlan(snapshot,date_style,tuple(output),report)

def _csv_bytes(plan):
    stream=io.StringIO(newline="")
    w=csv.writer(stream,lineterminator="\r\n");w.writerow(HEADERS);w.writerows(plan.rows)
    return stream.getvalue().encode("utf-8")

def _json_bytes(value):
    return (json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n").encode("utf-8")

def preview(plan):
    return {k:v for k,v in plan.report.items() if k!="trace"}

def export_bundle(plan,destination,*,confirm_bank_account=False,ack_duplicate_hints=False):
    plan=prepare(plan.snapshot,plan.date_style,plan.snapshot.currency)
    dest=Path(destination)
    if confirm_bank_account is not True:
        raise ValueError("explicitly confirm destination is a bank account, not a credit card")
    if plan.report["duplicate_hints_retained"] and ack_duplicate_hints is not True:
        raise ValueError("possible duplicates are retained; inspect them and explicitly acknowledge before exporting")
    if dest.suffix.lower()!=".zip" or dest.resolve()==plan.snapshot.source:
        raise ValueError("choose a new ZIP destination different from the original source")
    if dest.exists() or dest.is_symlink():
        raise FileExistsError("destination already exists")
    csv_data=_csv_bytes(plan)
    report={**plan.report,"csv_sha256":_sha(csv_data),"csv_bytes":len(csv_data)}
    payload={"transactions.csv":csv_data,"reconciliation.json":_json_bytes(report),"README.txt":README.encode("utf-8")}
    if sum(map(len,payload.values()))>MAX_PACKAGE:
        raise ValueError("target bundle exceeds 64 MiB")
    fd,tempname=tempfile.mkstemp(prefix=".naija-accounting-",suffix=".tmp",dir=dest.parent)
    temp=Path(tempname)
    try:
        with os.fdopen(fd,"wb") as f:
            with zipfile.ZipFile(f,"w",zipfile.ZIP_DEFLATED,compresslevel=5) as z:
                for name,raw in payload.items():
                    info=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0))
                    info.create_system=3;info.external_attr=(stat.S_IFREG|0o600)<<16
                    info.compress_type=zipfile.ZIP_DEFLATED
                    z.writestr(info,raw)
            f.flush();os.fsync(f.fileno())
        verify_bundle(temp)
        os.link(temp,dest)
    finally:
        temp.unlink(missing_ok=True)
    return preview(plan)

def verify_bundle(path):
    """Validate bounded archive structure, CSV checksum, trace and arithmetic without extraction."""
    p=Path(path)
    if p.stat().st_size>MAX_PACKAGE+1024*1024:raise ValueError("target bundle exceeds size limit")
    try:
        with zipfile.ZipFile(p) as z:
            infos=z.infolist()
            if len(infos)!=len(FILES) or {i.filename for i in infos}!=FILES:
                raise ValueError("unexpected or duplicate target bundle entries")
            if any(i.is_dir() or i.flag_bits&1 or ((i.external_attr>>16)&0o170000)!=stat.S_IFREG for i in infos):
                raise ValueError("unsupported target bundle entry")
            if sum(i.file_size for i in infos)>MAX_PACKAGE:raise ValueError("target bundle exceeds uncompressed limit")
            data=z.read("transactions.csv");raw=z.read("reconciliation.json")
            report=json.loads(raw.decode("utf-8"),object_pairs_hook=_strict_object,parse_constant=_bad_constant)
    except (zipfile.BadZipFile,UnicodeError,RuntimeError,NotImplementedError,RecursionError) as e:
        raise ValueError("invalid target bundle") from None
    if not isinstance(report,dict) or type(report.get("schema_version")) is not int or report.get("schema_version")!=VERSION or report.get("target")!="quickbooks_documented_signed_csv":
        raise ValueError("unsupported target report")
    if report.get("csv_sha256")!=_sha(data) or type(report.get("csv_bytes")) is not int or report["csv_bytes"]!=len(data):
        raise ValueError("CSV checksum or size mismatch")
    if not isinstance(report.get("snapshot_fingerprint"),str) or not re.fullmatch("[a-f0-9]{64}",report["snapshot_fingerprint"]):
        raise ValueError("invalid source snapshot fingerprint")
    currency=report.get("currency")
    if currency_precision(currency)>2:raise ValueError("unsupported target currency precision")
    style=report.get("target_date_order")
    if style not in {"dmy","mdy"}:raise ValueError("unknown target date order")
    trace=report.get("trace"); count=report.get("source_row_count")
    if type(count) is not int or not 1<=count<=MAX_TRANSACTIONS or type(report.get("export_row_count")) is not int or report["export_row_count"]!=count or not isinstance(trace,list) or len(trace)!=count:
        raise ValueError("target row counts disagree")
    reader=csv.reader(io.StringIO(data.decode("utf-8"),newline=""),strict=True)
    if next(reader,None)!=HEADERS:raise ValueError("target CSV columns disagree")
    credits=debits=dupes=escaped=0;seen=set();observed=0
    for ordinal,record in enumerate(reader,1):
        if ordinal>count or len(record)!=3:raise ValueError("unexpected target CSV row count or shape")
        t=trace[ordinal-1]
        if not isinstance(t,dict) or type(t.get("output_record")) is not int or t["output_record"]!=ordinal or type(t.get("source_row")) is not int or t["source_row"]<1 or t["source_row"] in seen:raise ValueError("invalid source-row trace")
        seen.add(t["source_row"])
        parse_date(record[0],style)
        if not record[1].strip() or "\x00" in record[1] or spreadsheet_safe(record[1])!=record[1]:raise ValueError("unsafe target description")
        amount=parse_currency_amount(record[2],currency)
        if not amount or type(t.get("signed_minor")) is not int or t["signed_minor"]!=amount:raise ValueError("source trace amount mismatch")
        if type(t.get("possible_duplicate")) is not bool or type(t.get("description_escaped")) is not bool:raise ValueError("invalid source flags")
        credits+=max(amount,0);debits+=max(-amount,0);dupes+=t["possible_duplicate"];escaped+=t["description_escaped"];observed+=1
    expected={"gross_in_minor":credits,"gross_out_minor":debits,"net_minor":credits-debits,"duplicate_hints_retained":dupes,"escaped_descriptions":escaped}
    if observed!=count or any(type(report.get(k)) is not int or report[k]!=v for k,v in expected.items()):
        raise ValueError("target gross totals or row counts disagree")
    if any(report.get(k)!=v for k,v in {"gross_in":_money(credits,currency),"gross_out":_money(debits,currency),"net":_money(credits-debits,currency)}.items()):
        raise ValueError("target displayed totals disagree")
    return {k:v for k,v in report.items() if k!="trace"}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("input",type=Path);p.add_argument("output",type=Path,nargs="?")
    p.add_argument("--profile",choices=[*PROFILES,"custom","ofx"])
    p.add_argument("--date-format",choices=["iso","dmy","mdy"])
    p.add_argument("--mapping",type=Path);p.add_argument("--balance-order",choices=["oldest-first","newest-first"])
    p.add_argument("--target-date",choices=["dmy","mdy"]);p.add_argument("--confirm-currency")
    p.add_argument("--preview",action="store_true");p.add_argument("--verify",action="store_true")
    p.add_argument("--confirm-bank-account",action="store_true")
    p.add_argument("--ack-duplicates",action="store_true")
    a=p.parse_intermixed_args(argv)
    try:
        if a.verify:
            if any((a.output,a.profile,a.date_format,a.mapping,a.balance_order,a.target_date,a.confirm_currency,a.preview,a.confirm_bank_account,a.ack_duplicates)):p.error("--verify is standalone")
            report=verify_bundle(a.input)
        else:
            if not all((a.profile,a.date_format,a.target_date,a.confirm_currency)) or (a.profile=="custom")!=(a.mapping is not None) or a.preview==(a.output is not None):
                p.error("choose profile, source date format, target date order, confirmed currency and preview OR destination; custom requires mapping")
            mapping=load_mapping(a.mapping) if a.mapping else None
            rows=normalize(a.input,a.profile,a.date_format,mapping)
            checks=check_balances(rows,a.balance_order) if a.balance_order else None
            recipe={"profile":a.profile,"date_format":a.date_format,"mapping":mapping,"balance_order":a.balance_order}
            plan=prepare(ReviewSnapshot.capture(a.input,rows,checks,recipe),a.target_date,a.confirm_currency)
            report=preview(plan) if a.preview else export_bundle(plan,a.output,confirm_bank_account=a.confirm_bank_account,ack_duplicate_hints=a.ack_duplicates)
        print(json.dumps(report,sort_keys=True,indent=2));return 0
    except (OSError,ValueError,csv.Error,UnicodeError) as exc:
        print("Accounting export refused:",exc,file=sys.stderr);return 2

if __name__=="__main__":raise SystemExit(main())
