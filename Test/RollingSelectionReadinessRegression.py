"""Actual selection preparation must finish one cold surface before native unit use."""
from NativeRegression import ROOT,function,compile_and_run
source=(ROOT/'Sources/CvViewport.cpp').read_text()
selection=function((ROOT/'Sources/CvGame.cpp').read_text(),'void CvGame::selectUnit(')
assert selection.index('prepareUnitSelection') < selection.index('clearSelectedCities')
code=r'''
#include <cassert>
#include <cstdio>
#include <vector>
#define foreach_(decl,range) for(decl : range)
namespace ECvPlotGraphics{enum{UNIT=16};}
const int ROLLING_TERRAIN=64;
bool progressive=true;bool progressiveRollingTerrain(){return progressive;}
struct CvPlot {int x=0,y=0,requests=0,shows=0;int* work=NULL;
 int getX(){return x;}int getY(){return y;}
 void setRequireGraphicsVisible(int mask,bool visible,bool apply){assert(mask==16&&visible&&!apply);++requests;}
 void showRequiredGraphics(bool art){assert(art&&!(work[x]&64));++shows;}
};
struct CvUnit;struct Group{std::vector<CvUnit*> members;std::vector<CvUnit*>&units(){return members;}};
struct CvUnit {CvPlot* location=NULL;Group* group=NULL;int reloads=0,setups=0;bool dead=false;
 CvPlot* plot(){return location;}bool isDead(){return dead;}Group* getGroup(){return group;}
 void reloadEntity(bool force,bool keep){assert(force&&keep&&!(location->work[location->x]&64));++reloads;}
 void setupGraphical(){assert(!(location->work[location->x]&64));++setups;}
};
struct Map{CvPlot plots[4];CvPlot* plot(int x,int){return x>=0&&x<4?plots+x:NULL;}};
struct CvViewport {
 Map* m_pMap;bool m_rollingXInProgress=false,rolling=true;int m_rollingPlotWork[4]={},m_rollingTerrainPending=0,builds=0,queued=0;bool deep=false;
 bool usesRollingX(){return rolling;}bool isInViewport(int x,int){return x>=0&&x<3;}
 int getViewportXFromMapX(int x){return x;}int getViewportYFromMapY(int y){return y;}int plotNum(int x,int){return x;}
 void bringIntoView(int,int,CvUnit*){++queued;}
 void restoreRollingUnrevealedTerrain(CvPlot&p){if(deep){deep=false;m_rollingPlotWork[p.x]|=64;++m_rollingTerrainPending;}}
 void finishRollingTerrain(CvPlot&p,int x,int y,int&,int&){assert(m_rollingXInProgress&&x==p.x&&y==0&&(m_rollingPlotWork[x]&64));m_rollingPlotWork[x]&=~64;--m_rollingTerrainPending;++builds;}
 bool prepareUnitSelection(CvUnit&);
};
'''
code+='\n'+function(source,'bool CvViewport::prepareUnitSelection(')
code+=r'''
int main(){
 Map map;CvViewport view;view.m_pMap=&map;
 for(int i=0;i<4;++i){map.plots[i].x=i;map.plots[i].work=view.m_rollingPlotWork;}
 Group group;CvUnit a,b;a.group=b.group=&group;a.location=b.location=&map.plots[0];group.members={&a,&b};
 view.m_rollingPlotWork[0]=view.m_rollingPlotWork[1]=64;view.m_rollingTerrainPending=2;
 assert(view.prepareUnitSelection(a));assert(view.builds==1&&view.m_rollingTerrainPending==1);
 assert(!(view.m_rollingPlotWork[0]&64)&&(view.m_rollingPlotWork[1]&64));
 assert(a.reloads==1&&b.reloads==1&&a.setups==1&&b.setups==1&&map.plots[0].shows==1);
 view.m_rollingXInProgress=true;assert(!view.prepareUnitSelection(a));assert(a.reloads==1);
 view.m_rollingXInProgress=false;a.location=&map.plots[3];assert(!view.prepareUnitSelection(a));assert(view.queued==1&&a.reloads==1);
 a.location=&map.plots[0];a.dead=true;assert(!view.prepareUnitSelection(a));a.dead=false;
 progressive=false;assert(view.prepareUnitSelection(a)&&a.reloads==1);progressive=true;
 view.deep=true;assert(view.prepareUnitSelection(a));assert(view.builds==2&&a.reloads==2&&b.setups==2);
 assert(view.m_rollingTerrainPending==1&&(view.m_rollingPlotWork[1]&64));
 puts("PASS actual unit selection readiness: one cold surface before group models, other slots remain queued/black, busy reentry rejected, outside viewport deferred, dead-unit and legacy-mode guards");
}
'''
compile_and_run(code,'RollingSelectionReadiness')
