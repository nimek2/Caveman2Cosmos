"""Shared actual-function fixture runner, usable from either Git worktree."""
from pathlib import Path
import os
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def function(text, signature):
    start = text.index(signature)
    end = text.index('{', start) + 1
    depth = 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]


def native_sdk():
    sdk = ROOT/'Build/deps/Microsoft Visual C++ Toolkit 2003'
    if not sdk.exists():
        common = Path(subprocess.check_output(
            ['git', 'rev-parse', '--git-common-dir'], cwd=ROOT, text=True).strip())
        if not common.is_absolute():
            common = ROOT/common
        sdk = common.resolve().parent/'Build/deps/Microsoft Visual C++ Toolkit 2003'
    return sdk


def compile_and_run(source, name):
    out = ROOT/'Build/NativeAIRegression'
    out.mkdir(parents=True, exist_ok=True)
    # Extracted production functions retain these observer macros. Ordinary
    # builds compile them out through the actual header, as these fixtures do.
    (out/(name+'.cpp')).write_text('#include "NavalDecisionDiagnostics.h"\n'+source, encoding='ascii')
    sdk = native_sdk()
    env = dict(os.environ)
    env['PATH'] = str(sdk/'bin')+os.pathsep+env['PATH']
    boost = sdk.parent/'Boost-1.55.0/include'
    if boost.exists():
        env['INCLUDE'] = str(boost)+os.pathsep+env.get('INCLUDE','')
    subprocess.run([str(sdk/'bin/cl.exe'), '/nologo', '/O2', '/MD', '/EHsc', '/Zc:forScope',
                    '/I'+str(sdk/'include'), '/I'+str(ROOT/'Sources'), '/Fe'+name+'.exe', name+'.cpp',
                    '/link', '/LIBPATH:'+str(sdk/'lib')], cwd=out, env=env, check=True)
    subprocess.run([str(out/(name+'.exe'))], cwd=out, env=env, check=True)
