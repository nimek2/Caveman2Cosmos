"""Run after review.py with stdout redirected to matrix.csv."""
import csv
import sys
import statistics
import math
rows = list(csv.DictReader(open(sys.argv[1] if len(sys.argv)>1 else "matrix.csv")))
assert len(rows) == 96
R = {(int(r["scenario"]), int(r["mask"])): {k: int(v) for k,v in r.items()} for r in rows}
assert len(R) == 96
for (s,m),r in R.items():
    assert r['defense'] == r['checks'] == 40800
    assert r['deal_scans'] == (480 if m&2 else 5160)
    assert r['paging_sorts'] == (0 if m&1 else 120)
    assert r['worker_plan_hits'] == ((66 if s==1 else 96) if m&4 else 0)
    if m&16:
        for key in ('religion','diplomacy','civics'):
            assert r[key] == R[s,m^2][key], (s,m,key)
    assert r['limited_economies'] == ((5040 if m&2 else 4920) if m&1 else 0)
    for key in ('juggles', 'process_reviews', 'worker_reviews'):
        if s == 2:
            assert r[key] == R[0,m][key], (s,m,key)
        if not m&8:
            assert r[key] == 40800
        elif s != 1:
            expected = {'juggles': 3720, 'process_reviews': 4040 if m&16 else 13542, 'worker_reviews': 3080}
            assert r[key] == expected[key], (s,m,key,r[key])
for s in (0,1,2):
    assert R[s,31]['process_reviews']<=R[s,15]['process_reviews']
print('PASS 96 combinations/scenarios. Control counts, phase timing and worker reuse.')
if len(sys.argv)>2:
    ts=list(csv.DictReader(open(sys.argv[2])))
    assert len(ts)==4140
    for s in ('0','1','2'):
        def measure(mask):
            data=sorted(float(r["round_ms"]) for r in ts if r["case"]==s and int(r["mask"])==mask)
            assert len(data)==230
            return statistics.median(data),data[math.ceil(0.95*len(data))-1]
        off, on = measure(0), measure(31)
        print(s,'OFF',off,'ON',on,'median reduction %', round((1-on[0]/off[0])*100,1),'P95 reduction %',round((1-on[1]/off[1])*100,1))
