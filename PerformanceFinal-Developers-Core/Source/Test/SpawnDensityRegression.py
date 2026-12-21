import subprocess
from NativeRegression import ROOT,function,compile_and_run
old=subprocess.check_output(['git','show','b64f9ad96013cc3900d16a88c1116a95566924dc:Sources/CvGame.cpp'],cwd=ROOT).decode('utf-8');new=(ROOT/'Sources/CvGame.cpp').read_text(encoding='utf-8');plots=(ROOT/'Sources/CvPlot.cpp').read_text(encoding='utf-8');utils=(ROOT/'Sources/CvGameCoreUtils.cpp').read_text(encoding='utf-8')
signature='foreach_(const CvPlot* pLoopPlot, pPlot->rect(LocalRange, LocalRange))'
fixture=r'''
#include <vector>
#include <cassert>
#include <cstdio>
#define PROFILE_FUNC()
#define FASSERT_NOT_NEGATIVE(x) assert(x>=0)
#define foreach_(decl,vec) for(size_t ix=0,fb=0;ix<(vec).size()&&!fb;++ix) for(bool once=true;once;once=false) for(decl=(vec)[ix];once&&(fb=1);once=false,fb=0)
typedef int PlayerTypes;typedef int TeamTypes;enum {NO_PLAYER=-1,NO_TEAM=-1};
static long unitReads=0;struct CvUnit {int owner,type;bool dead;bool isDead()const{++unitReads;return dead;}int getOwner()const{return owner;}int getTeam()const{return owner;}int getUnitType()const{return type;}};
typedef bool (*ConstPlotUnitFunc)(const CvUnit*,int,int,const CvUnit*);
struct CvArea{} areas[4];
struct CvPlot {int region;std::vector<CvUnit*> values;std::vector<const CvPlot*> neighbors;
 const CvArea* area()const{return &areas[region];}const std::vector<CvUnit*>& units()const{return values;}const void* headUnitNode()const{return values.empty()?NULL:this;}
 std::vector<const CvPlot*> rect(int,int)const{return neighbors;}
 int plotCount(ConstPlotUnitFunc,int=-1,int=-1,const CvUnit* =NULL,int=NO_PLAYER,int=NO_TEAM,ConstPlotUnitFunc=NULL,int=-1,int=-1,int=0)const;
};
'''
fixture+=function(utils,'bool PUF_isUnitType(')+'\n'+function(utils,'bool PUF_isPlayer(')+'\n'+function(plots,'int CvPlot::plotCount(')+'\n'
for text,name in [(old,'legacy'),(new,'updated')]:
 fixture+='void '+name+'(const CvPlot* pPlot,const CvArea* pArea,int eUnit,int ePlayer,int& localAreaSize,int& localUnitTypeCount,int& localPlayerUnitCount){const int LocalRange=3;'+function(text,signature)+'}\n'
a=old.index('if (localUnitTypeCount == 0');b=old.index('{',a)
fixture+='bool allow(int localAreaSize,int localUnitTypeCount,int localPlayerUnitCount,int iMaxLocalDensity){const int TotalLocalArea=49;'+old[a:b]+'return true;return false;}\n'
fixture+=r'''
static unsigned state=733;int rnd(int n){state=1664525U*state+1013904223U;return (state>>8)%n;}
int main(){long oldReads=0,newReads=0;CvUnit units[200];CvPlot cells[49];
 for(int trial=0;trial<40000;++trial){for(int i=0;i<200;++i){units[i].owner=rnd(6);units[i].type=rnd(10);units[i].dead=rnd(5)==0;}for(int i=0;i<49;++i){cells[i].region=rnd(4);cells[i].values.clear();for(int j=0,n=rnd(15);j<n;++j)cells[i].values.push_back(&units[rnd(200)]);}CvPlot center;for(int i=0,n=1+rnd(49);i<n;++i)center.neighbors.push_back(&cells[rnd(49)]);int region=rnd(4),type=rnd(10),player=rnd(6);int a=0,b=0,c=0,x=0,y=0,z=0;unitReads=0;legacy(&center,&areas[region],type,player,a,b,c);oldReads+=unitReads;unitReads=0;updated(&center,&areas[region],type,player,x,y,z);newReads+=unitReads;assert(a==x&&b==y&&c==z);for(int density=0;density<60;++density)assert(allow(a,b,c,density)==allow(x,y,z,density));}
 assert(newReads*2==oldReads);printf("PASS 40000 actual local-density scans and 2400000 threshold decisions: identical area/type/player counts, dead/foreign units, mixed stacks and wrapped duplicates; unit visits %ld -> %ld.\n",oldReads,newReads);
}
'''
compile_and_run(fixture,'spawn_density_single_pass')
