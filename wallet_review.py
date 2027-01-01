#!/usr/bin/env python3
"""Local review of documented Access Bank WaaS wallet-transfer CSV layout.

This is a synthetic-tested layout adapter, not a retail statement parser or bank connection.
"""
import argparse
import csv
import getpass
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from pathlib import Path

from statement_toolkit import parse_date, parse_money, ngn, spreadsheet_safe, exclusive_csv

MAX_TRANSACTIONS=100000
HEADERS = ("TransactionRef", "Date", "DebitAccount", "CreditAccount", "Amount", "Status", "Narration")
FIELDS = ("source_row", "date", "reference", "narration", "source_status", "source_amount_ngn",
          "currency_basis", "account_direction", "review_status",
          "candidate_debit_ngn", "candidate_credit_ngn", "candidate_net_ngn")

@dataclass(frozen=True)
class WalletRow:
    source_row: int
    date: str
    reference: str
    narration: str
    status: str
    amount: int
    direction: str
    review_status: str

    @property
    def included(self):
        return self.review_status == "candidate_success"

    @property
    def debit(self):
        return self.amount if self.included and self.direction == "outgoing" else 0

    @property
    def credit(self):
        return self.amount if self.included and self.direction == "incoming" else 0

def validate_identifier(value):
    # Account labels are opaque strings; never parse them as numbers or strip leading zeros.
    value = value.strip()
    if not value or len(value)>128 or any(ord(c)<32 or ord(c)==127 for c in value):
        raise ValueError("missing or invalid wallet identifier")
    return value

def classify(debit_account, credit_account, selected):
    if debit_account == selected and credit_account == selected:
        return "self"
    if debit_account == selected:
        return "outgoing"
    if credit_account == selected:
        return "incoming"
    return "unrelated"

def review_wallet(path, selected_account, confirm_ngn):
    """Keep every well-formed source row, withholding all uncertain movement candidates."""
    if confirm_ngn is not True:
        raise ValueError("explicitly confirm that the entire source file is NGN")
    selected = validate_identifier(selected_account)
    if path.stat().st_size > 20*1024*1024:
        raise ValueError("CSV exceeds the initial 20 MiB limit")
    rows = []
    by_reference = defaultdict(list)
    with path.open("r",encoding="utf-8-sig",newline="") as f:
        reader = csv.DictReader(f,strict=True)
        if not reader.fieldnames or len(set(reader.fieldnames))!=len(reader.fieldnames) or set(reader.fieldnames)!=set(HEADERS):
            raise ValueError("headers do not match documented WaaS CSV layout")
        for raw in reader:
            if len(rows)>=MAX_TRANSACTIONS:
                raise ValueError("CSV exceeds the supported transaction row limit")
            number = reader.line_num
            try:
                if None in raw or any(v is None for v in raw.values()):
                    raise ValueError("unexpected number of columns")
                ref, date, debit_account, credit_account, amount, status, narration=(raw[h].strip() for h in HEADERS)
                if not ref or len(ref)>200:
                    raise ValueError("missing or invalid transaction reference")
                date=parse_date(date,"iso")
                debit_account,credit_account=validate_identifier(debit_account),validate_identifier(credit_account)
                amount=parse_money(amount)
                if amount<=0:
                    raise ValueError("a wallet transfer amount must be positive")
                direction=classify(debit_account,credit_account,selected)
                if status=="FAILED":
                    reason="failed_transfer"
                elif status!="SUCCESS":
                    reason="unknown_status"
                elif direction=="unrelated":
                    reason="unrelated_account"
                elif direction=="self":
                    reason="self_transfer"
                else:
                    reason="candidate_success"
                # Keep identifiers only temporarily for exact reference-conflict detection.
                fingerprint=(date,debit_account,credit_account,amount,status,narration)
                by_reference[ref].append((len(rows),fingerprint))
                rows.append(WalletRow(number,date,ref,narration,status,amount,direction,reason))
            except ValueError as exc:
                raise ValueError(f"CSV line {number}: {exc}") from None
    if not rows:
        raise ValueError("no wallet transactions found")
    # A repeated reference is evidence of ambiguity, not grounds for record deletion.
    # Hold *all* rows in a repeated-reference group out of candidate totals until reviewed.
    for group in by_reference.values():
        if len(group)>1:
            reason="repeated_reference" if len({pair[1] for pair in group})==1 else "reference_conflict"
            for index,_ in group:
                rows[index]=replace(rows[index],review_status=reason)
    return rows

def summarize_wallet(rows):
    debit,credit=sum(r.debit for r in rows),sum(r.credit for r in rows)
    included=sum(r.included for r in rows)
    counts=Counter(r.review_status for r in rows)
    result=(f"{len(rows)} source rows | {included} candidate movements | {len(rows)-included} withheld"
            f" | Candidate debits NGN {ngn(debit)} | Candidate credits NGN {ngn(credit)}"
            f" | Candidate net NGN {ngn(credit-debit)}")
    reasons=", ".join(f"{reason}: {count}" for reason,count in sorted(counts.items()) if reason!="candidate_success")
    if reasons:
        result+=" | Withheld reasons: "+reasons
    if not any(r.direction!="unrelated" for r in rows):
        result+=" | WARNING: selected wallet did not match any account in the file"
    return result

def export_wallet(rows,destination):
    with exclusive_csv(destination) as f:
        writer=csv.writer(f)
        writer.writerow(FIELDS)
        for r in rows:
            writer.writerow([r.source_row,r.date,spreadsheet_safe(r.reference),
                spreadsheet_safe(r.narration),spreadsheet_safe(r.status),ngn(r.amount),
                "user_confirmed_ngn",r.direction,r.review_status,
                ngn(r.debit) if r.included else "",
                ngn(r.credit) if r.included else "",
                ngn(r.credit-r.debit) if r.included else ""])

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("input",type=Path)
    p.add_argument("output",type=Path,nargs="?")
    p.add_argument("--preview",action="store_true",help="Review totals without writing a report")
    p.add_argument("--confirm-ngn",action="store_true",help="Confirm source amounts are all NGN")
    p.add_argument("--demo",action="store_true",help="Use only the bundled fictional fixture with its known synthetic wallet")
    a=p.parse_args(argv)
    if a.preview==(a.output is not None):
        p.error("supply either an output path or --preview, not both")
    if not a.confirm_ngn:
        p.error("--confirm-ngn is required because source has no currency column")
    try:
        if a.demo:
            fixture=Path(__file__).resolve().parent/"examples"/"synthetic-waas.csv"
            if a.input.resolve()!=fixture.resolve():
                raise ValueError("--demo accepts only the bundled fictional fixture")
            selected="DEMO-WALLET-A"
        else:
            # Do not pass account identifiers on the command line or write them to logs.
            if not sys.stdin.isatty():
                raise ValueError("interactive account selection requires a terminal; use the local desktop interface")
            selected=getpass.getpass("Wallet account identifier (hidden, not a credential): ")
        rows=review_wallet(a.input,selected,a.confirm_ngn)
        if not a.preview:
            export_wallet(rows,a.output)
    except (OSError,ValueError,csv.Error,UnicodeError,EOFError) as exc:
        print(f"Error: {exc}",file=sys.stderr)
        return 1
    print(summarize_wallet(rows))
    print("Candidate movements are not a verified bank balance. Every source row is retained; uncertain groups are withheld.")
    return 0

if __name__=="__main__":
    sys.exit(main())
