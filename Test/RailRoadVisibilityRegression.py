"""Real revealed-road accessors: no hidden-road knowledge; allocate only for rails."""
from NativeRegression import ROOT, function, compile_and_run

text = (ROOT/'Sources/CvPlot.cpp').read_text(encoding='utf-8', errors='replace')
native = r'''
#include <cassert>
#include <cstdio>
typedef int RouteTypes;typedef int TeamTypes;
enum{NO_ROUTE=-1,NO_TEAM=-1,MAX_TEAMS=8};
#define PROFILE_EXTRA_FUNC()
#define FASSERT_BOUNDS(a,b,c) assert(c>=a&&c<b)
namespace RailRoadRevolution {bool enabled(){return true;}}
struct RouteInfo{int r;RouteInfo(int x):r(x){}bool isRailInfrastructure()const{return r>=6;}};
struct Game{bool isDebugMode()const{return false;}int getActiveTeam()const{return 0;}};
struct Globals{Game game;Game& getGame(){return game;}RouteInfo getRouteInfo(int r)const{assert(r>=0);return RouteInfo(r);}}GC;
struct CvPlot {
 short* m_aeRevealedRouteType;short* m_aeRevealedRoadRouteType;int top,road;unsigned visible;
 CvPlot():m_aeRevealedRouteType(0),m_aeRevealedRoadRouteType(0),top(-1),road(-1),visible(1){}
 ~CvPlot(){delete[]m_aeRevealedRouteType;delete[]m_aeRevealedRoadRouteType;}
 bool isVisible(int t,bool)const{return (visible&(1<<t))!=0;}int getRoadRouteType()const{return road;}int getRouteType()const{return top;}
 void updateSymbols(){}void updateRouteSymbol(bool,bool){}
 RouteTypes getRevealedRouteType(TeamTypes,bool=false)const;RouteTypes getRevealedRoadRouteType(TeamTypes,bool=false)const;
 void setRevealedRouteType(TeamTypes,RouteTypes);
};
'''
for sig in ['RouteTypes CvPlot::getRevealedRouteType(', 'RouteTypes CvPlot::getRevealedRoadRouteType(',
            'void CvPlot::setRevealedRouteType(']:
    native += function(text, sig)
native += r'''
int main(){
 for(int n=0;n<20000;++n){CvPlot p;p.setRevealedRouteType(0,NO_ROUTE);assert(!p.m_aeRevealedRoadRouteType);p.top=p.road=4;p.setRevealedRouteType(0,4);assert(p.getRevealedRoadRouteType(0)==4);assert(!p.m_aeRevealedRoadRouteType);}
 CvPlot p;p.top=6;p.road=4;p.setRevealedRouteType(0,6);assert(p.getRevealedRoadRouteType(0)==4);
 p.visible=0;p.road=5;p.setRevealedRouteType(1,6);assert(p.getRevealedRoadRouteType(1)==NO_ROUTE);assert(p.getRevealedRoadRouteType(0)==4);
 p.visible=1;p.setRevealedRouteType(0,6);assert(p.getRevealedRoadRouteType(0)==5);
 p.top=p.road=3;p.setRevealedRouteType(0,3);assert(p.getRevealedRoadRouteType(0)==3);
 p.top=p.road=-1;p.setRevealedRouteType(0,-1);assert(p.getRevealedRoadRouteType(0)==-1);
 std::puts("PASS: 20000 ordinary plots allocate no extra team array; actual rail observation, hidden changes and clearing preserve knowledge");
}
'''
compile_and_run(native, 'RailRoadVisibilityRegression')
