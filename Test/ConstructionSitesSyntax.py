"""VC71 syntax-only checks in this worktree. No DLL, linker or shared build outputs."""
from pathlib import Path
import os
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
common=Path(subprocess.check_output(['git','rev-parse','--git-common-dir'],cwd=ROOT,text=True).strip())
if not common.is_absolute():common=ROOT/common
DEPS=common.resolve().parent/'Build/deps'
OUT=ROOT/'Build/ConstructionSiteTests'
OUT.mkdir(parents=True,exist_ok=True)
TOOLKIT=DEPS/'Microsoft Visual C++ Toolkit 2003'
ENV=dict(os.environ)
ENV['PATH']=str(TOOLKIT/'bin')+os.pathsep+ENV['PATH']
FLAGS=['/nologo','/MD','/EHsc','/GR','/DWIN32','/D_WINDOWS','/DXERCES_STATIC_LIBRARY',
       '/D_MOD_SENTRY','/D_MOD_FRACTRADE','/D_MOD_GOVWORKERS','/DLOG_AI','/Zm200']
for path in (ROOT/'Sources',ROOT/'Sources/include',TOOLKIT/'include',DEPS/'Microsoft SDKs/Windows/v6.0/Include',
             DEPS/'Microsoft SDKs/Windows/v6.0/Include/mfc',DEPS/'Boost-1.55.0/include',DEPS/'Boost-1.32.0/include',DEPS/'Python24/include'):
    FLAGS.append('/I'+str(path))
if not (ROOT/'Sources/include').exists():
    # This worktree intentionally omits vendor headers via sparse checkout.
    # Verify the shared headers are the exact same tracked vendor revision.
    expected=subprocess.check_output(['git','rev-parse','HEAD:Sources/include'],cwd=ROOT,text=True).strip()
    shared=common.resolve().parent
    actual=subprocess.check_output(['git','rev-parse','HEAD:Sources/include'],cwd=shared,text=True).strip()
    assert expected==actual,'Shared vendor headers differ from this branch'
    FLAGS.append('/I'+str(shared/'Sources/include'))


def run(args, label):
    result=subprocess.run([str(TOOLKIT/'bin/cl.exe')]+FLAGS+args,cwd=ROOT,env=ENV,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    (OUT/(label+'.log')).write_text(result.stdout,encoding='utf-8')
    if result.returncode:
        print(result.stdout[-18000:],flush=True)
        raise SystemExit(result.returncode)
    print('PASS '+label,flush=True)


if __name__=='__main__':
    # Shared dependencies are read only. The optional private PCH only saves
    # repeated header parsing and is never installed or used by another agent.
    pch=OUT/'ConstructionSites.pch'
    header=OUT/'ConstructionSitesPch.cpp'
    header.write_text('#include "CvGameCoreDLL.h"\n',encoding='ascii')
    if '--reuse-pch' not in sys.argv:
        run(['/c','/YcCvGameCoreDLL.h','/Fp'+str(pch),'/Fo'+str(OUT/'ConstructionSitesPch.obj'),str(header)],'private-header-check')
    files=[arg for arg in sys.argv[1:] if not arg.startswith('--')]
    if not files:
        files=['CvConstructionSites.cpp','CvSuperCottages.cpp','CvCity.cpp','CvPlot.cpp','CvCityAI.cpp',
               'CvGameTextMgr.cpp','CvImprovementInfo.cpp','CvBuildingInfo.cpp','CyPlot.cpp','CyCity.cpp',
               'CvPythonPlotLoader.cpp','CvPythonCityLoader.cpp','CvGame.cpp','CvPlotAdditionalImprovements.cpp',
               'CvDLLWidgetData.cpp','CvUnitAI.cpp']
    for file in files:
        # Match FastBuild's unity prelude. VC71 /Yu otherwise discards headers
        # (e.g. TradeLogging.h) placed before CvGameCoreDLL.h in native sources.
        unit=OUT/(file.replace('.cpp','')+'-syntax.cpp')
        prelude='#include "CvGameCoreDLL.h"\n'
        if file=='CvPlayerAI.cpp':
            # Native unity builds supply this existing dependency through an
            # earlier translation unit; the standalone check supplies it here.
            prelude+='#include "CvHeritageInfo.h"\n'
        unit.write_text(prelude+'#include "'+file+'"\n',encoding='ascii')
        run(['/Zs','/YuCvGameCoreDLL.h','/Fp'+str(pch),str(unit)],file)
