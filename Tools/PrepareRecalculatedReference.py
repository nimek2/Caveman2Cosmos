"""Export an exact Git reference and add only the benchmark recalculation hook.

Never modifies the source checkout or the reference commit. All build products
stay in the new output folder; the compiler/dependencies use the existing SDK.
"""
import argparse
import io
import re
from pathlib import Path
import subprocess
import tarfile

repo = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('commit')
parser.add_argument('output', type=Path)
parser.add_argument('--aggregate-timers', action='store_true', help='Add the same lightweight stage timers used by routeRev; no gameplay changes.')
parser.add_argument('--timing-only', action='store_true', help='Keep identical aggregate turn timers; compile detailed AI and economy counters out.')
parser.add_argument('--ai-profile', action='store_true', help='Enable existing detailed AI counters for a separate diagnostic run, not the headline timing comparison.')
parser.add_argument('--ai-hotspots', action='store_true', help='Measure founding-value and unit-upgrade callers in an AI diagnostic reference.')
parser.add_argument('--thread-cpu', action='store_true', help='Measure CPU time of the main AI root scopes, diagnostic builds only.')
parser.add_argument('--economy-profile', action='store_true', help='Include aggregate economy phases in the AI diagnostic build.')
args = parser.parse_args()
output = args.output.resolve()
if not output.is_relative_to(repo / 'Build') or output.exists():
    raise SystemExit('Use a new reference directory inside the workspace Build directory.')
commit = subprocess.check_output(['git', 'rev-parse', args.commit], cwd=repo, text=True).strip()
archive = subprocess.check_output(['git', 'archive', commit, 'Sources'], cwd=repo)
output.mkdir(parents=True)
with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
    tar.extractall(output, filter='data')
sources = output / 'Sources'
(sources / 'BenchmarkRecalculation.h').write_bytes((repo / 'Sources/BenchmarkRecalculation.h').read_bytes())
encoding = 'latin-1'
interface = sources / 'CyGameInterface.cpp'
text = interface.read_bytes().decode(encoding)
if '#include "BenchmarkRecalculation.h"' not in text:
    text = text.replace('#include "CyReplayInfo.h"', '#include "CyReplayInfo.h"\n#include "BenchmarkRecalculation.h"')
if '.def("recalculateModifiersForBenchmark"' not in text:
    text = text.replace('python::class_<CyGame>("CyGame")', 'python::class_<CyGame>("CyGame")\n#ifdef C2C_RECALCULATED_BENCHMARK\n\t\t.def("recalculateModifiersForBenchmark", &recalculateModifiersForBenchmark)\n#endif')
interface.write_bytes(text.encode(encoding))
popup = sources / 'CvDLLButtonPopup.cpp'
text = popup.read_bytes().decode(encoding)
anchor = 'bool CvDLLButtonPopup::launchModifierRecalculationPopup(CvPopup* pPopup, CvPopupInfo &info)'
before, after = text.split(anchor, 1)
brace = after.index('{') + 1
hook = '\n#ifdef C2C_RECALCULATED_BENCHMARK\n\tconst CvString recalcMarker = GC.getInitCore().getDLLPath() + "\\\\AIPerfBenchmark.active";\n\tif (GetFileAttributesA(recalcMarker.c_str()) != INVALID_FILE_ATTRIBUTES) return false;\n#endif\n'
popup.write_bytes((before + anchor + after[:brace] + hook + after[brace:]).encode(encoding))
if args.aggregate_timers:
    for header in ('ResourcePerfComparison.h', 'TradeLogging.h', 'EconomyPhasePerf.h'):
        data = (repo / 'Sources' / header).read_bytes()
        if header == 'ResourcePerfComparison.h':
            data = data.replace(b'return "routeRev";', b'return "masterPerformance";')
            data = data.replace(b'return "PerfComparison_Mod.log";', b'return "PerfComparison_Performance.log";')
        (sources / header).write_bytes(data)
    targets = {
        'CvGame.cpp': (('CvGame::doTurn', 'GAME_ROUND'), ('CvGame::updateMoves', 'UPDATE_MOVES')),
        'CvPlayer.cpp': (('CvPlayer::doTurn', 'PLAYER_TURN'), ('CvPlayer::doTurnUnits', 'PLAYER_UNITS'),
                         ('CvPlayer::updatePlotGroups', 'PLOT_GROUPS'), ('CvPlayer::updateTradeRoutes', 'TRADE_ROUTES')),
        'CvCity.cpp': (('CvCity::doTurn', 'CITY_TURN'), ('CvCity::processBonus', 'BONUS_EFFECTS')),
        'CvPlotGroup.cpp': (('CvPlotGroup::recalculatePlots', 'PLOT_REBUILD'),),
    }
    for filename, functions in targets.items():
        path = sources / filename
        text = path.read_bytes().decode(encoding)
        if 'ResourcePerfComparison::Timer' in text:
            raise SystemExit('Reference already has aggregate stage timers; refusing duplicate instrumentation.')
        text = text.replace('#include "CvGameCoreDLL.h"', '#include "CvGameCoreDLL.h"\n#include "ResourcePerfComparison.h"', 1)
        for function, scope in functions:
            pattern = r'(void\s+' + re.escape(function) + r'\s*\([^)]*\)\s*\{)'
            timer = '\n\tResourcePerfComparison::Timer comparisonTimer(ResourcePerfComparison::%s);' % scope
            text, count = re.subn(pattern, lambda m: m.group(1) + timer, text)
            if count != 1:
                raise SystemExit('Expected one timer target: ' + function)
        path.write_bytes(text.encode(encoding))
bff = sources / 'fbuild.bff'
text = bff.read_bytes().decode(encoding)
deps = (repo / 'Build/deps').as_posix()
text = text.replace("'$BUILD_DIR$\\deps\\Microsoft Visual C++ Toolkit 2003'", "'%s/Microsoft Visual C++ Toolkit 2003'" % deps)
text = text.replace("'$BUILD_DIR$\\deps\\Microsoft SDKs\\Windows\\v6.0'", "'%s/Microsoft SDKs/Windows/v6.0'" % deps)
text = text.replace("'$BUILD_DIR$/deps'", "'%s'" % deps)
bff_text = text
config = """.ConfigRecalculatedReference =
[
    Using(.ConfigNonDebugCommon)
    .ConfigName = 'RecalculatedReference'
    .CLOptions + ' /DC2C_RECALCULATED_BENCHMARK'
]
"""
if args.timing_only:
    if args.ai_profile:raise SystemExit('Use separate diagnostic and timing references.')
    config=config.replace('/DC2C_RECALCULATED_BENCHMARK','/DC2C_RECALCULATED_BENCHMARK /DC2C_AI_PERF_ENABLE /DC2C_AI_PERF_WALL_ONLY /DC2C_ECONOMY_PHASE_STATS=0')
    header=sources/'AIPerf.h'
    data=header.read_bytes().replace(b'#ifdef C2C_AI_PERF_ENABLE',b'#if defined(C2C_AI_PERF_ENABLE) && !defined(C2C_AI_PERF_WALL_ONLY)',1)
    header.write_bytes(data)
if args.ai_profile:
    if not (sources / 'AIPerf.h').exists():
        raise SystemExit('This reference has no detailed AI instrumentation.')
    config = config.replace('/DC2C_RECALCULATED_BENCHMARK', '/DC2C_RECALCULATED_BENCHMARK /DC2C_AI_PERF_ENABLE /DC2C_AI_PERF_WALL_ONLY')
if args.thread_cpu or args.economy_profile:
    if not args.ai_profile:raise SystemExit('CPU/economy detail requires --ai-profile')
    if args.thread_cpu:config=config.replace('/DC2C_RECALCULATED_BENCHMARK','/DC2C_RECALCULATED_BENCHMARK /DC2C_AI_PERF_CPU')
    if args.economy_profile:config=config.replace('/DC2C_RECALCULATED_BENCHMARK','/DC2C_RECALCULATED_BENCHMARK /DC2C_ECONOMY_PHASE_STATS=1')
if args.ai_hotspots:
    if not args.ai_profile:
        raise SystemExit('--ai-hotspots requires --ai-profile')
    header = sources / 'AIPerf.h'
    text = header.read_bytes().decode(encoding)
    scopes = tuple(scope for scope in ('FOUND_VALUES', 'UNIT_PRE', 'UNIT_POST', 'UNIT_UPGRADE', 'UPGRADE_CITY', 'CONTRACT_TENDERS') if '"%s"' % scope not in text)
    if text.count(', NUM_SCOPES') != 1 or text.count('"SAFETY_BOUND"') != 1:
        raise SystemExit('Unexpected AI scope declarations.')
    if scopes:
        text = text.replace(', NUM_SCOPES', ', ' + ', '.join(scopes) + ', NUM_SCOPES')
    # Existing tender/path scopes may already follow SAFETY_BOUND. Rebuild
    # labels in actual enum order rather than inserting new labels before them.
    scope_enum = re.search(r'enum Scope\s*\{([^}]+)\}', text, re.S)
    scope_names = re.search(r'(const char\* scopeNames\[\]\s*=\s*\{)(.*?)(\s*\};)', text, re.S)
    if not scope_enum or not scope_names:
        raise SystemExit('Missing AI scope enum/labels.')
    names = re.findall(r'\b[A-Z][A-Z_]+\b', scope_enum.group(1))
    names = [name for name in names if name != 'NUM_SCOPES']
    labels = '\n\t\t\t' + ', '.join('"%s"' % name for name in names)
    text = text[:scope_names.start(2)] + labels + text[scope_names.end(2):]
    header.write_bytes(text.encode(encoding))
    targets = {
        'CvPlayerAI.cpp': (('CvPlayerAI::AI_updateFoundValues', 'FOUND_VALUES'), ('CvPlayerAI::AI_doTurnUnitsPre', 'UNIT_PRE'), ('CvPlayerAI::AI_doTurnUnitsPost', 'UNIT_POST')),
        'CvUnitAI.cpp': (('CvUnitAI::AI_upgrade', 'UNIT_UPGRADE'),),
        'CvUnit.cpp': (('CvUnit::getUpgradeCity', 'UPGRADE_CITY'),),
        'CvContractBroker.cpp': (('CvContractBroker::finalizeTenderContracts', 'CONTRACT_TENDERS'),),
    }
    for filename, functions in targets.items():
        path = sources / filename
        text = path.read_bytes().decode(encoding)
        if '#include "AIPerf.h"' not in text:
            text = text.replace('#include "CvGameCoreDLL.h"', '#include "CvGameCoreDLL.h"\n#include "AIPerf.h"', 1)
        for function, scope in functions:
            pattern = r'(' + re.escape(function) + r'\s*\([^)]*\)\s*(?:const\s*)?\{)'
            timer = '\n\tAI_PERF_SCOPE(%s);' % scope
            if timer.strip() in text:
                continue
            text, count = re.subn(pattern, lambda m: m.group(1) + timer, text)
            expected = 2 if function == 'CvUnit::getUpgradeCity' else 1
            if count != expected: raise SystemExit('Unexpected AI caller target: ' + function)
        path.write_bytes(text.encode(encoding))
bff_text = bff_text.replace('.ConfigAssert =', config + '.ConfigAssert =', 1)
anchor = '.Configs = {'
bff_text = bff_text.replace(anchor, anchor + ' .ConfigRecalculatedReference,', 1)
(sources / 'recalculated-reference.bff').write_bytes(bff_text.encode(encoding))
(output / 'reference.txt').write_text(commit + '\n', encoding='ascii')
print(output)
