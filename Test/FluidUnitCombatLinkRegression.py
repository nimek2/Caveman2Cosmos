"""Actual EXE combat getters expose graphical partners without world combat writes."""
from NativeRegression import ROOT,function,compile_and_run
unit=(ROOT/'Sources/CvUnit.cpp').read_text('latin1')
preview=function((ROOT/'Sources/WorldTurnUnits.inl').read_text(),'CvUnit* previewCombatUnit(')
source=r'''
#include <cassert>
#include <cstdio>
#include "WorldUnitPreview.h"
namespace WorldTurn{CvUnit* previewCombatUnit(const CvUnit*);}
struct CvUnit{int m_combatUnit;CvUnit():m_combatUnit(0){}CvUnit* getCombatUnit()const;bool isFighting()const;};
CvUnit realOpponent;CvUnit* getUnit(int id){return id==1?&realOpponent:NULL;}
namespace WorldTurn{
struct State{UnitPreviews unitPreview;}state,*active=NULL;
bool worker=false;bool onWorker(){return worker;}
PREVIEW
}
GETTER
FIGHTING
int main(){
 CvUnit real,actor,defender;real.m_combatUnit=1;
 assert(real.getCombatUnit()==&realOpponent&&real.isFighting());
 WorldTurn::active=&WorldTurn::state;
 assert(real.getCombatUnit()==&realOpponent&&real.isFighting());
 WorldTurn::UnitMotionPreview& p=WorldTurn::active->unitPreview.units[std::make_pair(0,0)];p.actor=&actor;
 assert(!actor.getCombatUnit()&&!actor.isFighting()); // Movement has no combat partner.
 p.defender=&defender;
 assert(actor.getCombatUnit()==&defender&&defender.getCombatUnit()==&actor);
 assert(actor.isFighting()&&defender.isFighting());
 assert(actor.m_combatUnit==0&&defender.m_combatUnit==0&&real.m_combatUnit==1);
 assert(real.getCombatUnit()==&realOpponent); // Registered units keep live partners.
 WorldTurn::worker=true;
 assert(!actor.getCombatUnit()&&!actor.isFighting()&&real.getCombatUnit()==&realOpponent);
 WorldTurn::worker=false;p.defender=NULL;
 assert(!actor.getCombatUnit()&&!actor.isFighting());
 WorldTurn::active->unitPreview.units.clear();assert(!defender.getCombatUnit());
 puts("PASS native combat getters: mutual graphical partners, movement without combat, original live partners, no unit combat-ID writes, worker isolation and detached partner cleanup");
}
'''.replace('PREVIEW',preview).replace('GETTER',function(unit,'CvUnit* CvUnit::getCombatUnit()')).replace('FIGHTING',function(unit,'bool CvUnit::isFighting()'))
compile_and_run(source,'FluidUnitCombatLink',architecture='x86')
