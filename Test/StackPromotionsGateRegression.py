"""Actual scalar Aid gates and scope transitions; baseline retained by commit.

VC2003 /O2, normal compiler inlining, zero-result planning workload. This is
an isolated CPU microbenchmark, never a prediction of whole-turn savings.
"""
import contextlib,io,runpy,subprocess,sys,re,os,json,statistics
import NativeRegression as native
from NativeRegression import ROOT,function
BASE='3b2c54516'
out=ROOT/'Build/NativeAIRegression/aid_gate';out.mkdir(parents=True,exist_ok=True)
held=[];original=native.compile_and_run
try:
 native.compile_and_run=lambda code,name:held.append(code)
 with contextlib.redirect_stdout(io.StringIO()):runpy.run_path(str(ROOT/'Test/StackPromotionsFastAidRegression.py'))
finally:native.compile_and_run=original
fixture=held[0].split('int main(){setup();',1)[0]
current=(ROOT/'Sources/StackPromotions.cpp').read_text()
old=subprocess.check_output(['git','show',BASE+':Sources/StackPromotions.cpp'],cwd=ROOT,text=True)
from pathlib import Path
common=Path(subprocess.check_output(['git','rev-parse','--git-common-dir'],cwd=ROOT,text=True).strip())
if not common.is_absolute():common=ROOT/common
sdk=common.resolve().parent/'Build/deps/Microsoft Visual C++ Toolkit 2003'
env=dict(os.environ);env['PATH']=str(sdk/'bin')+os.pathsep+env['PATH']
main=r'''
#include <ctime>
#include <cassert>
#include <cstdio>
extern "C" int gateProbe(const void*,int);
extern "C" void* gatePrepare();
extern "C" void gateContracts();
int main(){gateContracts();void*u=gatePrepare();volatile unsigned checksum=0;
 clock_t start=clock();for(int i=0;i<240000000;++i)checksum+=gateProbe(u,i%3);
 double seconds=double(clock()-start)/CLOCKS_PER_SEC;
 assert(checksum==0);printf("GATE %.6f checksum=%u calls=240000000\n",seconds,unsigned(checksum));return 0;}
'''
tail=r'''
extern "C" int gateProbe(const void*p,int kind){const CvUnit&u=*(const CvUnit*)p;switch(kind){case 0:return value(u,ATTACK);case 1:return versus(u,0);default:return featureAttack(u,0);}}
extern "C" void* gatePrepare(){static CvUnit u;u=unit(AXE);static EvaluationScope planning(false);return &u;}
extern "C" void gateContracts(){setup();active.profiles.push_back(ruleProfiles[23]);
 for(int i=0;i<20000;++i){
  assert(detailed());
  {EvaluationScope a(false);assert(!detailed());
   {EvaluationScope nested(true);assert(!detailed());
    {MechanicsScope actual;assert(detailed());
     {EvaluationScope inner(false);assert(detailed());}
     assert(detailed());
    }assert(!detailed());
   }
   try{MechanicsScope actual;assert(detailed());throw 1;}catch(int){}
   assert(!detailed());
  }assert(detailed());
  {EvaluationScope a(true);assert(detailed());{EvaluationScope b(false);assert(!detailed());}assert(detailed());}
 }
 CvUnit receiver=unit(AXE),donor=unit(AXE);receiver.id=1;donor.id=2;
 home.occupants.clear();home.occupants.push_back(&receiver);home.occupants.push_back(&donor);++home.revision;
 Effects expected=calculate(active,receiver,home);
 assert(value(receiver,ATTACK)==expected.stats[ATTACK]);
 unsigned builds=active.unitBuilds,pools=active.poolBuilds;
 {EvaluationScope planning(false);for(int i=0;i<10000;++i){assert(gateProbe(&receiver,i%3)==0);}assert(active.unitBuilds==builds&&active.poolBuilds==pools);}
 assert(value(receiver,ATTACK)==expected.stats[ATTACK]);
 printf("PASS 20000 nested/exceptions scopes; identical exact result and zero cache builds during planning.\n");
}
'''
# Read the actual fixture's XML lookup rather than hardcoding a unit type.
ids={name:i for i,name in enumerate(sorted({n for p in (ROOT/'Assets/XML/Units').glob('*CIV4UnitInfos.xml')for n in re.findall(r'<Type>(UNIT_[^<]+)</Type>',p.read_text(encoding='utf-8-sig'))}))}
tail=tail.replace('AXE',str(ids['UNIT_STONE_AXEMAN']))
for label,text in [('before',old),('after',current)]:
 code=fixture
 for sig in ['EvaluationScope::EvaluationScope(', 'EvaluationScope::~EvaluationScope(', 'MechanicsScope::MechanicsScope(', 'MechanicsScope::~MechanicsScope(', 'bool detailed()', 'int value(', 'const Effects& effects(', 'int versus(', 'int featureAttack(']:
  actual=function(current,sig)
  assert actual in code,sig
  code=code.replace(actual,function(text,sig),1)
 (out/(label+'.cpp')).write_text(code+tail,encoding='ascii')
 (out/'driver.cpp').write_text(main,encoding='ascii')
 subprocess.run([str(sdk/'bin/cl.exe'),'/nologo','/O2','/MD','/EHsc','/Zc:forScope','/I'+str(sdk/'include'),'/I'+str(ROOT/'Sources'),'/Fe'+label+'.exe',label+'.cpp','driver.cpp','/link','/LIBPATH:'+str(sdk/'lib')],cwd=out,env=env,check=True)
values={'before':[],'after':[]}
for i in range(4):
 for label in (['before','after']if i%2==0 else['after','before']):
  output=subprocess.check_output([str(out/(label+'.exe'))],cwd=out,env=env,text=True)
  print(label,output.strip());values[label].append(float(re.search(r'GATE ([\d.]+)',output).group(1)))
result=dict(baseline=BASE,measurements=values,medians={k:statistics.median(v)for k,v in values.items()},calls=240000000)
(out/'results.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
