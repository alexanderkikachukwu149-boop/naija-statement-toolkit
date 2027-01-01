"""Synthetic collision stress test: count candidate ranges without materializing edges."""
import sys,time,resource
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from statement_toolkit import Transaction
from statement_compare import Snapshot,compare
from match_suggestions import suggest
n=10000
a=Snapshot.from_rows("benchmark-a.csv",[Transaction(i+2,"2027-01-01","fictional",f"A-{i}",100,0) for i in range(n)])
b=Snapshot.from_rows("benchmark-b.csv",[Transaction(i+2,"2027-01-01","fictional",f"B-{i}",100,0) for i in range(n)])
r=compare(a,b,confirmed=True)
start=time.perf_counter();s=suggest(r,0);elapsed=time.perf_counter()-start
assert len(s.results)==2*n and s.counts["ambiguous"]==2*n
assert all(x.count==n and len(x.examples)==3 for x in s.results)
print(f"{2*n:,} unresolved rows; {n*n:,} potential amount/date pair possibilities counted without materializing edges; {elapsed:.3f}s; RSS {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024:.1f} MiB (Linux)")
