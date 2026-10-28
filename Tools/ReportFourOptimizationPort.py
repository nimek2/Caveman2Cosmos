"""Whole-turn and process-memory comparison after the four generic ports."""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess
import sys

repo=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--workspace-root',type=Path,default=Path('C:/civ4-dev/Caveman2Cosmos'));a=p.parse_args()
workspace=a.workspace_root.resolve();campaign=workspace/'Build/FourOptimizationPort_2026-10-16'
paths={
 'master':workspace/'Build/PerformancePathPort_2026-10-15/master-run-01',
 'performance_before':workspace/'Build/AIDecisionOptimization_2026-10-16/performance-light-final-01',
 'performance_after':campaign/'performance-four-final-01',
 'routeRev':workspace/'Build/ReachableOptimization_2026-10-16/reachable-after-02',
}
cmd=[sys.executable,str(repo/'Tools/AnalyzeDangerOptimization.py')]
for label,path in paths.items():cmd+=['--run',label+'='+str(path)]
cmd+=['--compare','performance_before:performance_after','--compare','master:performance_after',
      '--compare','performance_after:routeRev','--output',str(campaign/'Results.json')]
subprocess.run(cmd,check=True)
r=json.loads((campaign/'Results.json').read_text());assert r['turns']==[744,745,746,747,748]
assert 'Original mod/INI files restored; save inventory and hashes unchanged.' in (campaign/'run-performance-four-final-01.log').read_text()
assert (campaign/'source-save-before.sha256').read_text()==(campaign/'source-save-after.sha256').read_text()
snap=campaign/'performance-final';m=json.loads((snap/'snapshot.json').read_text())
assert m['fpuPreservingObserver'] and m['wholeTurnComparisonOnly']
assert 'FBuild: OK: Release-build' in (snap/'build.log').read_text(errors='replace')
assert hashlib.sha256((snap/'Build/Release/CvGameCoreDLL.dll').read_bytes()).hexdigest().upper()==r['runs']['performance_after']['manifest']['dllSha256'].upper()
for name,blob in m['productionSourceBlobs'].items():
 assert subprocess.check_output(['git','hash-object','Sources/'+name],cwd=repo,text=True).strip()==blob
base='1285cea7e296accc297c8b08f0d64b9067dba5c4'
commits=subprocess.check_output(['git','rev-list','--reverse',base+'..HEAD'],cwd=repo,text=True).splitlines()
assert len(commits)==4,'Expected exactly four port commits.'
assert not subprocess.check_output(['git','diff','--name-only',base,'--','Assets'],cwd=repo,text=True).strip()
native={}
for name in ('properties-native','workers-native','workers-bounds','defenders-native','defenders-bounds','reachable-native'):
 text=(campaign/(name+'.log')).read_text();assert 'PASS' in text and 'Traceback' not in text;native[name]=text
r['nativeCorrectness']=native
r['production']={'base':base,'routeRevSourceCommits':['ed6f968a4','5b2b72bb5','be4ab819a','d80a7b1d0'],
 'firstThreePerformanceCommits':commits[:3],'snapshotCommit':m['commit'],
 'testedSourceBlobs':m['productionSourceBlobs'],'exactlyFourCommits':True,'newPersistentCacheBytes':0,
 'assetsUnchanged':True,'reportIncludedByAmendingFourthCommit':True}
r['notes'] += [
 'Only one new combined in-game run; no per-package timing runs. Correctness tests execute real C++ functions.',
 'Baseline master/performance and routeRev timings reused from prior completed runs on the same input/seeds/common turns.',
 'Current light observer preserves x87 settings while writing logs. Historical master/performance used an earlier light observer without explicit x87 restoration, so this is not an identical-replay causal experiment.',
 'The performance port keeps its original single improvement layer; the mod-only local-improvement short-circuit was not imported.',
 'Whole-turn differences include changed AI decisions, host variation and observer differences; no isolated gain is assigned to an individual package.',
]
r['memoryDeltaVsPreviousPerformance']={key:r['runs']['performance_after']['memory']['privateMiB'][key]-r['runs']['performance_before']['memory']['privateMiB'][key] for key in ('mean','maximum')}
(repo/'DevExtras/FourOptimizationPortResults_2026-10-16.json').write_text(json.dumps(r,indent=2)+'\n')
labels={'master':'Master — wcześniejszy pomiar','performance_before':'Performance przed czterema pakietami',
 'performance_after':'Performance po czterech pakietach','routeRev':'routeRev — ostatnia wersja'}
rows=[]
for label,d in r['runs'].items():
 mem=d['memory'];rows.append('| %s | %.4f | %.4f | %.2f / %.2f | %.2f / %.2f |'%(labels[label],d['fullTurn']['mean'],d['fullTurn']['median'],mem['privateMiB']['mean'],mem['privateMiB']['maximum'],mem['workingSetMiB']['mean'],mem['workingSetMiB']['maximum']))
turns=['| %d | %s |'%(t,' | '.join('%.3f'%r['runs'][label]['fullTurnSeconds'][str(t)] for label in paths)) for t in r['turns']]
d=r['comparisons'][0];master=r['comparisons'][1];mod=r['comparisons'][2]
base_report=(repo/'DevExtras/FourOptimizationPort_2026-10-16.md').read_text(encoding='utf8').split('\n## Zbiorczy wynik gry')[0]
report="""
## Zbiorczy wynik gry

Przeniesiono cztery pakiety do czterech osobnych commitów. Źródła użyte
w DLL: SNAPSHOT. Raport i narzędzia dołączone przez amend do czwartego commita;
produkcyjne Git bloby wskazane w JSON są identyczne ze źródłami testowanej DLL.
Wcześniejsze trzy commity: COMMITS.

Jeden nowy zbiorczy test gry, bez osobnych prób wydajności pakietów.
Pełna kompilacja Release, prawdziwa rekalkulacja DLL, osiem rund na kopii
Snofru Atomic (Standard 124×200, start 73 miasta / 3863 jednostki).
Porównanie 744–748, bez tury rozruchowej 743 i niepełnych interwałów brzegowych.
Te same ziarna i hash wejścia. Master, stare performance i ostatni routeRev
z istniejących pomiarów; nie uruchamiano ich ponownie.

| Wersja | Średnia s/turę | Mediana s | Private MiB średnia / szczyt | Working set MiB średnia / szczyt |
|---|---:|---:|---:|---:|
ROWS

Performance przed → po: **SAVING s oszczędności (PERCENT%)**.
Master → performance po: **MASTER_SAVING s oszczędności (MASTER_PERCENT%)**.
routeRev względem performance po: **MOD_DELTA s/turę różnicy** (dodatnie oznacza wolniej).
Zgodność częściowych fingerprintów performance przed/po: PARITY/5.

To jedna seria na tym sejwie. AI może wykonywać inne ruchy; suma zysków
pojedynczych pakietów nie wynika z tej tabeli. Obecny lekki obserwator zachowuje
ustawienia x87 przy zapisie logu; historyczne master/performance miały starszą
wersję bez jawnego przywracania tego stanu. Wyniki zachowują wspólny protokół,
sejw i przedział tur, lecz nie są identycznym replayem ani izolowanym testem
przyczynowym. Nie przypisujemy całej różnicy wyłącznie czterem zmianom.

| Tura | Master | Performance przed | Performance po | routeRev |
|---|---:|---:|---:|---:|
TURNS

Testy poprawności: aktywne promocje i BuildUp, 24 000 możliwości jednostki,
1 536 000 punktacji, 12 000 celów oraz 12 000 decyzji konstrukcji; robotnicy
40 000 wyborów, 4080 brzegów obsady i 30 000 relokacji; 3 403 878 granic
matematycznych; obrońcy 24 000 miast i 24 000 fortów, remisy 80/81 tur,
pełne liczenie obsady i naprawy roli, 2 005 002 granice oceny; osiągalność
25 800 przypadków i widoków z rzeczywistymi kontenerami oraz callbackami.
Audyt potwierdził zgodność generic portu, brak zmian pozostałej AI i Assets.
Nie przenoszono LocalEconomy, zmian gospodarki, XML ani dodatkowych warstw.

Nowe trwałe pola/cache: **0 B**. Chwilowe wektory właściwości i kandydatów
oraz bitmapa 3100 B dla tej mapy znikają po decyzji/wyszukiwaniu. Średnia
Private względem dawnego performance: **MEM_MEAN MiB**, szczyt **MEM_PEAK MiB**;
pamięć procesu obejmuje też inne stany AI i fragmentację alokatora.
PythonErr pusty. Instancja testowa zamknięta; pliki moda/INI przywrócone,
oryginalne sejwy i wejściowy Snofru zachowały inwentarze i hashe.
routeRev pozostawiono na d80a7b1d0; niezwiązany brudny skrypt niezmieniony.

Pełne dane: DevExtras/FourOptimizationPortResults_2026-10-16.json.
Surowe przebiegi i snapshot: WorkspaceRoot/Build/FourOptimizationPort_2026-10-16.
Odtwarzanie: RunFourOptimizationPortBenchmark.ps1, ReportFourOptimizationPort.py.
Przygotowanie snapshotu: główny Tools/PrepareDangerBenchmark.py --repository
performance --revision HEAD --light; obserwator w snapshot zachowuje x87.
"""
replacements={'SNAPSHOT':m['commit'],'COMMITS':', '.join('`'+c[:10]+'`' for c in commits[:3]),
 'ROWS':'\n'.join(rows),'TURNS':'\n'.join(turns),'SAVING':'%+.4f'%d['savingSeconds'],
 'PERCENT':'%+.2f'%d['savingPercent'],'MASTER_SAVING':'%+.4f'%master['savingSeconds'],
 'MASTER_PERCENT':'%+.2f'%master['savingPercent'],'MOD_DELTA':'%+.4f'%(-mod['savingSeconds']),
 'PARITY':str(sum(d['stateParity'].values())),
 'MEM_MEAN':'%+.2f'%r['memoryDeltaVsPreviousPerformance']['mean'],
 'MEM_PEAK':'%+.2f'%r['memoryDeltaVsPreviousPerformance']['maximum']}
for key in sorted(replacements,key=len,reverse=True):report=report.replace(key,replacements[key])
(repo/'DevExtras/FourOptimizationPort_2026-10-16.md').write_text(base_report+report,encoding='utf8')
print('WHOLE-TURN:',d)
