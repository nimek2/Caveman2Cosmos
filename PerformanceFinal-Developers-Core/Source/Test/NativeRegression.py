"""Shared actual-function fixture runner, usable from either Git worktree."""
from pathlib import Path
import os
import subprocess
import re

ROOT = Path(__file__).resolve().parents[1]


def function(text, signature):
    start = text.index(signature)
    end = text.index('{', start) + 1
    depth = 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]


def compile_and_run(source, name, architecture='x64'):
    assert architecture in ('x86', 'x64')
    out = ROOT/'Build/NativeAIRegression'
    out.mkdir(parents=True, exist_ok=True)
    # Extracted production functions retain these observer macros. Ordinary
    # builds compile them out through the actual header, as these fixtures do.
    (out/(name+'.cpp')).write_text('#include "NavalDecisionDiagnostics.h"\n'+source, encoding='ascii')
    sdk = ROOT/'Build/deps/Microsoft Visual C++ Toolkit 2003'
    if not sdk.exists():
        common = Path(subprocess.check_output(
            ['git', 'rev-parse', '--git-common-dir'], cwd=ROOT, text=True).strip())
        if not common.is_absolute():
            common = ROOT/common
        sdk = common.resolve().parent/'Build/deps/Microsoft Visual C++ Toolkit 2003'
    # User policy: compile native fixtures with Clang 23, including harnesses
    # originally written for VC71. Fixtures do not cross the game ABI; the real
    # DLL build separately retains its x86 legacy STL/CRT compatibility inputs.
    common = Path(subprocess.check_output(['git', 'rev-parse', '--git-common-dir'], cwd=ROOT, text=True).strip())
    if not common.is_absolute(): common = ROOT/common
    shared = common.resolve().parent
    llvm = Path(os.environ.get('C2C_CLANG23', str(shared/'Build/PerformanceFinalClang23_2026-11-25/llvm/bin/clang-cl.exe')))
    version = subprocess.check_output([str(llvm), '--version'], text=True)
    if not re.search(r'clang version 23\.', version): raise RuntimeError('Clang 23 is required: '+version)
    modern = shared/'Build/OpenCiv4/deps/msvc/VC/Tools/MSVC/14.44.35207'
    windows = shared/'Build/OpenCiv4/deps/msvc/Windows Kits/10'
    windows_version = '10.0.26100.0'
    env = dict(os.environ)
    env['PATH'] = str(llvm.parent)+os.pathsep+env['PATH']
    boost = sdk.parent/'Boost-1.55.0/include'
    if boost.exists():
        env['INCLUDE'] = str(boost)+os.pathsep+env.get('INCLUDE','')
    includes = [modern/'include', windows/'Include'/windows_version/'ucrt',
                windows/'Include'/windows_version/'shared', windows/'Include'/windows_version/'um', ROOT/'Sources']
    msvc_library = modern/'lib'/architecture
    if not msvc_library.exists():
        msvc_library = shared/'Build/CrossCompilerDeterminism/msvc/lib'/architecture
    libraries = [msvc_library, windows/'Lib'/windows_version/'ucrt'/architecture, windows/'Lib'/windows_version/'um'/architecture]
    target = ['--target=i686-pc-windows-msvc'] if architecture == 'x86' else []
    subprocess.run([str(llvm), '/nologo', '/O2', '/MT', '/EHsc', '/std:c++14', '/D_CRT_SECURE_NO_WARNINGS', '/W0',
                    '/clang:-fuse-ld=lld', *target, *['/I'+str(p) for p in includes],
                    '/Fe'+name+'.exe', name+'.cpp', '/link', *['/LIBPATH:'+str(p) for p in libraries]],
                   cwd=out, env=env, check=True)
    subprocess.run([str(out/(name+'.exe'))], cwd=out, env=env, check=True)


def native_sdk():
    sdk = ROOT/'Build/deps/Microsoft Visual C++ Toolkit 2003'
    if not sdk.exists():
        common = Path(subprocess.check_output(
            ['git', 'rev-parse', '--git-common-dir'], cwd=ROOT, text=True).strip())
        if not common.is_absolute():
            common = ROOT/common
        sdk = common.resolve().parent/'Build/deps/Microsoft Visual C++ Toolkit 2003'
    return sdk
