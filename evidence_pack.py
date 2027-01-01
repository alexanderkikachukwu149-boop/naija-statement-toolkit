"""Portable, private evidence pack creation and bounded integrity checks.

The ZIP does not include the original statement. Normalized reports and notes may
contain sensitive financial information. Hash validation detects inconsistent
bundle contents, not authenticity, signatures, or correctness of user decisions.
"""
import argparse
import hashlib
import json
import os
import re
import tempfile
import zipfile
from pathlib import Path
from statement_toolkit import export,export_summary,export_issues
from review_journal import Journal,_strict_object,_bad_constant
VERSION=1
FILES=("transactions.csv","totals.json","issues.csv","journal.json","README.txt")
MAX_PACK=64*1024*1024
README="""NAIJA statement evidence package, format version 1
Contains normalized transactions, aggregate totals, source issue pointers and review annotations.
The original source file is NOT included. Keep it separately and use the journal's import recipe to reproduce the normalized snapshot.
The journal fingerprint identifies normalized data and the import recipe, not original file authenticity.
The manifest hashes identify the enclosed files. They are not digital signatures; anyone able to replace the bundle and manifest can recompute them.
Review decisions are user annotations; they do not certify balances or remove flags, update a ledger or establish fraud.
This ZIP is NOT encrypted. Reports, references, descriptions, amounts, headers and notes may contain sensitive financial information. Keep private.
"""

def _sha_file(p):
    digest=hashlib.sha256()
    with p.open("rb") as f:
        while chunk:=f.read(65536):digest.update(chunk)
    return digest.hexdigest()

def export_pack(journal,destination):
    dest=Path(destination)
    if dest.suffix.lower()!=".zip":raise ValueError("evidence package destination must be .zip")
    if dest.resolve()==journal.snapshot.source:raise ValueError("never overwrite the original source")
    if dest.exists() or dest.is_symlink():raise FileExistsError("evidence package destination already exists")
    with tempfile.TemporaryDirectory(prefix="naija-evidence-") as scratch:
        root=Path(scratch);snapshot=journal.snapshot;checks=None if snapshot.checks is None else dict(snapshot.checks)
        export(snapshot.rows,root/"transactions.csv",checks)
        export_summary(snapshot.rows,root/"totals.json",checks,source_metadata=json.loads(snapshot.recipe_json).get("group_scope") or json.loads(snapshot.recipe_json).get("ofx_metadata"))
        export_issues(snapshot.rows,root/"issues.csv",checks)
        journal.save(root/"journal.json")
        (root/"README.txt").write_text(README,encoding="utf-8")
        manifest={"version":VERSION,"kind":"naija_statement_evidence","snapshot_fingerprint":snapshot.fingerprint,
                  "currency":snapshot.currency,"source_row_count":len(snapshot.rows),
                  "files":{name:{"bytes":(root/name).stat().st_size,"sha256":_sha_file(root/name)} for name in FILES}}
        data=(json.dumps(manifest,indent=2,sort_keys=True)+"\n").encode()
        if sum(v["bytes"] for v in manifest["files"].values())+len(data)>MAX_PACK:
            raise ValueError("evidence package exceeds 64 MiB uncompressed; export reports separately")
        fd,tempname=tempfile.mkstemp(prefix=".naija-evidence-",suffix=".tmp",dir=dest.parent)
        temp=Path(tempname)
        try:
            with os.fdopen(fd,"wb") as f:
                with zipfile.ZipFile(f,"w",zipfile.ZIP_DEFLATED,compresslevel=5) as z:
                    for name in FILES:z.write(root/name,name)
                    z.writestr("manifest.json",data)
                f.flush();os.fsync(f.fileno())
            verify_pack(temp)
            os.link(temp,dest)
        finally:temp.unlink(missing_ok=True)
    return manifest

def verify_pack(path):
    """Verify known filenames, bounds and hashes without extracting or executing anything."""
    path=Path(path)
    if path.stat().st_size>MAX_PACK+1024*1024:raise ValueError("package file too large")
    expected=set(FILES)|{"manifest.json"}
    try:
        with zipfile.ZipFile(path) as z:
            infos=z.infolist();names=[i.filename for i in infos]
            if len(names)!=len(expected) or set(names)!=expected:raise ValueError("package contains missing, duplicate or unexpected entries")
            if any(i.flag_bits & 1 or i.is_dir() or (i.external_attr>>16)&0o170000==0o120000 for i in infos):
                raise ValueError("encrypted, directory or symlink entries are not supported")
            if sum(i.file_size for i in infos)>MAX_PACK:raise ValueError("package exceeds uncompressed size limit")
            if z.getinfo("manifest.json").file_size>16384:raise ValueError("package manifest too large")
            with z.open("manifest.json") as f:raw=f.read(16385)
            if len(raw)>16384:raise ValueError("package manifest too large")
            m=json.loads(raw.decode("utf-8"),object_pairs_hook=_strict_object,parse_constant=_bad_constant)
            if not isinstance(m,dict) or set(m)!={"version","kind","snapshot_fingerprint","currency","source_row_count","files"}:
                raise ValueError("invalid evidence manifest")
            if type(m["version"]) is not int or m["version"]!=VERSION or m["kind"]!="naija_statement_evidence":
                raise ValueError("unsupported evidence package")
            from statement_toolkit import currency_precision,MAX_TRANSACTIONS
            currency_precision(m["currency"])
            if type(m["source_row_count"]) is not int or not 1<=m["source_row_count"]<=MAX_TRANSACTIONS or not isinstance(m["snapshot_fingerprint"],str) or not re.fullmatch("[0-9a-f]{64}",m["snapshot_fingerprint"]):
                raise ValueError("invalid manifest snapshot metadata")
            if not isinstance(m["files"],dict) or set(m["files"])!=set(FILES):raise ValueError("invalid manifest file list")
            for name in FILES:
                entry=m["files"][name]
                if not isinstance(entry,dict) or set(entry)!={"bytes","sha256"} or type(entry["bytes"]) is not int or entry["bytes"]!=z.getinfo(name).file_size or not isinstance(entry["sha256"],str) or not re.fullmatch("[0-9a-f]{64}",entry["sha256"]):
                    raise ValueError("invalid file metadata: "+name)
                count=0;digest=hashlib.sha256()
                with z.open(name) as f:
                    while chunk:=f.read(65536):
                        count+=len(chunk)
                        if count>entry["bytes"]:raise ValueError("package size mismatch: "+name)
                        digest.update(chunk)
                if count!=entry["bytes"] or digest.hexdigest()!=entry["sha256"]:raise ValueError("package checksum mismatch: "+name)
            for name in ("journal.json","totals.json"):
                if z.getinfo(name).file_size>10*1024*1024:raise ValueError("metadata report exceeds 10 MiB")
            journal=json.loads(z.read("journal.json").decode("utf-8"),object_pairs_hook=_strict_object,parse_constant=_bad_constant)
            totals=json.loads(z.read("totals.json").decode("utf-8"),object_pairs_hook=_strict_object,parse_constant=_bad_constant)
            expected={"fingerprint":m["snapshot_fingerprint"],"currency":m["currency"],"row_count":m["source_row_count"]}
            snap=journal.get("snapshot") if isinstance(journal,dict) else None
            if not isinstance(snap,dict) or any(snap.get(key)!=value or type(snap.get(key)) is not type(value) for key,value in expected.items()):
                raise ValueError("journal snapshot metadata disagrees with manifest")
            if not isinstance(totals,dict) or totals.get("currency")!=m["currency"] or type(totals.get("row_count")) is not int or totals.get("row_count")!=m["source_row_count"]:
                raise ValueError("totals metadata disagrees with manifest")
            return m
    except (zipfile.BadZipFile,RuntimeError,NotImplementedError,UnicodeError,json.JSONDecodeError,RecursionError) as exc:
        raise ValueError("invalid evidence package: "+str(exc)) from None

def main(argv=None):
    p=argparse.ArgumentParser(description="Verify a local Naija evidence ZIP without extraction; integrity only, not authenticity.")
    p.add_argument("package",type=Path);a=p.parse_args(argv)
    try:m=verify_pack(a.package)
    except (ValueError,OSError) as exc:p.exit(2,"Cannot verify: "+str(exc)+"\n")
    print(f"Integrity checks passed for {len(m['files'])} enclosed files; {m['currency']} · {m['source_row_count']} source rows. No authenticity or reconciliation certification.")
    return 0

if __name__=="__main__":raise SystemExit(main())
