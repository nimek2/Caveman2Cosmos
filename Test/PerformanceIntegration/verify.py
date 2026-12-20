"""Run after review.py with stdout redirected to matrix.csv."""
import csv
import sys
import statistics
import math
rows = list(csv.DictReader(open(sys.argv[1] if len(sys.argv)>1 else "matrix.csv")))
assert len(rows) == 384
R = {(int(r["scenario"]), int(r["mask"])): {k: int(v) for k,v in r.items()} for r in rows}
assert set(R) == {(s,m) for s in range(3) for m in range(128)}
for (s,m),r in R.items():
    assert r['defense'] == r['checks'] == 40800
    assert r['deal_scans'] == (480 if m&2 else 5160)
    assert r['paging_sorts'] == (0 if m&1 else 120)
    assert r['worker_plan_hits'] == ((66 if s==1 else 96) if m&4 else 0)
    if m&64:
        original=R[s,m^64]
        assert 0 < r['map_candidates'] < original['map_candidates']
        for key in r:
            if key not in ('mask','map_candidates'):
                assert r[key]==original[key], (s,m,key)
    if m&32:
        original=R[s,m^32]
        for key in r:
            if key not in ('mask','timer_visits','priority_calls','map_candidates'):
                assert r[key]==original[key], (s,m,key)
        assert 0 < r['timer_visits'] < original['timer_visits']
        assert 0 < r['priority_calls'] < original['priority_calls']
    else:
        assert r['timer_visits'] == 10603*4*120
        assert r['priority_calls'] == 8690*2*120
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
print('PASS 384 combinations/scenarios. Control counts, phase timing and worker reuse.')
if sys.argv[2:3] in (['--all'], ['--groups']):
    with open(sys.argv[3]) as file:
        full = list(csv.DictReader(file))
    masks = {0, 127, 4096, 8191} | {8191 ^ (1 << i) for i in range(13)}
    if sys.argv[2] == '--groups':
        from pathlib import Path
        from groups import player_masks
        masks = set(player_masks(Path(__file__).resolve().parents[2]))
        assert len(masks) == 512
    remaining = {(s,m) for s in range(3) for m in masks}
    for item in full:
        row = {k:int(v) for k,v in item.items()}
        s,m = row['scenario'], row['mask']
        remaining.remove((s,m))
        # The extra fixtures must not alter the original scheduler's counters.
        row['mask'] = m & 127
        assert row == R[s,m & 127], (s,m,row)
    assert not remaining, remaining
    if sys.argv[2] == '--groups':
        print('PASS 512 player configurations x 3 scenarios x 120 rounds')
    else:
        print('PASS 51 scenarios, all 13 on, all off, first seven, 13 alone and each switch omitted.')
elif len(sys.argv)>2:
    ts=list(csv.DictReader(open(sys.argv[2])))
    assert len(ts)==2760
    for s in ('0','1','2'):
        def measure(mask):
            data=sorted(float(r["round_ms"]) for r in ts if r["case"]==s and int(r["mask"])==mask)
            assert len(data)==230
            return statistics.median(data),data[math.ceil(0.95*len(data))-1]
        off, five, on, seven = measure(0), measure(31), measure(63), measure(127)
        print(s, '6', on, '7', seven, 'incremental median %', round((1-seven[0]/on[0])*100,1))
        print(s, '5', five, '6', on, 'incremental median %',round((1-on[0]/five[0])*100,1),
              'incremental P95 %',round((1-on[1]/five[1])*100,1))
        print(s,'OFF',off,'ON',on,'median reduction %', round((1-on[0]/off[0])*100,1),'P95 reduction %',round((1-on[1]/off[1])*100,1))
