"""Compile extracted production frontier methods and compare the former scan.

Default: exact regression comparisons including Primitive Maps-style forgetting.
Optional --input PATH: time 1000 turns x 50 teams, with 100 actual flag changes
per turn in the event case. --fifty-active replicates Snofru team 0..2 knowledge
across 50 teams, explicitly a synthetic stress case. No game is launched.
"""
from pathlib import Path
import argparse,os,subprocess
ROOT=Path(__file__).resolve().parents[1]
def function(text,signature):
    start=text.index(signature);end=text.index('{',start)+1;depth=1
    while depth:depth+=(text[end]=='{')-(text[end]=='}');end+=1
    return text[start:end]
def fixture(source):
    current=(source/'CvMap.cpp').read_text(encoding='utf-8')
    plot=(source/'CvPlot.cpp').read_text(encoding='utf-8')
    game=(source/'CvGame.cpp').read_text(encoding='utf-8')
    body=function(plot,'void CvPlot::setRevealed(')
    if 'm_abRevealed[eTeam] = bNewValue;' in body:
        write=body.index('m_abRevealed[eTeam] = bNewValue;')
    else:
        write=max(body.index('m_revealedTeams |= bit;'),body.index('m_revealedTeams &= ~bit;'))
    hook=body.index('CvMap::AI_noteRevealedPlotChanged(*this, eTeam);')
    assert write<hook<body.index('if (area())')
    assert 'if (isRevealed(eTeam, false) != bNewValue)' in body
    assert 'setRevealed(team, false, false, NO_TEAM, false,false)' in function(plot,'void CvPlot::updateFog(')
    uninit=function(current,'void CvMap::uninit()')
    assert uninit.index('searchIndices->erase(this)')<uninit.index('SAFE_DELETE_ARRAY(m_pMapPlots)')
    init=function(game,'void CvGame::onFinalInitialized(')
    assert init.index('m_bFinalInitialized = true')<init.index('AI_rebuildExplorationFrontiers()')<init.index('doPreTurn0()')
    old=subprocess.check_output(['git','-C',str(source.parent),'show','d59ad07c2bc47a06d288d5e9d984587e5ce62b64:Sources/CvMap.cpp']).decode('utf-8').replace('\r\n','\n')
    old=function(old,'const std::vector<int>& CvMap::AI_explorationFrontier(')
    old=old.replace('CvMap::AI_explorationFrontier','CvMap::oldFrontier').replace('mapSearchIndex(this).frontiers[team]','oldIndices[this].frontiers[team]')
    extracted=function(current,'MapSearchIndex& mapSearchIndex(')+'\n'
    extracted+=function(current,'struct ExplorationFrontierPredicate')+';\n'
    for signature in ('void CvMap::AI_rebuildExplorationFrontiers()',
                      'const std::vector<int>& CvMap::AI_explorationFrontier(',
                      'void CvMap::AI_noteRevealedPlotChanged('):extracted+=function(current,signature)+'\n'
    extracted+=function(plot,'bool CvPlot::isRevealed(')+'\n'+old
    text=(Path(__file__).with_name('ExplorationFrontierCacheFixture.cpp')).read_text(encoding='utf-8')
    return text.replace('// EXTRACTED_PRODUCTION_FUNCTIONS',extracted)
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-directory',type=Path,default=ROOT/'Build/NativeAIRegression/ExplorationFrontier')
    parser.add_argument('--input',type=Path)
    parser.add_argument('--fifty-active',action='store_true')
    parser.add_argument('--diagnostic',action='store_true')
    args=parser.parse_args()
    common=Path(subprocess.check_output(['git','-C',str(ROOT),'rev-parse','--git-common-dir'],text=True).strip())
    if not common.is_absolute():common=ROOT/common
    deps=common.resolve().parent/'Build/deps';sdk=deps/'Microsoft Visual C++ Toolkit 2003';win=deps/'Microsoft SDKs/Windows/v6.0'
    out=args.output_directory.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'frontier.cpp').write_text(fixture(ROOT/'Sources'),encoding='ascii')
    env=dict(os.environ);env['PATH']=str(sdk/'bin')+os.pathsep+env['PATH']
    command=[str(sdk/'bin/cl.exe'),'/nologo','/O2','/MD','/EHsc','/Zc:forScope','/I'+str(sdk/'include'),'/I'+str(win/'Include'),'/I'+str(ROOT/'Sources'),'/Fefrontier.exe','frontier.cpp']
    if args.diagnostic:command.append('/DC2C_VERIFY_EXPLORATION_FRONTIER')
    if args.input:command.append('/DFRONTIER_BENCHMARK')
    command+=['/link','kernel32.lib','/LIBPATH:'+str(sdk/'lib'),'/LIBPATH:'+str(win/'Lib')]
    subprocess.run(command,cwd=out,env=env,check=True)
    run=[str(out/'frontier.exe')]
    if args.input:run.append(str(args.input.resolve()))
    if args.fifty_active:run.append('--fifty-active')
    subprocess.run(run,cwd=out,env=env,check=True)
if __name__=='__main__':main()
