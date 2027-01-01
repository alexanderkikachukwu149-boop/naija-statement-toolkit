"""Small reproducible comparison benchmark with synthetic data, no input files."""
import sys,time,resource
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from statement_compare import Snapshot,compare,filter_entries
from statement_toolkit import Transaction
count=25000
a=Snapshot.from_rows("benchmark-A.csv",[Transaction(i+2,"2027-01-01","fictional",f"TEST-{i:06}",i+1,0) for i in range(count)])
b=Snapshot.from_rows("benchmark-B.csv",[Transaction(i+2,"2027-01-01","fictional",f"TEST-{i:06}",i+1 if i%10 else i+2,0) for i in range(count)])
start=time.perf_counter();r=compare(a,b,confirmed=True);elapsed=time.perf_counter()-start
assert r.counts["aligned"]==22500 and r.counts["changed"]==2500 and len(r.entries)==count
start=time.perf_counter();items=filter_entries(r,"changed");search_elapsed=time.perf_counter()-start
assert len(items)==2500
print(f"50,000 input rows; 25,000 comparison entries; comparison {elapsed:.3f}s; issue filter {search_elapsed:.3f}s; peak process RSS {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024:.1f} MiB (Linux)")
