"""Compare production native diffusion/cache with original C++ and Python 2.4."""
from pathlib import Path
import json, os, subprocess, textwrap
import NativeRegression as nr

root = nr.ROOT
cpp = (root/'Sources/CvPlayer.cpp').read_text('latin1')
original = (root/'Test/TechDiffusionReference.inl').read_text('latin1')
reference = nr.function(original, 'int CvPlayer::calculateResearchModifier(').replace('calculateResearchModifier(', 'calculateResearchModifierReference(', 1)
start = cpp.index('namespace\n{\ntypedef TechDiffusion::ScoreSnapshot')
native = cpp[start:cpp.index('\nint CvPlayer::calculateBaseNetResearch', start)]
score_method = (root/'Assets/Python/CvGameUtils.py').read_text('latin1')
score_method = score_method[score_method.index('\tdef calculateScore('):score_method.index('\n\tdef doPillageGold(')]
python_code = '''
DATA = [0] * 14
class Context:
 def getPlayer(self, player): return self
 def getEstimateEndTurn(self): return DATA[13]
 def getInitPopulation(self): return 0
 def getInitLand(self): return 0
 def getInitTech(self): return 0
 def getInitWonders(self): return 0
 def getMaxPopulation(self): return DATA[4]
 def getMaxLand(self): return DATA[5]
 def getMaxTech(self): return DATA[6]
 def getMaxWonders(self): return DATA[7]
 def getPopScore(self): return DATA[0]
 def getLandScore(self): return DATA[1]
 def getTechScore(self): return DATA[2]
 def getWondersScore(self): return DATA[3]
GAME = GC = Context()
class Utils:
'''+score_method+'''
UTILS = Utils()
def referenceScore(values):
 global DATA
 DATA = values
 UTILS.fScoreFreeMod = values[12]
 UTILS.SCORE_POPULATION_FACTOR = values[8]
 UTILS.SCORE_LAND_FACTOR = values[9]
 UTILS.SCORE_TECH_FACTOR = values[10]
 UTILS.SCORE_WONDER_FACTOR = values[11]
 return UTILS.calculateScore((0, False, False))
'''
code = r'''
#include <cassert>
#include <Python.h>
#include <cstdio>
#include <cstdarg>
#include <algorithm>
#include <cstring>
#include <float.h>
#include "TechDiffusion.h"
#ifdef NDEBUG
#error This fixture must retain assertions
#endif
#undef assert
#define assert(expr) do {if(!(expr)){fputs("CHECK FAILED: " #expr "\n",stderr);exit(1);}} while(0)
#define PROFILE_EXTRA_FUNC()
#define FAssert(x) assert(x)
enum {MAX_PLAYERS=8, MAX_TEAMS=7, MAX_PC_PLAYERS=6, MAX_PC_TEAMS=6, NO_TECH=-1,
 GAMEOPTION_TECH_WIN_FOR_LOSING=0,GAMEOPTION_TECH_DIFFUSION=1,GAMEOPTION_TECH_NO_HANDICAPS_FOR_HUMANS=2};
typedef int PlayerTypes;typedef int TeamTypes;typedef int TechTypes;
struct CvPlayer {
 int id,team,m_iPopulationScore,m_iLandScore,tech,wonders;bool alive,human;
 int getID()const{return id;}int getTeam()const{return team;}bool isAlive()const{return alive;}bool isHumanPlayer()const{return human;}
 int getPopScore(bool check=true)const;int getLandScore(bool check=true)const;
 int getTechScore()const{return tech;}int getWondersScore()const{return std::max(0,wonders);}
 bool canTradeNetworkWith(int)const;int calculateScore(bool)const;
 const wchar_t* getCivilizationDescription()const{return L"fixture";}
 int calculateResearchModifier(int)const;int calculateResearchModifierReference(int)const;
};
struct CvTeam {
 int id,members,wfl;bool alive;bool met[MAX_TEAMS],vassal[MAX_TEAMS],borders[MAX_TEAMS],war[MAX_TEAMS],tech[4];
 int getID()const{return id;}int getNumMembers()const{return members;}bool isAlive()const{return alive;}
 bool isHasMet(int i)const{return met[i];}bool isVassal(int i)const{return vassal[i];}bool isOpenBorders(int i)const{return borders[i];}
 bool isAtWar(int i)const{return war[i];}bool isHasTech(int i)const{return tech[i];}int getWinForLosingResearchModifier()const{return wfl;}
 bool isAVassal()const;int getBestKnownTechScorePercent()const;
};
CvPlayer players[MAX_PLAYERS];CvTeam teams[MAX_TEAMS];bool network[MAX_PLAYERS][MAX_PLAYERS];
#define GET_PLAYER(i) players[i]
#define GET_TEAM(i) teams[i]
struct Game {
 bool options[3];int maximum[4],end;
 bool isOption(int i)const{return options[i];}int getMaxPopulation()const{return maximum[0];}int getMaxLand()const{return maximum[1];}
 int getMaxTech()const{return maximum[2];}int getMaxWonders()const{return maximum[3];}int getEstimateEndTurn()const{return end;}
};
struct Globals {
 Game game;int factor[4],free,known,threshold,welfare;float trade,norm,cap;
 Game& getGame(){return game;}int getSCORE_POPULATION_FACTOR()const{return factor[0];}int getSCORE_LAND_FACTOR()const{return factor[1];}
 int getSCORE_TECH_FACTOR()const{return factor[2];}int getSCORE_WONDER_FACTOR()const{return factor[3];}int getSCORE_FREE_PERCENT()const{return free;}
 int getTECH_DIFFUSION_KNOWN_TEAM_MODIFIER()const{return known;}int getTECH_DIFFUSION_WELFARE_THRESHOLD()const{return threshold;}
 int getTECH_DIFFUSION_WELFARE_MODIFIER()const{return welfare;}
 float getDefineFLOAT(const char* s)const{
  if(!strcmp(s,"TECH_DIFFUSION_TRADE_CONNECTED_BONUS"))return trade;
  if(!strcmp(s,"TECH_DIFFUSION_WELFARE_KNOWNEXP_NORM"))return norm;
  assert(!strcmp(s,"TECH_DIFFUSION_WELFARE_RATIO_CAP"));return cap;
 }
} GC;
namespace logging {void logMsg(const char*,const char*,...){}}
bool CvPlayer::canTradeNetworkWith(int other)const{return network[id][other];}
bool CvTeam::isAVassal()const{for(int i=0;i<MAX_PC_TEAMS;++i)if(i!=id&&teams[i].alive&&vassal[i])return true;return false;}
POP_SCORE
LAND_SCORE
TECH_PERCENT
PyObject* pythonScore;unsigned pythonComparisons=0;
int referenceScore(const TechDiffusion::ScoreInput& input){
 ++pythonComparisons;
 PyObject* values=PyTuple_New(14);
 for(int i=0;i<4;++i){PyTuple_SET_ITEM(values,i,PyInt_FromLong(input.raw[i]));PyTuple_SET_ITEM(values,i+4,PyInt_FromLong(input.maximum[i]));PyTuple_SET_ITEM(values,i+8,PyInt_FromLong(input.factor[i]));}
 PyTuple_SET_ITEM(values,12,PyFloat_FromDouble(input.freeFraction));PyTuple_SET_ITEM(values,13,PyInt_FromLong(input.endTurn));
 PyObject* result=PyObject_CallFunctionObjArgs(pythonScore,values,NULL);Py_DECREF(values);
 if(!result){PyErr_Print();abort();}int value=PyInt_AsLong(result);Py_DECREF(result);assert(!PyErr_Occurred());return value;
}
int CvPlayer::calculateScore(bool)const{
 if(!alive||!teams[team].members)return 0;
 TechDiffusion::ScoreInput input;
 input.raw[0]=getPopScore();input.raw[1]=getLandScore();input.raw[2]=tech;input.raw[3]=getWondersScore();
 for(int i=0;i<4;++i){input.maximum[i]=GC.game.maximum[i];input.factor[i]=GC.factor[i];}
 input.freeFraction=TechDiffusion::scoreSettings().freeFraction;input.control=TechDiffusion::scoreControlWord();input.endTurn=GC.game.end;return referenceScore(input);
}
REFERENCE
NATIVE
unsigned rng=91731;unsigned next(){rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;return rng;}
int main(){
 fputs("Starting embedded Python score checks\n",stdout);fflush(stdout);
 Py_NoSiteFlag=1;Py_Initialize();assert(!strncmp(Py_GetVersion(),"2.4",3));int initialized=PyRun_SimpleString(PYTHON_CODE);assert(initialized==0);
 pythonScore=PyDict_GetItemString(PyModule_GetDict(PyImport_AddModule("__main__")),"referenceScore");assert(pythonScore);
 const unsigned initialFp=_controlfp(0,0);
 for(int precision=0;precision<3;++precision){
 _controlfp(precision==0?_PC_53:precision==1?_PC_24:_PC_64,_MCW_PC);
 for(int n=0;n<100000;++n){
  TechDiffusion::ScoreInput input;for(int i=0;i<4;++i){input.maximum[i]=(n%13)?next()%1000001:0;input.raw[i]=next()%(std::max(1,input.maximum[i])*10);input.factor[i]=next()%10001;}
  input.freeFraction=TechDiffusion::scoreDivide(next()%101,100.0);input.control=TechDiffusion::scoreControlWord();input.endTurn=(n%17)?10000:0;
  const int expected=referenceScore(input);assert(TechDiffusion::score(input)==expected);
  if(n%100==0){
   const unsigned caller=_controlfp(0,0);_controlfp(precision==1?_PC_53:_PC_24,_MCW_PC);
   const unsigned short worker=TechDiffusion::scoreControlWord();
   assert(TechDiffusion::score(input)==expected);assert(TechDiffusion::scoreControlWord()==worker);
   _controlfp(caller,_MCW_PC);
  }
 }
 }
 _controlfp(initialFp,_MCW_PC);
 GC.factor[0]=5000;GC.factor[1]=2000;GC.factor[2]=2000;GC.factor[3]=1000;
 GC.free=10;GC.known=5;GC.threshold=95;GC.welfare=50;GC.trade=1.5f;GC.norm=3.5f;GC.cap=3.0f;GC.game.end=10000;
 for(int i=0;i<4;++i)GC.game.maximum[i]=10000+i*701;
 for(int i=0;i<3;++i)GC.game.options[i]=i<2;
 for(int i=0;i<MAX_TEAMS;++i){teams[i].id=i;teams[i].alive=true;teams[i].members=1;for(int j=0;j<MAX_TEAMS;++j)teams[i].met[j]=true;}
 for(int i=0;i<MAX_PLAYERS;++i){players[i].id=i;players[i].team=i%MAX_TEAMS;players[i].alive=true;players[i].human=i==0;players[i].m_iPopulationScore=43*i;players[i].m_iLandScore=71*i;players[i].tech=53*i;players[i].wonders=i;}
 int checks=0;
 for(int step=0;step<3000;++step){
  int p=next()%MAX_PLAYERS,t=next()%MAX_TEAMS,j=next()%MAX_TEAMS,k=next()%4;
  switch(step%22){
   case 0:players[p].m_iPopulationScore=next()%50000;break;
   case 1:players[p].m_iLandScore=next()%50000;break;
   case 2:players[p].tech=next()%50000;break;
   case 3:players[p].wonders=int(next()%20)-3;break;
   case 4:players[p].alive=!players[p].alive;break;
   case 5:players[p].team=t;break;
   case 6:teams[t].alive=!teams[t].alive;teams[0].alive=true;break;
   case 7:teams[t].members=next()%4;break;
   case 8:if(t!=j)teams[t].vassal[j]=!teams[t].vassal[j];break;
   case 9:teams[t].met[j]=!teams[t].met[j];break;
   case 10:teams[t].tech[k]=!teams[t].tech[k];break;
   case 11:teams[t].borders[j]=!teams[t].borders[j];break;
   case 12:teams[t].war[j]=!teams[t].war[j];break;
   case 13:network[p][next()%MAX_PLAYERS]=!network[p][j];break;
   case 14:GC.game.maximum[k]=next()%100001;break;
   case 15:GC.game.end=GC.game.end?0:10000;break;
   case 16:GC.free=next()%31;GC.factor[k]=next()%5001;break;
   case 17:GC.known=next()%31;GC.welfare=next()%101;break;
   case 18:GC.threshold=next()%101;GC.norm=0.5f+(next()%10);break;
   case 19:GC.trade=(next()%10)*0.25f;GC.cap=1.0f+(next()%4);break;
   case 20:teams[t].wfl=next()%121;break;
   case 21:GC.game.options[next()%3]=!GC.game.options[next()%3];break;
  }
  TechDiffusion::initializeScore(TechDiffusion::scoreDivide(GC.free,100.0),GC.factor[0],GC.factor[1],GC.factor[2],GC.factor[3]);
  if(step%97==1)TechDiffusion::scoreSettings().valid=false;
  for(int owner=0;owner<MAX_PLAYERS;++owner)for(int tech=-1;tech<4;++tech){
   const int expected=players[owner].calculateResearchModifierReference(tech);
   for(int repeat=0;repeat<2;++repeat){const int actual=players[owner].calculateResearchModifier(tech);
    if(actual!=expected){printf("MISMATCH step=%d owner=%d tech=%d native=%d python=%d\n",step,owner,tech,actual,expected);return 1;}++checks;
   }
  }
 }
 TechDiffusion::Input in={};in.contactWeight=3.5;in.teams=3;in.metTeams=3;in.techTeams=2;in.knownModifier=5;in.welfareThreshold=95;in.welfareModifier=50;in.techScorePercent=40;in.ourScore=10;in.bestScore=100;in.welfareContactNorm=3.5;in.ratioCap=3;
 TechDiffusion::ModifierCache cache;bool hit;int value=cache.get(0,in,hit);assert(!hit);assert(cache.get(0,in,hit)==value&&hit);
 in.bestScore=11;assert(cache.get(0,in,hit)==TechDiffusion::modifier(in)&&!hit);cache.get(1,in,hit);assert(!hit);
 typedef TechDiffusion::ScoreSnapshot<MAX_PLAYERS,MAX_TEAMS,MAX_PC_PLAYERS,MAX_PC_TEAMS> Snapshot;
 Snapshot snapshot;TechDiffusion::ScoreCache<Snapshot,MAX_PLAYERS> scores;
 assert(scores.update(snapshot));assert(!scores.update(snapshot));
 // Every source field must invalidate, including fields whose current values
 // happen to yield the same score. No hash-only or turn-only validation.
 for(int p=0;p<MAX_PLAYERS;++p)for(int field=0;field<6;++field){Snapshot changed=snapshot;changed.players[p][field]=1;assert(scores.update(changed));assert(!scores.update(changed));assert(scores.update(snapshot));}
 for(int t=0;t<MAX_TEAMS;++t){for(int field=0;field<2;++field){Snapshot changed=snapshot;changed.teams[t][field]=1;assert(scores.update(changed));assert(scores.update(snapshot));}
  for(int other=0;other<MAX_TEAMS;++other){Snapshot changed=snapshot;changed.vassals[t][other]=true;assert(scores.update(changed));assert(scores.update(snapshot));}}
 for(int field=0;field<4;++field){Snapshot changed=snapshot;changed.maximum[field]=1;assert(scores.update(changed));assert(scores.update(snapshot));changed=snapshot;changed.factor[field]=1;assert(scores.update(changed));assert(scores.update(snapshot));}
 Snapshot changed=snapshot;changed.freeFraction=0.1;assert(scores.update(changed));assert(scores.update(snapshot));changed=snapshot;changed.control=0x27f;assert(scores.update(changed));assert(scores.update(snapshot));changed=snapshot;changed.endTurn=1;assert(scores.update(changed));assert(scores.update(snapshot));
 assert(checks==240000);
 assert(pythonComparisons>=300000);
 FILE* proof=fopen("checks.bin","wb");assert(proof);assert(fwrite(&checks,sizeof(checks),1,proof)==1);assert(fwrite(&pythonComparisons,sizeof(pythonComparisons),1,proof)==1);fclose(proof);
 fputs("PASS actual Python 2.4 score: 300000 numeric cases across x87 PC24/PC53/PC64; original C++/Python vs native: 240000 modifier checks, same-state hits and all key fields, 22 mutation classes, NPCs, vassals, WFL and human exemptions\n",stdout);
 Py_Finalize();return 0;
}
'''
for key,value in {
    'POP_SCORE':nr.function(cpp,'int CvPlayer::getPopScore('),
    'LAND_SCORE':nr.function(cpp,'int CvPlayer::getLandScore('),
    'TECH_PERCENT':nr.function((root/'Sources/CvTeam.cpp').read_text('latin1'),'int CvTeam::getBestKnownTechScorePercent('),
    'REFERENCE':reference,'NATIVE':native,'PYTHON_CODE':json.dumps(python_code)
}.items(): code=code.replace(key,value)

sdk=nr.native_sdk();shared=sdk.parents[1];python=shared/'deps/Python24'
out=root/'Build/NativeAIRegression/tech-diffusion';out.mkdir(parents=True,exist_ok=True)
(out/'fixture.cpp').write_text(code,encoding='ascii')
compiler=shared/'PerformanceFinalClang23_2026-11-25/llvm/bin/clang-cl.exe'
assert 'clang version 23.' in subprocess.check_output([str(compiler),'--version'],text=True)
modern=shared/'OpenCiv4/deps/msvc/VC/Tools/MSVC/14.44.35207';windows=shared/'OpenCiv4/deps/msvc/Windows Kits/10';ver='10.0.26100.0'
includes=[modern/'include',windows/'Include'/ver/'ucrt',windows/'Include'/ver/'shared',windows/'Include'/ver/'um',python/'include',root/'Sources']
libs=[shared/'CrossCompilerDeterminism/msvc/lib/x86',windows/'Lib'/ver/'ucrt/x86',windows/'Lib'/ver/'um/x86',python/'libs']
cmd=[str(compiler),'--target=i686-pc-windows-msvc','/nologo','/W0','/O2','/MD','/EHsc','/std:c++14','/D_CRT_SECURE_NO_WARNINGS','/clang:-fuse-ld=lld','/clang:-fsanitize=undefined','/clang:-fsanitize-trap=all',*['/I'+str(p) for p in includes],'/Fefixture.exe','fixture.cpp','/link',*['/LIBPATH:'+str(p) for p in libs],'python24.lib']
with (out/'build.log').open('wb') as log:result=subprocess.run(cmd,cwd=out,stdout=log,stderr=subprocess.STDOUT)
if result.returncode:print((out/'build.log').read_text('latin1'));result.check_returncode()
env=dict(os.environ);env['PATH']=str(sdk/'bin')+os.pathsep+str(python/'libs')+os.pathsep+env['PATH']
result=subprocess.run([str(out/'fixture.exe')],cwd=out,env=env,capture_output=True,timeout=120)
(out/'result.log').write_bytes(result.stdout+result.stderr);print((result.stdout+result.stderr).decode('latin1'));result.check_returncode()
proof=(out/'checks.bin').read_bytes();assert int.from_bytes(proof[:4],'little')==240000
assert int.from_bytes(proof[4:],'little')>=300000
