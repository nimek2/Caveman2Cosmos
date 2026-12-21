"""Execute actual grouping predicates and AI_allowGroup with a contract worklist.

Compare the original ordering, the known regression, and the current ordering.
Movement/container stubs supply controlled answers; AI_allowGroup is extracted
unchanged, including its contract side effect. No game or save is modified.
"""
import subprocess
from NativeRegression import ROOT, function, compile_and_run


def source(ref):
    return subprocess.check_output(
        ['git', 'show', ref + ':Sources/CvUnitAI.cpp'], cwd=ROOT).decode('latin1')


baseline = source('fb9452f94')
regressed = source('f6d51288e')
current = (ROOT / 'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
signature = 'bool CvUnitAI::AI_allowGroup('
allow = function(current, signature)
# The admission policy now accepts the whole-group flag. Its structural and
# contract-worklist behavior is still the original body; the balance policy
# itself is executed separately by OffensiveStackBalanceRegression.py.
structural_allow = allow.replace(', bool bMergeWholeGroup)', ')').replace(
    'canJoinGroup(pPlot, pGroup, bMergeWholeGroup)', 'canJoinGroup(pPlot, pGroup)')
assert structural_allow == function(baseline, signature) == function(regressed, signature)


def predicate(text, name, eager):
    method = function(text, 'bool CvUnitAI::AI_group(')
    start = method.index('if (', method.index('CvUnit* unit = group->getHeadUnit();'))
    opening = method.index('(', start)
    end = opening + 1
    depth = 1
    while depth:
        depth += (method[end] == '(') - (method[end] == ')')
        end += 1
    expr = method[opening + 1:end - 1]
    # The fixture supplies the same precomputed movement summary, without
    # introducing a Boost ranges dependency into this contract-order test.
    summary = 'algo::max_element(group->units() | transformed(unitImpassableCount)).get_value_or(0)'
    assert expr.count(summary) == 1
    expr = expr.replace(summary, 'group->impassable')
    return '''bool CvUnitAI::%s(const GroupingParams& params,CvUnit* unit){
 CvSelectionGroup* group=unit->getGroup();
 const int ourGroupSizeWithoutUs=getGroup()->getNumUnits()-1;
 const int iOurImpassableCount=getGroup()->impassable,groupExtra=0;
 CvReachablePlotSet plotSet(getGroup(),0%s);
 return %s;
}
''' % (name, ',AI_searchRange(params.iMaxPath)' if eager else '', expr)


helper = function((ROOT / 'Sources/CvReachablePlotSet.cpp').read_text(encoding='latin1'),
                  'bool CvReachablePlotSet::containsWithinRange(')
fixture = r'''
#include <vector>
#include <cassert>
#include <cstdio>
#define PROFILE_FUNC()
#define MISSIONAI_GROUP 9
#define GET_PLAYER(x) players[x]
typedef int UnitAITypes;
enum {UNITAI_ATTACK,UNITAI_SETTLE,UNITAI_ASSAULT_SEA,UNITAI_CITY_DEFENSE};
enum {NO_MISSIONAI=-1,MISSIONAI_GUARD_CITY,MISSIONAI_LOAD_SETTLER,MISSIONAI_LOAD_ASSAULT,MISSIONAI_LOAD_SPECIAL};
enum {ACTIVITY_AWAKE,ACTIVITY_HEAL};
enum {CONTRACTUAL_STATE_NONE,CONTRACTUAL_STATE_AWAITING_WORK,CONTRACTUAL_STATE_NO_WORK_FOUND};
enum {NO_INVISIBLE=-1};
struct CvUnit;struct CvUnitAI;struct CvSelectionGroup;
struct CvPlot {
 int team,owner;bool city,enemy,reachable,danger;CvUnit* best;
 CvPlot():team(0),owner(0),city(false),enemy(false),reachable(true),danger(false),best(0){}
 int getTeam()const{return team;}int getOwner()const{return owner;}
 bool isOwned()const{return owner>=0;}bool isCity()const{return city;}
 bool isVisibleEnemyUnit(const CvUnit*)const{return enemy;}
 CvUnit* getBestDefender(int)const{return best;}
};
struct CvSelectionGroup {
 int num,ai,mission,activity,moves,ownAI,minAI,impassable;bool cargo;CvPlot* target;
 CvSelectionGroup():num(2),ai(UNITAI_ATTACK),mission(NO_MISSIONAI),activity(ACTIVITY_AWAKE),moves(1),ownAI(1),minAI(1),impassable(0),cargo(false),target(0){}
 int getNumUnits()const{return num;}int getHeadUnitAI()const{return ai;}
 int AI_getMissionAIType()const{return mission;}int getActivityType()const{return activity;}
 CvPlot* AI_getMissionAIPlot()const{return target;}bool hasCargo()const{return cargo;}
 int baseMoves()const{return moves;}
 int countNumUnitAIType(int type)const{return type==UNITAI_ATTACK?ownAI:minAI;}
};
struct CvUnit {
 CvSelectionGroup* group;CvPlot* tile;int id,ai,type,invisible;bool head,cargo,join;
 CvUnit():group(0),tile(0),id(1),ai(UNITAI_ATTACK),type(1),invisible(NO_INVISIBLE),head(true),cargo(false),join(true){}
 CvSelectionGroup* getGroup()const{return group;}CvPlot* plot()const{return tile;}
 bool isGroupHead()const{return head;}bool isCargo()const{return cargo;}
 int AI_getUnitAIType()const{return ai;}int getUnitType()const{return type;}
 int getInvisibleType()const{return invisible;}int getOwner()const{return 0;}
 int getTeam()const{return 0;}int getID()const{return id;}
 int baseMoves()const{return group->moves;}
 bool canJoinGroup(CvPlot*,CvSelectionGroup*,bool=false)const{return join;}
 bool isPotentialEnemy(int team,CvPlot*)const{return team==2;}
 bool isEnemy(int team)const{return team==2;}
 int AI_searchRange(int)const{return 17;}
};
struct Broker {
 std::vector<int> advertised;int removed,calls;
 void reset(){advertised.clear();advertised.push_back(1);removed=calls=0;}
 void removeUnit(const CvUnit* u){++calls;for(size_t i=0;i<advertised.size();++i)if(advertised[i]==u->getID()){advertised.erase(advertised.begin()+i);++removed;break;}}
};
struct Player {
 Broker broker;Broker& getContractBroker(){return broker;}
 bool AI_getAnyPlotDanger(CvPlot* p,int){return p->danger;}
 int AI_unitTargetMissionAIs(CvUnit*,int,CvSelectionGroup*){return 0;}
}players[1];
struct Game{int getGameTurn()const{return 33;}};
struct Globals{Game game;Game& getGame(){return game;}}GC;
struct GroupingParams {
 int iMaxPath,eUnitAI,iMaxOwnUnitAI,iMinUnitAI,iMaxGroup,eIgnoreMissionAIType;
 bool bBiggerGroupOnly,bIgnoreFaster,bIgnoreOwnUnitType,bWithCargoOnly,bInCityOnly,bMergeWholeGroup;
 GroupingParams():iMaxPath(3),eUnitAI(UNITAI_SETTLE),iMaxOwnUnitAI(-1),iMinUnitAI(-1),iMaxGroup(-1),eIgnoreMissionAIType(NO_MISSIONAI),bBiggerGroupOnly(false),bIgnoreFaster(false),bIgnoreOwnUnitType(false),bWithCargoOnly(false),bInCityOnly(false),bMergeWholeGroup(false){}
};
struct CvUnitAI: CvUnit {
 int m_contractsLastEstablishedTurn,m_contractualState;
 CvUnitAI():m_contractsLastEstablishedTurn(33),m_contractualState(CONTRACTUAL_STATE_AWAITING_WORK){}
 bool AI_allowGroup(const CvUnit*,UnitAITypes,bool=false)const;
 bool before(const GroupingParams&,CvUnit*);
 bool regression(const GroupingParams&,CvUnit*);
 bool fixed(const GroupingParams&,CvUnit*);
};
int floods=0;
struct CvReachablePlotSet {
 int m_iRange;CvReachablePlotSet(CvSelectionGroup*,int,int range=-1):m_iRange(-1){if(range>=0)Populate(range);}
 struct It{CvPlot* p;bool operator!=(const It& r)const{return p!=r.p;}};
 It find(CvPlot* p){It i={m_iRange>=0&&p->reachable?p:0};return i;}
 It end(){It i={0};return i;}
 void Populate(int r){++floods;m_iRange=r;}
 bool containsWithinRange(CvPlot*,int);
};
HELPER
ALLOW
PREDICATES
unsigned seed=3927;unsigned rnd(unsigned n){seed=1664525*seed+1013904223;return (seed>>16)%n;}
struct Result{bool eligible;int removed,calls,floods;};
Result evaluate(CvUnitAI& actor,CvUnitAI& other,const GroupingParams& p,int mode){
 players[0].broker.reset();floods=0;Result r;
 r.eligible=mode==0?actor.before(p,&other):(mode==1?actor.regression(p,&other):actor.fixed(p,&other));
 r.removed=players[0].broker.removed;r.calls=players[0].broker.calls;r.floods=floods;return r;
}
int main(){
 CvSelectionGroup own,target;CvPlot home,dest;CvUnitAI actor,other;
 actor.group=&own;actor.tile=&home;other.group=&target;other.tile=&dest;other.id=2;other.ai=UNITAI_SETTLE;
 GroupingParams p;dest.reachable=false;
 Result old=evaluate(actor,other,p,0),bad=evaluate(actor,other,p,1),fixed=evaluate(actor,other,p,2);
 assert(!old.eligible&&!bad.eligible&&!fixed.eligible);
 assert(old.removed==0&&fixed.removed==0&&bad.removed==1);
 // Reproduce removal even though a later pure filter also rejects grouping.
 p.bInCityOnly=true;dest.reachable=false;
 assert(evaluate(actor,other,p,1).removed==1);assert(evaluate(actor,other,p,2).removed==0);
 // Preserve the old removal for reachable candidates, including later rejects.
 dest.reachable=true;assert(evaluate(actor,other,p,0).removed==1);assert(evaluate(actor,other,p,2).removed==1);
 p.bInCityOnly=false;assert(evaluate(actor,other,p,2).eligible);
 int exposed=0,removed=0,accepted=0,avoided=0;
 for(int trial=0;trial<60000;++trial){
  own=CvSelectionGroup();target=CvSelectionGroup();home=CvPlot();dest=CvPlot();p=GroupingParams();
  actor.group=&own;actor.tile=&home;actor.ai=UNITAI_ATTACK;actor.invisible=NO_INVISIBLE;
  actor.join=rnd(5)!=0;actor.m_contractualState=rnd(3);other.group=&target;other.tile=&dest;
  other.m_contractsLastEstablishedTurn=rnd(2)?33:32;other.ai=rnd(4);other.type=rnd(3);
  other.cargo=rnd(6)==0;other.head=rnd(6)!=0;other.invisible=rnd(5)?NO_INVISIBLE:1;
  dest.reachable=rnd(2)!=0;dest.city=rnd(2)!=0;dest.enemy=rnd(7)==0;dest.danger=rnd(7)==0;dest.team=rnd(5)==0?2:0;
  target.num=rnd(6)+1;target.moves=rnd(4)+1;target.mission=(int)rnd(6)-1;target.activity=rnd(7)==0?ACTIVITY_HEAL:ACTIVITY_AWAKE;
  target.cargo=rnd(2)!=0;target.ownAI=rnd(4);target.minAI=rnd(5);target.impassable=rnd(2);
  own.num=rnd(6)+1;own.impassable=rnd(2);p.eUnitAI=rnd(4);p.iMaxPath=rnd(4);
  p.bBiggerGroupOnly=rnd(2)!=0;p.bIgnoreFaster=rnd(2)!=0;p.bIgnoreOwnUnitType=rnd(2)!=0;
  p.bWithCargoOnly=rnd(2)!=0;p.bInCityOnly=rnd(2)!=0;p.iMaxOwnUnitAI=rnd(2)?-1:1;
  p.iMinUnitAI=rnd(2)?-1:2;p.iMaxGroup=rnd(2)?-1:3;p.eIgnoreMissionAIType=rnd(2)?NO_MISSIONAI:1;
  old=evaluate(actor,other,p,0);bad=evaluate(actor,other,p,1);fixed=evaluate(actor,other,p,2);
  assert(fixed.eligible==old.eligible&&fixed.removed==old.removed&&fixed.calls==old.calls);
  assert(fixed.floods<=old.floods);exposed+=bad.removed!=old.removed;
  removed+=fixed.removed;accepted+=fixed.eligible;avoided+=old.floods-fixed.floods;
 }
 assert(exposed>0&&removed>0&&accepted>0&&avoided>0);
 printf("PASS: 60000 actual grouping predicates + unchanged AI_allowGroup; original contract removals and eligibility preserved; %d regressed side effects caught, %d valid removals, %d accepted, %d lazy floods avoided\n",exposed,removed,accepted,avoided);
}
'''
fixture = fixture.replace('HELPER', helper).replace('ALLOW', allow).replace('PREDICATES',
    predicate(baseline, 'before', True) + predicate(regressed, 'regression', False)
    + predicate(current, 'fixed', False))
compile_and_run(fixture, 'GroupReachabilityContractsRegression')
