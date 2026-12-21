"""Execute the real city-site loop with controlled land/path/founding oracles."""
import subprocess
from NativeRegression import ROOT, function, compile_and_run
new=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
old=subprocess.check_output(['git','show','2232d8cf0:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
def sites(source):
    body=function(source,'void CvUnitAI::AI_settleMove(')
    return function(body,'for (int iI = 0; iI < GET_PLAYER(getOwner()).AI_getNumCitySites(); iI++)')
fixture=r'''
#include <cassert>
#include <cstdio>
#include <vector>
#include <algorithm>
#define NULL 0
#define GET_PLAYER(x) player
#define LOG_UNIT_BLOCK(level,code)
#define MISSIONAI_FOUND 1
#define MOVE_SAFE_TERRITORY 2
#define MISSION_MOVE_TO 3
#define MISSION_SKIP 4
#define MISSION_FOUND 5
int gUnitLogLevel=0;
void logBBAI(const char*,...){}
void SendLog(const char*,int){}
struct CvWString{static int format(const wchar_t*,...){return 0;}};
struct CvPlot{int region,value;bool path;int getArea(){return region;}int getFoundValue(int){return value;}
 int getX(){return 3;}int getY(){return 4;}};
struct Group{int getStrength(){return 20;}bool canDefend(){return true;}
 CvPlot* AI_getMissionAIPlot(){return NULL;}int AI_getMissionAIType(){return -1;}
 void pushMission(int,int=-1,int=-1,int=0,bool=false,bool=false,int=-1,CvPlot* =NULL){assert(false);}};
struct Player{std::vector<CvPlot*>sites;int AI_getNumCitySites(){return sites.size();}
 CvPlot*AI_getCitySite(int i){return sites[i];}const wchar_t*getCivilizationDescription(int){return L"test";}}player;
struct CvUnitAI{bool fight,allTerrain;int paths;Group group;CvPlot origin;
 int getX(){return 6;}int getY(){return 4;}
 int getOwner(){return 0;}int getArea(){return origin.region;}bool canMoveAllTerrain(){return allTerrain;}
 bool canDefend(){return fight;}Group*getGroup(){return &group;}CvPlot*plot(){return &origin;}
 bool generatePath(CvPlot*p,int,bool){++paths;return p->path;}
 bool canFound(CvPlot*){return false;}int getID(){return 8195;}int AI_minSettlerDefense(){return 1;}
 CvPlot*getPathEndTurnPlot(){return NULL;}
 void legacy(int&,int&);void fixed(int&,int&);
};
'''
for source,name in [(old,'legacy'),(new,'fixed')]:
    fixture+='void CvUnitAI::'+name+'(int& iAreaBestFoundValue,int& iOtherBestFoundValue){CvPlot* pEndTurnPlot=NULL;'+sites(source)+'}\n'
fixture+=r'''
int main(){int cases=0;
 for(int bits=0;bits<16;++bits){CvPlot site;site.region=(bits&1)?1:0;site.path=(bits&2)!=0;site.value=5000;
  player.sites.clear();player.sites.push_back(&site);CvUnitAI u;u.origin.region=0;u.fight=(bits&4)!=0;u.allTerrain=(bits&8)!=0;u.paths=0;
  int la=0,lo=0,fa=0,fo=0;u.legacy(la,lo);int oldPaths=u.paths;u.paths=0;u.fixed(fa,fo);
  bool local=(!site.region||u.allTerrain)&&site.path;
  bool overseas=!u.allTerrain&&site.region!=0;
  assert(fa==(local?5000:0));assert(fo==(!local&&(overseas||u.fight)?5000:0));
  assert(oldPaths==u.paths); // No additional path search.
  if(!local&&overseas&&!u.fight){assert(lo==0&&fo==5000);}else assert(la==fa&&lo==fo);
  ++cases;
 }
 // A visible reachable local site still beats a weaker overseas site; the
 // existing ratio/ship/escort legality checks downstream remain authoritative.
 CvPlot a={0,6000,true},b={1,5000,false};player.sites.clear();player.sites.push_back(&a);player.sites.push_back(&b);
 CvUnitAI u;u.origin.region=0;u.fight=u.allTerrain=false;u.paths=0;int local=0,remote=0;u.fixed(local,remote);
 assert(local==6000&&remote==5000&&!(remote*100>local*110));
 printf("PASS %d actual old/new site loops: noncombat overseas settlers, local danger/path rejection, all-terrain units, combat settlers, local preference; unchanged path-call count\n",cases);
}
'''
compile_and_run(fixture,'settler_overseas_site')
