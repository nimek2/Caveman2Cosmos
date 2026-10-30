"""Exercise the production movement key with owner hashes that cancel natively."""
from NativeRegression import ROOT, function, compile_and_run
text=(ROOT/'Sources/CvPlot.cpp').read_text()
body=function(text,'int CvPlot::movementCost(')
key=body[body.index('iResultKeyHash = pFromPlot->'):body.index('iResult = m_movementCostCache->get') if 'm_movementCostCache->get' in body else body.index('iResult = -1;')]
source=r'''
#include <cassert>
#include <cstdio>
#include "RailRoadRules.h"
typedef int PlayerTypes;enum{NO_PLAYER=-1};
struct Player{unsigned hash;unsigned getZobristValue()const{return hash;}}players[4];
#define GET_PLAYER(n) players[n]
bool option=true;namespace RailRoadRevolution{bool enabled(){return option;}}
struct Unit{int owner,team;int getOwner()const{return owner;}int getTeam()const{return team;}unsigned getMovementCharacteristicsHash()const{return 0x12345u;}};
struct Plot{int owner,team;int getOwner()const{return owner;}int getTeam()const{return team;}unsigned getMovementCharacteristicsHash()const{return 0x42688u;}unsigned key(const Unit*,const Plot*)const;};
unsigned Plot::key(const Unit* pUnit,const Plot* pFromPlot)const{int iResultKeyHash;
'''+key+r'''
return iResultKeyHash;}
int main(){
for(int i=0;i<4;++i)players[i].hash=0x374abb1u*(i+1);
Unit unit={0,0};Plot own={0,0},foreign={1,1},ally={2,0},neutral={-1,-1};
option=false;unsigned old=own.key(&unit,&own);assert(old==foreign.key(&unit,&foreign));
option=true;assert(own.key(&unit,&own)!=foreign.key(&unit,&foreign));
assert(foreign.key(&unit,&foreign)==old);assert(own.key(&unit,&own)==RailRoadRules::movementCacheKey(old,true));
// A cached own-rail cost must not satisfy an identical foreign-rail query.
unsigned cacheKey=own.key(&unit,&own);assert(cacheKey!=foreign.key(&unit,&foreign));
assert(ally.key(&unit,&ally)==cacheKey);
assert(neutral.key(&unit,&neutral)!=cacheKey);
unit.team=1;assert(foreign.key(&unit,&foreign)==cacheKey);assert(own.key(&unit,&own)!=cacheKey);
unit.team=0;assert(own.key(&unit,&foreign)!=own.key(&unit,&own));
option=false;assert(own.key(&unit,&own)==old);
printf("PASS: production movement-cache key distinguishes own/enemy/neutral rail, same-team owners and team changes; option-off unchanged\n");}
'''
compile_and_run(source,'RailRoadMovementCacheRegression')
