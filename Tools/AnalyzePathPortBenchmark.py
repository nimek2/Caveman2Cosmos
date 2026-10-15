"""Compare the single final performance/master campaign on common steady turns."""
from pathlib import Path
import argparse, csv, json, re, statistics

def records(path):
    result=[]
    for line in path.read_text(encoding='utf-8-sig').splitlines():
        row=dict(re.findall(r'(\w+)=([^\s]+)',line))
        result.append(row)
    return result

def stats(values):
    return dict(mean=statistics.mean(values),median=statistics.median(values),minimum=min(values),maximum=max(values))

def load(path):
    manifest=json.loads((path/'manifest.json').read_text(encoding='utf-8-sig'))
    assert manifest['fullDllRecalculation'] and manifest['autosaveDisabledInDLL']
    assert 'completed\t1' in (path/'recalculation.tsv').read_text()
    assert not (path/'PythonErr.log').read_text(errors='replace').strip(), 'Python errors'
    assert json.loads((path/'saves-before.json').read_text(encoding='utf-8-sig'))==json.loads((path/'saves-after.json').read_text(encoding='utf-8-sig'))
    rows=records(path/'PathPortTiming.log')
    root={int(r['turn']):float(r['rootMs'])/1000 for r in rows if 'rootMs' in r}
    return manifest,rows,root

def summarize(path,data,turns):
    manifest,rows,root=data
    scopes={}
    for name in ('GAME','PLAYER','UNITS','MOVES','PATH','HEURISTIC'):
        rs=[r for r in rows if r.get('scope')==name and int(r['turn']) in turns]
        calls=sum(int(r['calls']) for r in rs)
        samples=sum(int(r['samples']) for r in rs)
        seconds=sum(float(r['totalMs']) for r in rs)/1000
        estimated=sum(float(r['totalMs'])*int(r['calls'])/int(r['samples']) for r in rs if int(r['samples']))/1000
        scopes[name]=dict(calls=calls,samples=samples,secondsPerTurn=seconds/len(turns),estimatedSecondsPerTurn=estimated/len(turns),nanosecondsPerCall=(seconds*1e9/samples if samples else None))
    with (path/'memory-samples.tsv').open(encoding='utf-8-sig') as f:
        memory=[r for r in csv.DictReader(f,delimiter='\t') if int(r['turn']) in turns]
    # Civ4 emits BeginGameTurn at the end-of-turn entry, before incrementing
    # its counter. Keep the hook's turn labels; shifting them loses alignment
    # with the movement work in the native log.
    intervals={int(t):float(v) for t,v in (line.split('\t') for line in (path/'turn-times.tsv').read_text().splitlines())}
    return dict(manifest=manifest,turns=turns,rootSeconds=stats([root[t] for t in turns]),turnSeconds={t:root[t] for t in turns},pythonTurnSeconds={t:intervals[t] for t in turns if t in intervals},pythonIntervalSeconds=stats([intervals[t] for t in turns if t in intervals]),scopes=scopes,memory={n:stats([int(r[col])/1048576 for r in memory]) for n,col in [('privateMiB','privateBytes'),('workingSetMiB','workingSetBytes')]})

def main():
    p=argparse.ArgumentParser();p.add_argument('master',type=Path);p.add_argument('performance',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    x,y=load(a.master),load(a.performance)
    assert x[0]['saveSha256']==y[0]['saveSha256']
    assert (a.master/'seeds.tsv').read_bytes()==(a.performance/'seeds.tsv').read_bytes()
    turns=sorted(t for t in x[2].keys()&y[2].keys() if t>=max(x[0]['startTurn'],y[0]['startTurn'])+2 and t<min(x[0]['endTurn'],y[0]['endTurn'])-1)
    assert len(turns)>=5, 'Need multiple complete steady turns'
    result={name:summarize(path,data,turns) for name,path,data in [('master',a.master,x),('performance',a.performance,y)]}
    before=result['master']['pythonIntervalSeconds']['mean'];after=result['performance']['pythonIntervalSeconds']['mean']
    result['savingSeconds']=before-after;result['savingPercent']=100*(before-after)/before
    before=result['master']['rootSeconds']['mean'];after=result['performance']['rootSeconds']['mean']
    result['nativeRootSavingSeconds']=before-after;result['nativeRootSavingPercent']=100*(before-after)/before
    states=[];initial=[]
    for directory in (a.master,a.performance):
        lines=(directory/'state.tsv').read_text().splitlines()
        initial.append(lines[0]);states.append(dict(line.split('\t') for line in lines))
    result['stateParity']={t:states[0][t]==states[1][t] for t in states[0].keys()&states[1].keys()}
    result['initialFingerprintMatches']=initial[0]==initial[1]
    result['sameRecordedFingerprints']=all(result['stateParity'].values())
    a.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
    print(json.dumps({k:result[k] for k in ('savingSeconds','savingPercent','sameRecordedFingerprints')},indent=2))
    for name in ('master','performance'):print(name,json.dumps({k:result[name][k] for k in ('turns','rootSeconds','pythonIntervalSeconds','memory','scopes')},indent=2))

if __name__=='__main__':main()
