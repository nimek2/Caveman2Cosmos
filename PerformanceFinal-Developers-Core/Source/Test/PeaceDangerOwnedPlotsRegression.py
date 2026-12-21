"""Preserve peace danger counts using the production owned-index traversal.

Compiles extracted production counting, plot predicates, owned getter/rebuild
and ownership notification, the production all-area helper, and a per-area
index prototype. No game runs. Timings describe this fixture only.
"""
from pathlib import Path
import csv,hashlib,json,sys,subprocess,os
from NativeRegression import ROOT,function,compile_and_run

team=(ROOT/'Sources/CvTeam.cpp').read_text(encoding='latin1')
map_source=(ROOT/'Sources/CvMap.cpp').read_text(encoding='latin1')
plot=(ROOT/'Sources/CvPlot.cpp').read_text(encoding='latin1')
utils=(ROOT/'Sources/CvGameCoreUtils.cpp').read_text(encoding='latin1')
original=function(team,'int CvTeam::countEnemyDangerByArea(')
indexed=original.replace('CvTeam::countEnemyDangerByArea','CvTeam::indexedDangerByArea')
loop='\tfor (int iI = 0; iI < GC.getMap().numPlots(); iI++)\n\t{\n\t\tCvPlot* pLoopPlot = GC.getMap().plotByIndex(iI);'
replacement='''\tfor (int player = 0; player < MAX_PLAYERS; ++player)
\t{
\t\tif (GET_PLAYER(player).getTeam() != getID()) continue;
\t\tconst std::vector<int>& owned = GC.getMap().getOwnedPlotIndices(player);
\t\tfor (size_t at = 0; at < owned.size(); ++at)
\t\t{
\t\tCvPlot* pLoopPlot = GC.getMap().plotByIndex(owned[at]);'''
assert indexed.count(loop)==1
indexed=indexed.replace(loop,replacement).replace('\treturn iCount;','\t}\n\treturn iCount;')
once=function(team,'int CvTeam::countEnemyDanger(').replace('CvTeam::countEnemyDanger','CvTeam::indexedDangerAllAreas')
# Only candidate enumeration changes. Unit predicates and the plotCount call
# remain byte-identical to the production implementation.
assert indexed.count('pLoopPlot->plotCount(')==once.count('pLoopPlot->plotCount(')==1
old=original.replace('CvTeam::countEnemyDangerByArea','CvTeam::oldDangerByArea')
extracted=[old,indexed,once,
 function(map_source,'void CvMap::rebuildOwnedResourcePlotCache('),
 function(map_source,'const std::vector<int>& CvMap::getOwnedPlotIndices('),
 function(map_source,'void CvMap::updateOwnedResourcePlot('),
 function(utils,'bool PUF_isVisible('),function(utils,'bool PUF_canDefend('),
 function(utils,'bool PUF_isEnemy('),function(utils,'bool PUF_canDefendEnemyNoAnimal('),
 function(plot,'int CvPlot::plotCount(').replace('\tPROFILE_FUNC();','\tPROFILE_FUNC();\n\tRECORD(plotCounts);',1)]
fixture=Path(__file__).with_name('PeaceDangerOwnedPlotsFixture.cpp').read_text().replace('// EXTRACTED_PRODUCTION_AND_CANDIDATES','\n\n'.join(extracted))
architecture='bts-x86' if '--bts-x86' in sys.argv else 'x64'
assert not subprocess.check_output(['powershell','-NoProfile','-Command','Get-Process Civ4BeyondSword,clang-cl,lld-link -ErrorAction SilentlyContinue|Select-Object -ExpandProperty Id;exit 0'],text=True).strip(),'Another game or compiler is active'
if architecture=='bts-x86':
    common=Path(subprocess.check_output(['git','rev-parse','--git-common-dir'],cwd=ROOT,text=True).strip())
    if not common.is_absolute():common=ROOT/common
    shared=common.resolve().parent
    lab=shared/'Build/LobosanSunlight4s_2026-12-01'
    commands=json.loads((lab/'detail-commands.json').read_text())
    command=commands[0][:-2]
    command=[a for a in command if a!='/clang:-flto=full' and not a.startswith('/clang:-fprofile-use=')]
    command=[a for a in command if not a.startswith('/IC:') or 'LobosanSunlight4s_2026-12-01' not in a]
    out=ROOT/'Build/NativeAIRegression';out.mkdir(parents=True,exist_ok=True)
    (out/'peace-owned-bts-x86.cpp').write_text(fixture,encoding='ascii')
    version=subprocess.check_output([command[0],'--version'],text=True);assert 'clang version 23.' in version
    subprocess.run(command+['/I'+str(ROOT/'Sources'),str(out/'peace-owned-bts-x86.cpp'),'/Fo'+str(out/'peace-owned-bts-x86.obj')],cwd=out,check=True)
    sdk=shared/'Build/deps/Microsoft Visual C++ Toolkit 2003'
    windows=shared/'Build/deps/Microsoft SDKs/Windows/v6.0'
    subprocess.run([str(Path(command[0]).parent/'lld-link.exe'),'/OUT:'+str(out/'peace-owned-bts-x86.exe'),'/MACHINE:X86',str(out/'peace-owned-bts-x86.obj'),
        '/nodefaultlib:msvcrt.lib',
        str(shared/'Build/SunlightPerformanceFinal_2026-11-25/native/msvcrt71-compat.lib'),
        str(shared/'Build/CrossCompilerDeterminism/msvc/lib/x86/msvcrt.lib'),
        str(shared/'Build/CrossCompilerDeterminism/msvc/lib/x86/vcruntime.lib'),
        '/LIBPATH:'+str(shared/'Build/OpenCiv4/deps/msvc/Windows Kits/10/Lib/10.0.26100.0/ucrt/x86'),
        '/LIBPATH:'+str(sdk/'lib'),'/LIBPATH:'+str(windows/'Lib'),'kernel32.lib','ucrt.lib'],cwd=out,check=True)
    env=dict(os.environ);env['PATH']=str(sdk/'bin')+os.pathsep+env['PATH']
    subprocess.run([str(out/'peace-owned-bts-x86.exe')],cwd=out,env=env,check=True)
else:compile_and_run(fixture,'peace_owned_'+architecture,architecture=architecture)
out=ROOT/'Build/NativeAIRegression'
rows=list(csv.DictReader((out/'peace-owned-microbench.csv').open()))
result=dict(architecture=architecture,gameRun=False,productionImplementationUnderTest=True,
 originalFunctionSha256=hashlib.sha256(original.encode()).hexdigest(),
 candidateFunctionSha256=hashlib.sha256((indexed+once).encode()).hexdigest(),
 results=rows,limitations=['Synthetic maps, not a replay of Lobosan.',
 'Native fixture is not an in-game turn timing; bts-x86 uses the legacy SDK/STL, other architectures modern CRT/STL.',
 'Original plotCount and unit predicates execute against controlled unit properties.',
 'Ownership cache and its getter/rebuild/notification execute production code.',
 'All-areas variant assumes every initialized plot belongs to a live map area, as in the game.'])
(out/('peace-owned-'+architecture+'.json')).write_text(json.dumps(result,indent=2))
print('Retained report:',out/('peace-owned-'+architecture+'.json'),flush=True)
