"""Build committed sources; force the missing game definition for the property unity."""
from pathlib import Path
import json, subprocess, sys
L=Path(__file__).resolve().parent
S=L/'source'
sys.path.insert(0,str(S/'Tools/Clang'))
import Build
original_run=subprocess.run
adjustments=[]
def release_run(command,*args,**kwargs):
    if isinstance(command,list) and Path(str(command[0])).name.lower()=='clang-cl.exe':
        for i,arg in enumerate(command):
            unit=Path(str(arg))
            if unit.suffix=='.cpp' and unit.is_file() and 'CvPropertySource.cpp' in unit.read_text(errors='replace'):
                flag='/FI'+str(S/'Sources/CvGameAI.h')
                command.insert(i,flag)
                adjustments.append(dict(unit=str(unit),extraCompilerOption=flag,reason='CvPropertySource requires complete CvGameAI; source content unchanged'))
                break
    return original_run(command,*args,**kwargs)
subprocess.run=release_run
Build.main()
out=Path(sys.argv[sys.argv.index('--output')+1])
manifest=json.loads((out/'build.json').read_text())
manifest['releaseBuildAdjustments']=adjustments
(out/'build.json').write_text(json.dumps(manifest,indent=2))
