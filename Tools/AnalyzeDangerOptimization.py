"""Compare verified full game rounds and sampled danger scopes; never sum nested timers."""
from pathlib import Path
import argparse
import csv
import json
import re
import statistics


def load(directory):
    m=json.loads((directory/'manifest.json').read_text(encoding='utf-8-sig'))
    assert m['fullDllRecalculation'] and m['autosaveDisabledInDLL'] and m['normalProfile']
    assert 'completed\t1' in (directory/'recalculation.tsv').read_text()
    assert not (directory/'PythonErr.log').read_text(errors='replace').strip()
    a=json.loads((directory/'saves-before.json').read_text(encoding='utf-8-sig'))
    b=json.loads((directory/'saves-after.json').read_text(encoding='utf-8-sig'))
    assert a==b, 'Original saves changed: '+str(directory)
    intervals={int(t):float(s) for t,s in (row.split('\t') for row in (directory/'turn-times.tsv').read_text().splitlines())}
    turns={t for t in intervals if m['startTurn']+2<=t<m['endTurn']-1}
    return m,intervals,turns


def records(path):
    if not path.exists():return []
    return [dict(re.findall(r'(\w+)=([^\s]+)',s)) for s in path.read_text().splitlines()]


def describe(values):
    return dict(mean=statistics.mean(values),median=statistics.median(values),minimum=min(values),maximum=max(values))


def summarize(directory,data,turns):
    m,intervals,_=data
    with (directory/'memory-samples.tsv').open(encoding='utf-8-sig') as f:
        memory=[r for r in csv.DictReader(f,delimiter='\t') if int(r['turn']) in turns]
    result=dict(directory=str(directory),manifest=m,turns=turns,
        fullTurnSeconds={t:intervals[t] for t in turns},fullTurn=describe([intervals[t] for t in turns]),
        memory={key:describe([int(r[col])/1048576 for r in memory]) for key,col in
            [('privateMiB','privateBytes'),('workingSetMiB','workingSetBytes')]},scopes={},danger={},counters={})
    rows=[r for r in records(directory/'PathPortTiming.log') if int(r['turn']) in turns]
    for scope in sorted({r['scope'] for r in rows if 'scope' in r}):
        part=[r for r in rows if r.get('scope')==scope]
        result['scopes'][scope]=dict(calls=sum(int(r['calls']) for r in part),
            estimatedSeconds=sum(float(r['totalMs'])*int(r['calls'])/int(r['samples']) for r in part if int(r['samples']))/1000/len(turns))
    rows=[r for r in records(directory/'DangerTiming.log') if int(r['turn']) in turns and 'name' in r]
    for name in sorted({r['name'] for r in rows}):
        part=[r for r in rows if r['name']==name]
        if 'value' in part[0]:result['counters'][name]=sum(int(r['value']) for r in part)/len(turns)
        else:result['danger'][name]=dict(callsPerTurn=sum(int(r['calls']) for r in part)/len(turns),
            estimatedSeconds=sum(float(r['estimatedMs']) for r in part)/1000/len(turns),
            samples=sum(int(r['samples']) for r in part))
    return result


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--run',action='append',required=True,help='label=directory')
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--compare',action='append',help='Explicit before:after labels instead of adjacent runs')
    args=parser.parse_args()
    paths={k:Path(v) for k,v in (r.split('=',1) for r in args.run)}
    data={k:load(p) for k,p in paths.items()}
    assert len({d[0]['saveSha256'] for d in data.values()})==1
    assert len({(p/'seeds.tsv').read_text().strip() for p in paths.values()})==1
    turns=sorted(set.intersection(*(d[2] for d in data.values())))
    assert len(turns)>=5
    result=dict(turns=turns,runs={k:summarize(paths[k],d,turns) for k,d in data.items()},comparisons=[])
    labels=list(paths)
    pairs=[p.split(':',1) for p in args.compare] if args.compare else zip(labels,labels[1:])
    for before,after in pairs:
        x,y=result['runs'][before],result['runs'][after]
        a=x['fullTurn']['mean'];b=y['fullTurn']['mean']
        fp=lambda p:dict(row.split('\t',1) for row in (p/'state.tsv').read_text().splitlines())
        sx,sy=fp(paths[before]),fp(paths[after])
        result['comparisons'].append(dict(before=before,after=after,savingSeconds=a-b,savingPercent=100*(a-b)/a,
            stateParity={t:sx[str(t)]==sy[str(t)] for t in turns}))
    result['notes']=['First partial round, one complete warmup round and final incomplete interval excluded.',
        'Danger/lookup/scan/unit-check timers nest: never add them.',
        'Inner timings are sampled; whole turn is independently measured at BeginGameTurn.',
        'AI trajectories may differ; a whole-turn change is not pure function speedup.',
        'Historical master/performance lack the extra DangerTiming observer.']
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    for k,r in result['runs'].items():
        print(k,'turn',round(r['fullTurn']['mean'],4),'private avg/peak',
            round(r['memory']['privateMiB']['mean'],2),round(r['memory']['privateMiB']['maximum'],2))
        print(' danger',json.dumps(r['danger']))
        print(' counters',r['counters'])
    print(json.dumps(result['comparisons'],indent=2))


if __name__=='__main__':main()
