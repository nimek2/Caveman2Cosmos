"""Compare extracted AI_connectBonus against each branch's original scanner."""
from pathlib import Path
import argparse,os,subprocess
ROOT=Path(__file__).resolve().parents[1]
def function(text,signature):
    start=text.index(signature);end=text.index('{',start)+1;depth=1
    while depth:depth+=(text[end]=='{')-(text[end]=='}');end+=1
    return text[start:end]
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-directory',type=Path,default=ROOT/'Build/NativeAIRegression/WorkerConnectOwned')
    parser.add_argument('--input',type=Path)
    args=parser.parse_args()
    text=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='utf-8')
    current=function(text,'bool CvUnitAI::AI_connectBonus(')
    base='a05588f9af6b99e94da09b61c8d1d9349c5dd372' if 'hasAnyMapResource' in current else 'd59ad07c2bc47a06d288d5e9d984587e5ce62b64'
    original=subprocess.check_output(['git','-C',str(ROOT),'show',base+':Sources/CvUnitAI.cpp']).decode('utf-8').replace('\r\n','\n')
    original=function(original,'bool CvUnitAI::AI_connectBonus(')
    loop='''\t// Preserve the old descending-map order and all live task checks.
\tconst std::vector<int>& owned = GET_PLAYER(ePlayer).getOwnedPlotIndices();
\tfor (std::vector<int>::const_reverse_iterator it = owned.rbegin(); it != owned.rend(); ++it)'''
    restored=current.replace(loop,'\tfor (int iI = map.numPlots() - 1; iI > -1; iI--)').replace('map.plotByIndex(*it)','map.plotByIndex(iI)')
    assert restored==original,'Only candidate iteration may change'
    template=Path(__file__).with_name('WorkerConnectOwnedFixture.cpp').read_text(encoding='utf-8')
    fixture=template.replace('// EXTRACTED_CONNECTION_FUNCTIONS',current+'\n'+original.replace('CvUnitAI::AI_connectBonus','CvUnitAI::oldConnectBonus'))
    out=args.output_directory.resolve();out.mkdir(parents=True,exist_ok=True);(out/'connect.cpp').write_text(fixture,encoding='ascii')
    common=Path(subprocess.check_output(['git','-C',str(ROOT),'rev-parse','--git-common-dir'],text=True).strip())
    if not common.is_absolute():common=ROOT/common
    deps=common.resolve().parent/'Build/deps';sdk=deps/'Microsoft Visual C++ Toolkit 2003';win=deps/'Microsoft SDKs/Windows/v6.0'
    env=dict(os.environ);env['PATH']=str(sdk/'bin')+os.pathsep+env['PATH']
    subprocess.run([str(sdk/'bin/cl.exe'),'/nologo','/O2','/MD','/EHsc','/Zc:forScope','/I'+str(sdk/'include'),'/I'+str(win/'Include'),'/I'+str(ROOT/'Sources'),'/Feconnect.exe','connect.cpp','/link','kernel32.lib','/LIBPATH:'+str(sdk/'lib'),'/LIBPATH:'+str(win/'Lib')],cwd=out,env=env,check=True)
    command=[str(out/'connect.exe')]
    if args.input:command.append(str(args.input.resolve()))
    subprocess.run(command,cwd=out,env=env,check=True)
if __name__=='__main__':main()
