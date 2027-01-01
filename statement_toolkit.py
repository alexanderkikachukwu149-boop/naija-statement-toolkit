#!/usr/bin/env python3
"""Normalize explicitly supported CSV schemas with exact currency-specific minor units."""
import argparse
import codecs
import io
import csv
import datetime as dt
import json
import os
import tempfile
from contextlib import contextmanager
import re
import sys
from dataclasses import dataclass
from pathlib import Path

PROFILES = {
    "split": ("Date", "Description", "Debit", "Credit", "Reference"),
    "signed": ("transaction_date", "narration", "amount", "reference"),
    "bankstract": ("date", "narration", "debit", "credit", "balance", "reference", "currency", "has_time"),
}
MAX_TRANSACTIONS = 100000
MONEY = re.compile(r"^[+-]?(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]{1,2})?$")
FIELDS = ["source_row", "date", "description", "reference", "currency",
          "debit_ngn", "credit_ngn", "net_ngn", "possible_duplicate"]
EXTENDED_FIELDS = ["time", "has_time", "reported_balance_ngn", "balance_status", "balance_difference_ngn"]

@dataclass(frozen=True)
class Transaction:
    source_row: int
    date: str
    description: str
    reference: str
    debit: int
    credit: int
    possible_duplicate: bool = False
    time: str | None = None
    has_time: bool | None = None
    reported_balance: int | None = None
    currency_basis: str | None = None
    origin_row: int | None = None
    currency: str = "NGN"
    origin_page: int|None = None
    origin_method: str|None = None

@dataclass(frozen=True)
class BalanceCheck:
    status: str
    difference: int | None = None

# Selected standard currency precisions (not a complete ISO 4217 registry).
CURRENCY_DECIMALS = {"NGN":2,"USD":2,"EUR":2,"GBP":2,"GHS":2,"KES":2,"ZAR":2,
                     "CAD":2,"AUD":2,"INR":2,"JPY":0,"KWD":3,"XOF":0,"XAF":0}

def currency_precision(currency):
    if not isinstance(currency,str) or currency not in CURRENCY_DECIMALS:
        raise ValueError("unsupported statement currency; select a supported explicit currency code")
    return CURRENCY_DECIMALS[currency]

def parse_currency_amount(value,currency,allow_blank=False,decimal_style="period"):
    precision=currency_precision(currency)
    if not isinstance(decimal_style,str) or decimal_style not in {"period","comma"}:
        raise ValueError("choose decimal style period or comma explicitly")
    value=value.strip()
    if not value and allow_blank:return 0
    group,separator=(",",".") if decimal_style=="period" else (".",",")
    whole=rf"(?:[0-9]+|[0-9]{{1,3}}(?:{re.escape(group)}[0-9]{{3}})+)"
    fraction=rf"(?:{re.escape(separator)}[0-9]{{1,{precision}}})?" if precision else ""
    if len(value)>32 or not re.fullmatch(r"[+-]?"+whole+fraction,value):
        raise ValueError(f"invalid {currency} amount; expected {decimal_style} decimal convention and at most {precision} fractional digits")
    clean=value.replace(group,"")
    sign=-1 if clean.startswith("-") else 1
    base,_,frac=clean.lstrip("+-").partition(separator)
    return sign*(int(base)*(10**precision)+int(frac.ljust(precision,"0") or "0"))

def format_amount(minor,currency):
    precision=currency_precision(currency)
    whole,fraction=divmod(abs(minor),10**precision)
    return ("-" if minor<0 else "")+str(whole)+(f".{fraction:0{precision}d}" if precision else "")

def single_currency(rows):
    currencies={r.currency for r in rows}
    if len(currencies)!=1:
        raise ValueError("reports require exactly one currency; mixed currencies cannot be totaled")
    currency=next(iter(currencies))
    currency_precision(currency)
    return currency

def parse_money(value, allow_blank=False):
    value = value.strip()
    if not value and allow_blank:
        return 0
    if len(value) > 32 or not MONEY.fullmatch(value):
        raise ValueError("invalid amount; expected decimal NGN with at most two fractional digits")
    clean = value.replace(",", "")
    sign = -1 if clean.startswith("-") else 1
    whole, _, fraction = clean.lstrip("+-").partition(".")
    return sign * (int(whole)*100 + int(fraction.ljust(2, "0") or "0"))

def parse_date(value, fmt):
    value=value.strip()
    formats={"iso":(r"[0-9]{4}-[0-9]{2}-[0-9]{2}","%Y-%m-%d"),
             "dmy":(r"[0-9]{2}/[0-9]{2}/[0-9]{4}","%d/%m/%Y"),
             "mdy":(r"[0-9]{2}/[0-9]{2}/[0-9]{4}","%m/%d/%Y")}
    if fmt not in formats:raise ValueError("unsupported date format")
    pattern,form=formats[fmt]
    if not re.fullmatch(pattern,value):raise ValueError("date does not match the chosen format")
    try:return dt.datetime.strptime(value,form).date().isoformat()
    except ValueError:raise ValueError("invalid calendar date") from None

def parse_timestamp(value, flag):
    # Do not treat a padding timestamp as a real statement time.
    flag = flag.strip().lower()
    if flag not in {"true", "false"}:
        raise ValueError("has_time must be true or false")
    match = re.fullmatch(r"([0-9]{4}-[0-9]{2}-[0-9]{2})[ T]([0-9]{2}:[0-9]{2}:[0-9]{2})", value.strip())
    if not match:
        raise ValueError("expected an ISO date and HH:MM:SS timestamp")
    day, clock = match.groups()
    day = parse_date(day, "iso")
    try:
        dt.time.fromisoformat(clock)
    except ValueError:
        raise ValueError("invalid clock time") from None
    if flag == "false" and clock != "00:00:00":
        raise ValueError("has_time=false requires midnight padding")
    return day, clock if flag == "true" else None, flag == "true"

def source_row_kind(row):
    return "ofx_transaction_ordinal" if row.currency_basis=="ofx_curdef" else "csv_line"

def source_location(row):
    return f"OFX transaction #{row.source_row}" if source_row_kind(row)=="ofx_transaction_ordinal" else f"CSV line {row.source_row}"

def origin_location(row):
    if row.origin_method=="ocr_reviewed":return f"PDF page {row.origin_page}, OCR line {row.origin_row} (user-reviewed)"
    if row.origin_page is not None:return f"PDF page {row.origin_page}, extracted line {row.origin_row}"
    return f"original worksheet row {row.origin_row}" if row.origin_row is not None else ""

@contextmanager
def open_statement_csv(path):
    """Strict BOM-aware CSV reader; no heuristic decoding and no source writes."""
    max_bytes=20*1024*1024
    with Path(path).open("rb") as raw:
        if os.fstat(raw.fileno()).st_size>max_bytes:
            raise ValueError("CSV exceeds the initial 20 MiB limit")
        prefix=raw.read(4);raw.seek(0)
        if prefix.startswith((codecs.BOM_UTF32_LE,codecs.BOM_UTF32_BE)):
            raise ValueError("UTF-32 CSV is unsupported; use UTF-8 or BOM-marked UTF-16")
        encoding="utf-16" if prefix.startswith((codecs.BOM_UTF16_LE,codecs.BOM_UTF16_BE)) else "utf-8-sig"
        with io.TextIOWrapper(raw,encoding=encoding,errors="strict",newline="") as text:
            def lines():
                try:
                    for line in text:
                        if "\x00" in line:
                            raise ValueError("CSV contains NUL characters; use UTF-8 or BOM-marked UTF-16")
                        yield line
                except UnicodeError:
                    raise ValueError("CSV text encoding is invalid; use UTF-8 or BOM-marked UTF-16") from None
            yield lines()

def normalize(path, profile, date_format, mapping=None):
    if profile == "ofx":
        if date_format!="iso" or mapping is not None:raise ValueError("OFX requires its posted date format, not custom mapping")
        from ofx_import import read_ofx
        return list(read_ofx(path).rows)
    if profile == "custom":
        return normalize_custom(path, date_format, mapping)
    if mapping is not None:
        raise ValueError("mapping is only used with the custom profile")
    if profile not in PROFILES or date_format not in {"iso", "dmy", "mdy"}:
        raise ValueError("unsupported profile or date format")
    if profile == "bankstract" and date_format != "iso":
        raise ValueError("bankstract profile requires ISO timestamps")
    if path.stat().st_size > 20*1024*1024:
        raise ValueError("CSV exceeds the initial 20 MiB limit")
    rows, seen = [], set()
    headers = PROFILES[profile]
    with open_statement_csv(path) as f:
        reader = csv.DictReader(f, strict=True)
        if reader.fieldnames is None or len(set(reader.fieldnames)) != len(reader.fieldnames):
            raise ValueError("missing or duplicate headers")
        # Reject unexpected columns rather than silently losing financial fields.
        if set(reader.fieldnames) != set(headers):
            raise ValueError("headers do not match the selected profile")
        for row in reader:
            if len(rows) >= MAX_TRANSACTIONS:
                raise ValueError("CSV exceeds the supported transaction row limit")
            number = reader.line_num
            try:
                if None in row or any(v is None for v in row.values()):
                    raise ValueError("unexpected number of columns")
                time, has_time, balance = None, None, None
                if profile == "split":
                    date, desc, debit, credit, ref = (row[h] for h in headers)
                    debit, credit = parse_money(debit, True), parse_money(credit, True)
                    if debit < 0 or credit < 0 or bool(debit) == bool(credit):
                        raise ValueError("exactly one positive debit or credit is required")
                    date = parse_date(date, date_format)
                elif profile == "signed":
                    date, desc, amount, ref = (row[h] for h in headers)
                    amount = parse_money(amount)
                    if not amount:
                        raise ValueError("zero amount is not a movement")
                    debit, credit = max(-amount, 0), max(amount, 0)
                    date = parse_date(date, date_format)
                else:
                    date, desc, debit, credit, raw_balance, ref, currency, flag = (row[h] for h in headers)
                    if currency.strip() != "NGN":
                        raise ValueError("only explicit NGN currency is supported")
                    date, time, has_time = parse_timestamp(date, flag)
                    debit, credit = parse_money(debit, True), parse_money(credit, True)
                    if debit < 0 or credit < 0 or not (debit or credit):
                        raise ValueError("debit and credit must be nonnegative with at least one movement")
                    if raw_balance.strip():
                        balance = parse_money(raw_balance)
                desc, ref = desc.strip(), ref.strip()
                if not desc:
                    raise ValueError("description is blank")
                # A duplicate hint retains both rows, and distinguishes reported balances and real times.
                fingerprint = (date, desc, ref, debit, credit, time, has_time, balance)
                rows.append(Transaction(number, date, desc, ref, debit, credit,
                                        fingerprint in seen, time, has_time, balance))
                seen.add(fingerprint)
            except ValueError as exc:
                raise ValueError(f"CSV line {number}: {exc}") from None
    if not rows:
        raise ValueError("no transactions found")
    return rows

CSV_DELIMITERS={"comma":",","semicolon":";","tab":"\t"}

def csv_delimiter(name):
    if not isinstance(name,str) or name not in CSV_DELIMITERS:raise ValueError("select comma, semicolon or tab delimiter explicitly")
    return CSV_DELIMITERS[name]

def read_headers(path, delimiter="comma"):
    """Inspect only the column names; no financial row content is returned."""
    if path.stat().st_size > 20*1024*1024:
        raise ValueError("CSV exceeds the initial 20 MiB limit")
    with open_statement_csv(path) as f:
        headers = csv.DictReader(f, strict=True,delimiter=csv_delimiter(delimiter)).fieldnames
    return validate_headers(headers)

def validate_headers(headers):
    if not headers or any(not h.strip() for h in headers) or len(set(headers)) != len(headers):
        raise ValueError("missing, blank or duplicate headers")
    if len(headers) > 200 or any(len(h) > 200 for h in headers):
        raise ValueError("custom mapping supports up to 200 columns, each at most 200 characters")
    return list(headers)

MAPPING_FIELDS = {"date", "description", "reference", "debit", "credit", "amount", "balance", "currency", "origin_row", "origin_page", "origin_method"}
MAPPING_KEYS = MAPPING_FIELDS | {"positive_means", "assume_ngn", "ignore", "statement_currency", "confirm_currency", "decimal_style", "delimiter", "date_format"}

def validate_mapping(mapping, headers):
    """Require the user to identify all input columns, including explicit ignored columns."""
    headers = validate_headers(headers)
    if not isinstance(mapping, dict) or set(mapping) - MAPPING_KEYS:
        raise ValueError("mapping must be a JSON object containing supported mapping keys")
    csv_delimiter(mapping.get("delimiter","comma"))
    if "date_format" in mapping and (not isinstance(mapping["date_format"],str) or mapping["date_format"] not in {"iso","dmy","mdy"}):
        raise ValueError("invalid template date format")
    for role in ("date", "description"):
        if role not in mapping:
            raise ValueError(f"mapping requires {role}")
    for role in MAPPING_FIELDS & mapping.keys():
        if not isinstance(mapping[role], str) or mapping[role] not in headers:
            raise ValueError(f"{role} must name an exact input column")
    split = "debit" in mapping and "credit" in mapping
    signed = "amount" in mapping
    if split == signed or (signed and ("debit" in mapping or "credit" in mapping)):
        raise ValueError("map either debit and credit columns or one signed amount column")
    if signed and (not isinstance(mapping.get("positive_means"), str) or mapping["positive_means"] not in {"credit", "debit"}):
        raise ValueError("signed amount requires explicit positive_means: credit or debit")
    if not signed and "positive_means" in mapping:
        raise ValueError("positive_means only applies to a signed amount column")
    currency=mapping.get("statement_currency","NGN")
    currency_precision(currency)
    style=mapping.get("decimal_style","period")
    if not isinstance(style,str) or style not in {"period","comma"}:
        raise ValueError("decimal_style must be period or comma")
    if "assume_ngn" in mapping and (mapping["assume_ngn"] is not True or currency!="NGN" or "confirm_currency" in mapping):
        raise ValueError("assume_ngn must be true and only applies to NGN")
    if "confirm_currency" in mapping and (mapping["confirm_currency"] is not True or "statement_currency" not in mapping):
        raise ValueError("confirm_currency requires an explicitly selected statement_currency")
    confirmed=mapping.get("assume_ngn") is True or mapping.get("confirm_currency") is True
    if ("currency" in mapping)==confirmed:
        raise ValueError("map a currency column or explicitly confirm the whole file currency")
    if "origin_page" in mapping and "origin_row" not in mapping:raise ValueError("PDF page provenance requires the extracted line column")
    if "__pdf_method" in headers and mapping.get("origin_method")!="__pdf_method":raise ValueError("OCR method provenance must be mapped, not ignored")
    if "origin_method" in mapping and (mapping.get("origin_page")!="__pdf_page" or mapping.get("origin_row")!="__pdf_line" or mapping["origin_method"]!="__pdf_method"):raise ValueError("OCR method requires PDF page and line provenance")
    used = [mapping[r] for r in MAPPING_FIELDS & mapping.keys()]
    if len(set(used)) != len(used):
        raise ValueError("each input column may be assigned only once")
    ignored = mapping.get("ignore")
    if not isinstance(ignored, list) or any(not isinstance(h, str) for h in ignored):
        raise ValueError("ignore must be an explicit list of unused input columns (empty if none)")
    if len(set(ignored)) != len(ignored) or set(ignored) != set(headers) - set(used):
        raise ValueError("ignore must list exactly the unmapped input columns")
    return mapping.copy()

def load_mapping(path):
    if path.stat().st_size > 64*1024:
        raise ValueError("mapping JSON exceeds 64 KiB")
    def no_duplicate_keys(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate mapping key")
            result[key] = value
        return result
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=no_duplicate_keys)

def save_mapping(mapping,headers,destination):
    checked=validate_mapping(mapping,headers)
    if not str(destination).endswith(".mapping.json"):
        raise ValueError("mapping templates must end with .mapping.json")
    with exclusive_csv(destination) as f:
        json.dump(checked,f,indent=2,ensure_ascii=False);f.write("\n")

def normalize_custom(path, date_format, mapping, *, group_currencies=False):
    if date_format not in {"iso", "dmy", "mdy"}:
        raise ValueError("unsupported date format")
    if path.stat().st_size > 20*1024*1024:
        raise ValueError("CSV exceeds the initial 20 MiB limit")
    if not isinstance(mapping,dict):raise ValueError("custom mapping must be an object")
    if mapping.get("date_format",date_format)!=date_format:raise ValueError("selected date format conflicts with the mapping template")
    rows, seen, origins = [], set(), set()
    with open_statement_csv(path) as f:
        reader = csv.DictReader(f, strict=True,delimiter=csv_delimiter(mapping.get("delimiter","comma")))
        mapping = validate_mapping(mapping, reader.fieldnames)
        selected_currency=mapping.get("statement_currency","NGN")
        if group_currencies and "currency" not in mapping:raise ValueError("grouping requires an explicit mapped currency column")
        style=mapping.get("decimal_style","period")
        for row in reader:
            if len(rows) >= MAX_TRANSACTIONS:
                raise ValueError("CSV exceeds the supported transaction row limit")
            number = reader.line_num
            try:
                if None in row or any(v is None for v in row.values()):
                    raise ValueError("unexpected number of columns")
                date = parse_date(row[mapping["date"]], date_format)
                desc = row[mapping["description"]].strip()
                if not desc:
                    raise ValueError("description is blank")
                ref = row[mapping["reference"]].strip() if "reference" in mapping else ""
                currency=selected_currency
                if group_currencies:
                    currency=row[mapping["currency"]].strip()
                    currency_precision(currency)
                elif "currency" in mapping and row[mapping["currency"]].strip()!=currency:
                    raise ValueError(f"currency must match the selected {currency}; mixed currencies are not combined")
                if "amount" in mapping:
                    amount = parse_currency_amount(row[mapping["amount"]],currency,decimal_style=style)
                    if mapping["positive_means"] == "debit":
                        amount = -amount
                    debit, credit = max(-amount, 0), max(amount, 0)
                else:
                    debit = parse_currency_amount(row[mapping["debit"]],currency,True,style)
                    credit = parse_currency_amount(row[mapping["credit"]],currency,True,style)
                if debit < 0 or credit < 0 or not (debit or credit):
                    raise ValueError("debit and credit must be nonnegative with at least one movement")
                raw_balance = row[mapping["balance"]].strip() if "balance" in mapping else ""
                balance = parse_currency_amount(raw_balance,currency,decimal_style=style) if raw_balance else None
                origin = None;origin_page=None;origin_method=None
                if "origin_page" in mapping:
                    raw_page=row[mapping["origin_page"]].strip()
                    if not re.fullmatch(r"[1-9][0-9]{0,2}",raw_page) or int(raw_page)>500:raise ValueError("PDF page provenance must be 1–500")
                    origin_page=int(raw_page)
                if "origin_row" in mapping:
                    raw_origin = row[mapping["origin_row"]].strip()
                    if not re.fullmatch(r"[1-9][0-9]{0,6}", raw_origin) or int(raw_origin)>1048576:
                        raise ValueError("original worksheet row must be a valid positive row number")
                    origin=int(raw_origin)
                    key=(origin_page,origin)
                    if key in origins:
                        raise ValueError("duplicate original worksheet row number" if origin_page is None else "duplicate PDF page and extracted line")
                    origins.add(key)
                if "origin_method" in mapping:
                    origin_method=row[mapping["origin_method"]].strip()
                    if origin_method!="ocr_reviewed":raise ValueError("OCR provenance must declare user-reviewed rows")
                fingerprint = (currency,date, desc, ref, debit, credit, balance)
                rows.append(Transaction(number, date, desc, ref, debit, credit,
                                        fingerprint in seen, None, False, balance,
                                        "mapped_column" if "currency" in mapping else ("user_confirmed_ngn" if currency=="NGN" else "user_confirmed_currency"), origin,currency,origin_page,origin_method))
                seen.add(fingerprint)
            except ValueError as exc:
                raise ValueError(f"CSV line {number}: {exc}") from None
    if not rows:
        raise ValueError("no transactions found")
    if group_currencies:
        groups={}
        for row in rows:groups.setdefault(row.currency,[]).append(row)
        return {currency:tuple(group) for currency,group in sorted(groups.items())}
    return rows

def ngn(kobo):
    whole, fraction = divmod(abs(kobo), 100)
    return f"{'-' if kobo < 0 else ''}{whole}.{fraction:02d}"

def spreadsheet_safe(text):
    if text.lstrip().startswith(("=", "+", "-", "@")) or text.startswith(("\t", "\r", "\n")):
        return "'" + text
    return text

def check_balances(rows, order):
    """Check adjacent reported balances only when the user confirms chronological row order."""
    if any(source_row_kind(r)=="ofx_transaction_ordinal" for r in rows):raise ValueError("OFX does not provide per-transaction reported balances; adjacent balance checks unavailable")
    if order not in {"oldest-first", "newest-first"}:
        raise ValueError("explicit balance order required")
    if not rows or any(r.has_time is None for r in rows):
        raise ValueError("balance checks require the bankstract or custom mapped profile")
    single_currency(rows)
    ordered = rows if order == "oldest-first" else list(reversed(rows))
    result = {}
    previous = None
    for row in ordered:
        if previous and (
            row.date < previous.date or
            (row.date == previous.date and row.has_time and previous.has_time and row.time < previous.time)
        ):
            raise ValueError("rows contradict selected balance order; no balance checks were performed")
        if row.reported_balance is None:
            check = BalanceCheck("missing_balance")
        elif previous is None:
            check = BalanceCheck("no_previous")
        elif previous.reported_balance is None:
            check = BalanceCheck("missing_previous")
        else:
            expected = previous.reported_balance + row.credit - row.debit
            difference = row.reported_balance - expected
            check = BalanceCheck("match" if difference == 0 else "mismatch", difference)
        result[row.source_row] = check
        previous = row
    return result

@contextmanager
def exclusive_csv(destination):
    """Write privately to a same-directory temp file and install without overwriting."""
    destination=Path(destination)
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(f"output already exists: {destination}")
    fd,name=tempfile.mkstemp(prefix=".naija-report-",suffix=".tmp",dir=destination.parent)
    temp=Path(name)
    try:
        with os.fdopen(fd,"w",encoding="utf-8",newline="") as f:
            yield f
            f.flush()
            os.fsync(f.fileno())
        # A same-filesystem hard link installs a complete file atomically and refuses
        # an existing destination, including a concurrent creator or symlink.
        os.link(temp,destination)
    finally:
        temp.unlink(missing_ok=True)

def export(rows, destination, checks=None):
    # Legacy output columns stay identical. Extra fields only attach to the extended profile.
    currency=single_currency(rows)
    money=lambda amount: format_amount(amount,currency)
    extended = any(r.has_time is not None for r in rows)
    custom = any(r.currency_basis is not None for r in rows)
    has_origin = any(r.origin_row is not None for r in rows)
    has_ofx=any(source_row_kind(r)=="ofx_transaction_ordinal" for r in rows)
    has_pdf=any(r.origin_page is not None for r in rows)
    with exclusive_csv(destination) as f:
        writer = csv.writer(f)
        base_fields=FIELDS if currency=="NGN" else [v.replace("_ngn","_amount") for v in FIELDS]
        extra_fields=EXTENDED_FIELDS if currency=="NGN" else [v.replace("_ngn","_amount") for v in EXTENDED_FIELDS]
        writer.writerow(base_fields + (extra_fields if extended else []) + (["currency_basis"] if custom else []) + (["origin_row"] if has_origin else []) + (["source_row_kind"] if has_ofx else []) + (["origin_page","origin_kind"] if has_pdf else []))
        for r in rows:
            fields = [r.source_row, r.date, spreadsheet_safe(r.description),
                      spreadsheet_safe(r.reference), currency, money(r.debit), money(r.credit),
                      money(r.credit-r.debit), "yes" if r.possible_duplicate else "no"]
            if extended:
                check = (checks or {}).get(r.source_row, BalanceCheck("not_requested"))
                fields += [r.time or "", "true" if r.has_time else "false",
                           "" if r.reported_balance is None else money(r.reported_balance),
                           check.status, "" if check.difference is None else money(check.difference)]
            if custom:
                fields.append(r.currency_basis or "")
            if has_origin:
                fields.append(r.origin_row if r.origin_row is not None else "")
            if has_ofx:fields.append(source_row_kind(r))
            if has_pdf:fields.extend([r.origin_page or "", ("pdf_ocr_reviewed_line" if r.origin_method=="ocr_reviewed" else "pdf_text_line") if r.origin_page is not None else "worksheet_row" if r.origin_row is not None else ""])
            writer.writerow(fields)

def summarize(rows, checks=None):
    currency=single_currency(rows)
    money=lambda amount: format_amount(amount,currency)
    debit, credit = sum(r.debit for r in rows), sum(r.credit for r in rows)
    flags = sum(r.possible_duplicate for r in rows)
    summary = f"{len(rows)} rows | Debits {currency} {money(debit)} | Credits {currency} {money(credit)} | Net {currency} {money(credit-debit)} | {flags} possible duplicates (included in totals)"
    if checks is not None:
        matches = sum(c.status == "match" for c in checks.values())
        mismatches = sum(c.status == "mismatch" for c in checks.values())
        unchecked = len(checks)-matches-mismatches
        summary += f" | Balance checks: {matches} match, {mismatches} mismatch, {unchecked} not checkable"
    return summary

def is_flagged(row,checks=None):
    check=(checks or {}).get(row.source_row)
    return row.possible_duplicate or (check is not None and check.status in {"mismatch","missing_balance","missing_previous"})

def filter_rows(rows,checks=None,query="",mode="all"):
    query=query.strip().casefold()
    if mode not in {"all","flagged","duplicates","mismatch","debits","credits"}:
        raise ValueError("unsupported review filter")
    result=[]
    for row in rows:
        check=(checks or {}).get(row.source_row)
        if mode=="flagged" and not is_flagged(row,checks):continue
        if mode=="duplicates" and not row.possible_duplicate:continue
        if mode=="mismatch" and not (check and check.status=="mismatch"):continue
        if mode=="debits" and not row.debit:continue
        if mode=="credits" and not row.credit:continue
        if query and query not in " ".join((row.date,row.description,row.reference,str(row.source_row),str(row.origin_row or ""))).casefold():
            continue
        result.append(row)
    return result

def review_reason(row, checks=None):
    check=(checks or {}).get(row.source_row)
    reasons=[]
    if row.possible_duplicate:reasons.append("Possible repeated record; compare against original source")
    if check and check.status=="mismatch":reasons.append("Reported balance differs from expected adjacent balance")
    if check and check.status=="missing_balance":reasons.append("Reported balance is missing")
    if check and check.status=="missing_previous":reasons.append("Previous reported balance is missing")
    return "; ".join(reasons)

def export_issues(rows,destination,checks=None):
    currency=single_currency(rows)
    if Path(destination).suffix.lower()!=".csv":raise ValueError("issue list destination must be .csv")
    issues=filter_rows(rows,checks,mode="flagged")
    has_ofx=any(source_row_kind(r)=="ofx_transaction_ordinal" for r in rows)
    has_pdf=any(r.origin_page is not None for r in rows)
    with exclusive_csv(destination) as f:
        w=csv.writer(f)
        w.writerow(["report_type","source_row","origin_row","currency","possible_duplicate","balance_status","balance_difference_amount","review_reason"]+(["source_row_kind"] if has_ofx else [])+(["origin_page","origin_kind"] if has_pdf else []))
        for row in issues:
            c=(checks or {}).get(row.source_row)
            w.writerow(["issues_only_not_full_statement",row.source_row,row.origin_row or "",currency,
                        "yes" if row.possible_duplicate else "no",c.status if c else "not_requested",
                        "" if c is None or c.difference is None else format_amount(c.difference,currency),
                        review_reason(row,checks)]+([source_row_kind(row)] if has_ofx else [])+([row.origin_page or "", ("pdf_ocr_reviewed_line" if row.origin_method=="ocr_reviewed" else "pdf_text_line") if row.origin_page is not None else "worksheet_row" if row.origin_row is not None else ""] if has_pdf else []))

def summary_report(rows,checks=None):
    currency=single_currency(rows)
    debits=sum(r.debit for r in rows);credits=sum(r.credit for r in rows)
    return {"report_type":"statement_review_totals","currency":currency,
            "row_count":len(rows),"period_start":min(r.date for r in rows),"period_end":max(r.date for r in rows),
            "debits":format_amount(debits,currency),"credits":format_amount(credits,currency),
            "net_movement":format_amount(credits-debits,currency),
            "possible_duplicates":sum(r.possible_duplicate for r in rows),
            "flagged_rows":sum(bool(is_flagged(r,checks)) for r in rows),
            "balance_checks_requested":checks is not None,
            "balance_matches":sum(c.status=="match" for c in (checks or {}).values()),
            "balance_mismatches":sum(c.status=="mismatch" for c in (checks or {}).values()),
            "balance_not_checkable":sum(c.status not in {"match","mismatch"} for c in (checks or {}).values()),
            "note":"Totals include possible duplicates; no verified balance or currency conversion. Aggregate financial values may still be private."}

def export_summary(rows,destination,checks=None,source_metadata=None):
    report=summary_report(rows,checks)
    if source_metadata is not None:report.update(source_metadata)
    suffix=Path(destination).suffix.lower()
    if suffix not in {".json",".csv"}:raise ValueError("summary destination must be .csv or .json")
    with exclusive_csv(destination) as f:
        if suffix==".csv":
            writer=csv.writer(f);writer.writerow(["metric","value"]);writer.writerows(report.items())
        else:
            json.dump(report,f,indent=2,ensure_ascii=False);f.write("\n")

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path, nargs="?")
    parser.add_argument("--profile", choices=[*PROFILES, "custom","ofx"])
    parser.add_argument("--date-format", choices=["iso", "dmy", "mdy"])
    parser.add_argument("--mapping", type=Path, help="Explicit local JSON mapping for --profile custom")
    parser.add_argument("--list-columns", action="store_true", help="Print only CSV column names as JSON")
    parser.add_argument("--delimiter",choices=list(CSV_DELIMITERS),help="Delimiter for standalone --list-columns; custom import uses the mapping template")
    parser.add_argument("--preview", action="store_true", help="Validate and show totals without writing a file")
    parser.add_argument("--output-kind",choices=["transactions","summary","issues"],default="transactions",help="Select full CSV, aggregate summary or separate issue list")
    parser.add_argument("--balance-order", choices=["oldest-first", "newest-first"],
                        help="Optional balance checks; assert chronological row order and continuous statement balance")
    args = parser.parse_args(argv)
    if args.list_columns:
        if args.output is not None or args.preview or args.profile or args.date_format or args.mapping or args.balance_order or args.output_kind!="transactions":
            parser.error("--list-columns is standalone; supply only the CSV path")
        try:
            print(json.dumps(read_headers(args.input,args.delimiter or "comma"), ensure_ascii=False))
        except (OSError, ValueError, csv.Error, UnicodeError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        return 0
    if args.delimiter:parser.error("--delimiter is only used with --list-columns; specify it in a custom mapping")
    if not args.profile or not args.date_format:
        parser.error("--profile and --date-format are required")
    if (args.profile == "custom") != (args.mapping is not None):
        parser.error("--profile custom requires --mapping; other profiles do not use it")
    if args.preview and args.output_kind!="transactions":parser.error("--output-kind applies to an output file, not preview")
    if args.preview == (args.output is not None):
        parser.error("supply either an output path or --preview, not both")
    try:
        mapping = load_mapping(args.mapping) if args.mapping else None
        ofx_meta=None
        if args.profile=="ofx":
            if args.date_format!="iso":raise ValueError("OFX requires --date-format iso")
            from ofx_import import read_ofx,metadata
            result=read_ofx(args.input);rows=result.rows;ofx_meta=metadata(result)
        else:rows = normalize(args.input, args.profile, args.date_format, mapping)
        if args.balance_order and mapping is not None and "balance" not in mapping:
            raise ValueError("balance check requires a mapped balance column")
        checks = check_balances(rows, args.balance_order) if args.balance_order else None
        if not args.preview:
            if args.output_kind=="summary":export_summary(rows,args.output,checks,source_metadata=ofx_meta)
            elif args.output_kind=="issues":export_issues(rows,args.output,checks)
            else:export(rows,args.output,checks)
    except (OSError, ValueError, csv.Error, UnicodeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(summarize(rows, checks))
    if ofx_meta is not None:print(json.dumps(ofx_meta,ensure_ascii=False))
    if mapping is not None:
        print(f"Explicitly ignored columns: {len(mapping['ignore'])}; source CSV unchanged.")
        if mapping.get("assume_ngn") or mapping.get("confirm_currency"):
            print(f"Currency basis: user explicitly confirmed all amounts are {mapping.get('statement_currency','NGN')}.")
    if checks and any(c.status == "mismatch" for c in checks.values()):
        print("Warning: reported balances do not all chain; review mismatches before relying on the report.", file=sys.stderr)
    return 0

if __name__ == "__main__":
    sys.exit(main())
