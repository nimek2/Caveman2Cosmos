"""Isolated native pathfinder checks/benchmarks; never builds or launches the game."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import runpy
import subprocess
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[2]
COMMON_ROOT = ROOT
sys.path.insert(0, str(ROOT / 'Test'))


def environment(arch):
    env = dict(os.environ)
    if arch == 'x86':
        sdk = COMMON_ROOT / 'Build/deps/Microsoft Visual C++ Toolkit 2003'
        env['PATH'] = str(sdk / 'bin') + os.pathsep + env['PATH']
        return env, sdk / 'bin/cl.exe', [
            '/O2', '/MD', '/EHsc', '/Zc:forScope',
            '/I' + str(sdk / 'include'), '/I' + str(ROOT / 'Sources'),
            '/I' + str(COMMON_ROOT / 'Build/deps/Boost-1.55.0/include'),
        ], ['/LIBPATH:' + str(sdk / 'lib')]
    deps = COMMON_ROOT / 'Build/OpenCiv4/deps'
    output = subprocess.check_output(
        'cmd.exe /d /s /c ""' + str(deps / 'msvc/setup_x64.bat') + '" && set"', text=True)
    for line in output.splitlines():
        if '=' in line and not line.startswith('='):
            key, value = line.split('=', 1)
            env[key] = value
    return env, deps / 'msvc/VC/Tools/MSVC/14.44.35207/bin/Hostx64/x64/cl.exe', [
        '/O2', '/MD', '/EHsc', '/std:c++20', '/permissive',
        '/DC2C_OPEN_CIV4',
        '/I' + str(deps / 'openciv4-dll/compat'), '/I' + str(ROOT / 'Sources'),
        '/I' + str(COMMON_ROOT / 'Build/deps/Boost-1.55.0/include'),
    ], []


def main():
    global ROOT, COMMON_ROOT
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--architecture', choices=['x86', 'x64'], required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--only', nargs='*', help='Test filenames, relative to Test/')
    parser.add_argument('--mode', choices=['tests', 'syntax'], default='tests')
    parser.add_argument('--source', type=Path, help='Target checkout; dependencies stay in the common repository')
    parser.add_argument('--road-baseline', help='Immutable Git baseline for complete old/current road consumers')
    args = parser.parse_args()
    if args.source:
        ROOT = args.source.resolve()
        sys.path.insert(0, str(ROOT / 'Test'))
    common = Path(subprocess.check_output(['git', 'rev-parse', '--git-common-dir'], cwd=ROOT, text=True).strip())
    if not common.is_absolute():
        common = ROOT / common
    COMMON_ROOT = common.resolve().parent
    if args.road_baseline:
        os.environ['C2C_ROAD_CACHE_BASELINE'] = args.road_baseline
    out = args.output.resolve() / args.architecture
    out.mkdir(parents=True, exist_ok=True)
    os.environ['C2C_NATIVE_TEST_OUTPUT'] = str(out)
    env, compiler, flags, libraries = environment(args.architecture)
    commands = []

    if args.mode == 'syntax':
        if args.architecture == 'x64':
            # Reuse the actual DLL definitions/include order without its shared
            # PCH, OBJ, DLL or Ninja state. This is syntax-only compilation.
            ninja = (COMMON_ROOT / 'Build/OpenCiv4/build/build.ninja').read_text()
            definitions = re.search(r'^  DEFINES = (.*)$', ninja, re.M).group(1).split()
            production = re.search(r'^  FLAGS = (.*)$', ninja, re.M).group(1).split()
            production = [f for f in production if not f.startswith(('/Y', '/Fp', '/FI'))]
            includes = re.search(r'^  INCLUDES = (.*)$', ninja, re.M).group(1).split()
            includes = [f.replace(str(COMMON_ROOT / 'Sources'), str(ROOT / 'Sources')) for f in includes]
            syntax_flags = definitions + production + includes
        else:
            deps = COMMON_ROOT / 'Build/deps'
            syntax_flags = flags + ['/I' + str(p) for p in [
                deps / 'Microsoft SDKs/Windows/v6.0/Include',
                deps / 'Microsoft SDKs/Windows/v6.0/Include/mfc',
                deps / 'Python24/include', deps / 'Boost-1.32.0/include', ROOT / 'Sources/include']]
            syntax_flags += ['/D' + d for d in [
                'WIN32', '_WINDOWS', 'XERCES_STATIC_LIBRARY', '_MOD_SENTRY',
                '_MOD_FRACTRADE', '_MOD_GOVWORKERS', 'LOG_AI']]
        rows = []
        sources = args.only or ['RoadConnectivity.cpp', 'ConnectionRequests.cpp',
            'UnitTravelConnectivity.cpp', 'CvCityAI.cpp', 'CvGame.cpp', 'CvPlot.cpp',
            'CvUnitAI.cpp', 'CvPlayer.cpp', 'CvReachablePlotSet.cpp']
        for name in sources:
            command = [str(compiler), '/nologo', '/Zs'] + syntax_flags + [
                '/FI' + str(ROOT / 'Sources/CvGameCoreDLL.h'), str(ROOT / 'Sources' / name)]
            print('SYNTAX', args.architecture, name, flush=True)
            with (out / ('syntax-' + name + '.log')).open('w') as log:
                result = subprocess.run(command, cwd=out, env=env, stdout=log, stderr=subprocess.STDOUT)
            rows.append(dict(name=name, returncode=result.returncode, command=command))
            (out / 'syntax-results.json').write_text(json.dumps(rows, indent=2) + '\n')
        print('PASS' if all(r['returncode'] == 0 for r in rows) else 'FAIL', len(rows), 'syntax checks')
        return 0 if all(r['returncode'] == 0 for r in rows) else 1

    def compile_and_run(source, name):
        # NativeRegression and the other shared runner normally use common
        # output folders. Override only this process, keeping other agents isolated.
        path = out / (name + '.cpp')
        path.write_text('#include "NavalDecisionDiagnostics.h"\n' + source, encoding='ascii')
        command = [str(compiler), '/nologo'] + flags + [
            '/Fe' + str(out / (name + '.exe')), '/Fo' + str(out / (name + '.obj')),
            str(path), '/link'] + libraries
        commands.append(command)
        subprocess.run(command, cwd=out, env=env, check=True)
        subprocess.run([str(out / (name + '.exe'))], cwd=out, env=env, check=True)

    import NativeRegression
    import PerformancePortTestSupport
    NativeRegression.compile_and_run = compile_and_run
    PerformancePortTestSupport.compile_and_run = compile_and_run
    tests = args.only or [
        'ReadOnlyRouteConnectivityRegression.py', 'SharedRoadConnectivityRegression.py',
        'SharedRoadWorkerDecisionsRegression.py', 'ConnectionRequestsRegression.py',
        'ConnectionPlanningEquivalenceRegression.py', 'WorkerRouteFailuresRegression.py',
        'WorkerRouteQueryMemoRegression.py', 'WorkerRouteTravelPolicyRegression.py',
        'RouteCityBoundRegression.py', 'TravelConnectivityRegression.py',
        'RailRoadRevolutionRegression.py', 'OpenCiv4ReachableFrontierRegression.py',
        'OpenCiv4RoadCacheBenchmark.py',
    ]
    rows = []
    for name in tests:
        print('RUN', args.architecture, name, flush=True)
        started = time.perf_counter()
        row = dict(name=name, passed=False)
        log = out / (name + '.log')
        # Capture compiler and fixture stdout too; Python redirect_stdout alone
        # would not capture subprocess descriptors.
        with log.open('w', encoding='utf-8') as stream:
            saved_out, saved_err = os.dup(1), os.dup(2)
            try:
                sys.stdout.flush()
                sys.stderr.flush()
                os.dup2(stream.fileno(), 1)
                os.dup2(stream.fileno(), 2)
                sys.argv = [str(ROOT / 'Test' / name)]
                if name == 'RouteCityBoundRegression.py':
                    sys.argv.append('--nearest-first')
                try:
                    runpy.run_path(str(ROOT / 'Test' / name), run_name='__main__')
                    row['passed'] = True
                except Exception:
                    traceback.print_exc()
            finally:
                sys.stdout.flush()
                sys.stderr.flush()
                os.dup2(saved_out, 1)
                os.dup2(saved_err, 2)
                os.close(saved_out)
                os.close(saved_err)
        row['elapsedSeconds'] = time.perf_counter() - started
        row['log'] = str(log)
        rows.append(row)
        print(log.read_text(encoding='utf-8'), end='', flush=True)
        (out / 'results.json').write_text(json.dumps(rows, indent=2) + '\n')
    manifest = dict(
        architecture=args.architecture, head=subprocess.check_output(
            ['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
        commands=commands, allPass=all(row['passed'] for row in rows),
        gameLaunched=False, dllBuilt=False,
        fixtureHashes={p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                       for p in out.glob('*.cpp')})
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    return 0 if manifest['allPass'] else 1


if __name__ == '__main__':
    sys.exit(main())
