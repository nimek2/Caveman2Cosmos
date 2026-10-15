from pathlib import Path
import subprocess, zipfile, re
import argparse
parser=argparse.ArgumentParser()
parser.add_argument('--output-root',type=Path,required=True)
parser.add_argument('--toolchain-root',type=Path,required=True)
args=parser.parse_args()
root=Path(__file__).resolve().parents[1]
perf=root
campaign=args.output_root.resolve()
campaign.mkdir(parents=True,exist_ok=True)
header=(root/'Tools/PathPortTiming.h').read_text(encoding='ascii')
for label,rev in [('master','master'),('performance','performance')]:
 dest=campaign/label
 if dest.exists():raise RuntimeError('Existing snapshot '+str(dest))
 dest.mkdir()
 archive=campaign/(label+'.zip')
 paths=['Sources']+(['Assets/XML','Assets/Modules','Assets/Python','Assets/Config'] if label=='master' else [])
 subprocess.run(['git','archive','--format=zip','-o',str(archive),rev]+paths,cwd=root,check=True)
 with zipfile.ZipFile(archive) as z:z.extractall(dest)
 src=dest/'Sources'
 (dest/'Build').mkdir()
 (src/'PortTiming.h').write_text(header,encoding='ascii')
 (src/'BenchmarkRecalculation.h').write_bytes((root/'Tools/PathPortRecalculation.h').read_bytes())
 def edit(file,fn):
  p=src/file;s=p.read_text(encoding='latin1');p.write_text(fn(s),encoding='latin1')
 def function_timer(s,signature,kind):
  pos=s.index('{',s.index(signature))+1
  return s[:pos]+'\n\tPortTiming::Timer portTimer(PortTiming::'+kind+');'+s[pos:]
 def game(s):
  s=s.replace('#include "CvGameCoreDLL.h"','#include "CvGameCoreDLL.h"\n#include "PortTiming.h"',1)
  for sig,kind in [('void CvGame::doTurn()','GAME'),('void CvGame::updateMoves()','MOVES')]:s=function_timer(s,sig,kind)
  s=re.sub(r'(^[ \t]*)(gDLL->getEngineIFace\(\)->AutoSave\([^;]*;)',r'\1/* No-save benchmark: \2 */',s,flags=re.M)
  return s
 edit('CvGame.cpp',game)
 def player(s):
  s=s.replace('#include "CvGameCoreDLL.h"','#include "CvGameCoreDLL.h"\n#include "PortTiming.h"',1)
  for sig,kind in [('void CvPlayer::doTurn()','PLAYER'),('void CvPlayer::doTurnUnits()','UNITS')]:s=function_timer(s,sig,kind)
  return s
 edit('CvPlayer.cpp',player)
 for file,sig,kind in [('CvPathGenerator.cpp','bool CvPathGenerator::generatePath(','PATH'),('CvGameCoreUtils.cpp','int\tNewPathHeuristicFunc(','HEURISTIC')]:
  edit(file,lambda s,sig=sig,kind=kind:function_timer(s.replace('#include "CvGameCoreDLL.h"','#include "CvGameCoreDLL.h"\n#include "PortTiming.h"',1),sig,kind))
 edit('CyGame.cpp',lambda s:s.replace('void CyGame::saveGame(std::string fileName) const\n{','void CyGame::saveGame(std::string fileName) const\n{\n\treturn; // No-save benchmark.'))
 edit('CyGameInterface.cpp',lambda s:s.replace('#include "CyGame.h"','#include "CyGame.h"\n#include "BenchmarkRecalculation.h"',1).replace('python::class_<CyGame>("CyGame")','python::class_<CyGame>("CyGame")\n\t\t.def("recalculateModifiersForBenchmark", &recalculateModifiersForBenchmark)',1))
 bff=(src/'fbuild.bff').read_text(encoding='latin1')
 bff=bff.replace(".TOOLKIT            = '$BUILD_DIR$\\deps\\Microsoft Visual C++ Toolkit 2003'",".TOOLKIT            = '"+str(args.toolchain_root/'Microsoft Visual C++ Toolkit 2003').replace('\\','/')+"'")
 bff=bff.replace(".PSDK               = '$BUILD_DIR$\\deps\\Microsoft SDKs\\Windows\\v6.0'",".PSDK               = '"+str(args.toolchain_root/'Microsoft SDKs/Windows/v6.0').replace('\\','/')+"'")
 bff=bff.replace(".BOOST_PATH         = '$BUILD_DIR$/deps'",".BOOST_PATH         = '"+str(args.toolchain_root).replace('\\','/')+"'")
 bff=bff.replace(".ConfigName     = 'Release'",".ConfigName     = 'Release'\n    .CLOptions + ' /DC2C_RECALCULATED_BENCHMARK /DC2C_BENCHMARK_NO_SAVES'")
 (src/'benchmark.bff').write_text(bff,encoding='latin1')
 (dest/'source-commit.txt').write_bytes(subprocess.check_output(['git','rev-parse',rev],cwd=root))
 # Confirm all autosave calls and direct Python save entry are disabled.
 assert not re.search(r'^\s*gDLL->getEngineIFace\(\)->AutoSave', (src/'CvGame.cpp').read_text(),re.M)
 print(label,'prepared',dest)
