// The Python reference sends the exact random draw bounds, values and effects.
#include <cassert>
#include <cstdio>
#include <vector>
using FeatureTypes=int;
using TerrainTypes=int;
using ImprovementTypes=int;
enum { NO_FEATURE=-1, NO_TEAM=-1 };

struct CvPlot {
    int feature, terrain, improvement, variety, mask;
    int getFeatureType()const{return feature;}
    int getTerrainType()const{return terrain;}
    int getImprovementType()const{return improvement;}
    int getFeatureVariety()const{return variety;}
    int getX()const{return 1;}
    int getY()const{return 1;}
    bool canHaveFeature(int f)const{return mask & (1<<f);}
    bool canHaveImprovement(int,int,bool)const{return mask&1;}
    void setFeatureType(int f,int v){feature=f;variety=v;if(f==-1)improvement=-1;}
    void setImprovementType(int v){improvement=v;}
} plots[9];

struct CvGame {
    int remaining=0;
    int getSorenRandNum(int limit,const char*) {
        int n, value;
        assert(remaining>0 && scanf("%d%d",&n,&value)==2 && limit==n);
        --remaining;
        return value;
    }
    CvGame& getGame(){return *this;}
    CvGame& getMap(){return *this;}
    CvPlot* plot(int x,int y){return plots+x*3+y;}
} GC;
#include "WorldCycles.h"
int main() {
    WorldCycles::Woods woods={0,1,2,1,2,3,4,5,6};
    WorldCycles::Volcanoes volcanoes={7,8,1000,60,60,20,15,1};
    for(int i=0;i<9;++i)plots[i]={3,0,0,i%2,0};
    int f,t,mask,tests=0;
    while(scanf("%d%d%d%d",&f,&t,&mask,&GC.remaining)==4){
        int effect, finalFeature, variety, improvement;
        CvPlot& p=plots[4];
        p={f,t,2,0,mask};
        int action=f<7 ? int(woods.visit(p)) : int(volcanoes.action(f));
        assert(GC.remaining==0 && scanf("%d%d%d%d",&effect,&finalFeature,&variety,&improvement)==4);
        assert(effect==action && p.feature==finalFeature && p.variety==variety && p.improvement==improvement);
        ++tests;
    }
    assert(tests==30000);
    puts("PASS 30000 forest and volcano decisions, random bounds, draw order and effects");
}
