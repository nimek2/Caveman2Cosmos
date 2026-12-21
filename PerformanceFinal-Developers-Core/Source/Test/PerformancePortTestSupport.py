"""Native correctness tests against the performance checkout; no game timing."""
from pathlib import Path
import os
import subprocess
ROOT=Path(__file__).resolve().parents[1]
DEPENDENCY_ROOT=next(p for p in (ROOT,)+tuple(ROOT.parents) if (p/'Build/deps/Microsoft Visual C++ Toolkit 2003/bin/cl.exe').exists())
def function(text, signature):
    start = text.index(signature)
    end = text.index('{', start) + 1
    depth = 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]

def compile_and_run(source, name):
    out = ROOT / 'Build/PerformancePortRegression'
    out.mkdir(parents=True, exist_ok=True)
    (out / (name + '.cpp')).write_text(source, encoding='ascii')
    sdk = DEPENDENCY_ROOT / 'Build/deps/Microsoft Visual C++ Toolkit 2003'
    env = dict(os.environ)
    env['PATH'] = str(sdk / 'bin') + os.pathsep + env['PATH']
    subprocess.run([str(sdk / 'bin/cl.exe'), '/nologo', '/O2', '/MD', '/EHsc', '/Zc:forScope',
                    '/I' + str(sdk / 'include'), '/Fe' + name + '.exe', name + '.cpp',
                    '/link', '/LIBPATH:' + str(sdk / 'lib')], cwd=out, env=env, check=True)
    subprocess.run([str(out / (name + '.exe'))], cwd=out, env=env, check=True)
