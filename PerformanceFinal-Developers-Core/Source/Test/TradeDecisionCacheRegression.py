"""Run the production cache/runtime with a small deterministic game model."""
from pathlib import Path
import argparse,os,subprocess
ROOT=Path(__file__).resolve().parents[1]
def fixture():
 return r'''
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <climits>
#include <vector>
#include <algorithm>
#define C2C_VERIFY_TRADE_CACHE
typedef int BonusTypes;typedef int TechTypes;typedef int UnitTypes;typedef int BuildingTypes;typedef int ProjectTypes;typedef int TeamTypes;typedef int PlayerTypes;
enum {MAX_TEAMS=4,MAX_PLAYERS=6,MAX_PC_PLAYERS=6,NO_SPECIALBUILDING=-1,NUMBONUSES=11};
enum TradeableItems {TRADE_TECHNOLOGIES,TRADE_RESOURCES,TRADE_GOLD,TRADE_GOLD_PER_TURN,TRADE_MAPS,TRADE_OPEN_BORDERS,TRADE_DEFENSIVE_PACT,TRADE_EMBASSY,TRADE_RITE_OF_PASSAGE,TRADE_FREE_TRADE_ZONE,TRADE_WAR};
struct TradeData {TradeableItems m_eItemType;int m_iData;bool m_bOffering,m_bHidden;TradeData():m_eItemType(TRADE_GOLD),m_iData(0),m_bOffering(false),m_bHidden(false){}};
template<class T>struct CLLNode{T m_data;CLLNode*nextNode;};
template<class T>class CLinkList{
 CLLNode<T>*first,*last;int length;
 public:CLinkList():first(NULL),last(NULL),length(0){}~CLinkList(){clear();}
 void clear(){while(first){CLLNode<T>*next=first->nextNode;delete first;first=next;}last=NULL;length=0;}
 void insertAtEnd(const T&v){CLLNode<T>*n=new CLLNode<T>;n->m_data=v;n->nextNode=NULL;if(last)last->nextNode=n;else first=n;last=n;++length;}
 CLLNode<T>*head()const{return first;}CLLNode<T>*next(CLLNode<T>*p)const{return p->nextNode;}int getLength()const{return length;}
};
void setTradeItem(TradeData*p,TradeableItems t,int data){p->m_eItemType=t;p->m_iData=data;}
#include "TradeDecisionCache.h"
struct CvUnitInfo {int bonus;std::vector<int> bonusChoices,modifiers;CvUnitInfo():bonus(-1),modifiers(NUMBONUSES,0){}int getPrereqAndBonus()const{return bonus;}const std::vector<int>&getPrereqOrBonuses()const{return bonusChoices;}int getBonusProductionModifier(int b)const{return modifiers[b];}int tech;std::vector<int> extra;int getPrereqAndTech()const{return tech;}const std::vector<int>&getPrereqAndTechs()const{return extra;}};
struct CvBuildingInfo: CvUnitInfo {int special;int getSpecialBuilding()const{return special;}};
struct Special {int tech;int getTechPrereq()const{return tech;}};
struct CvProjectInfo: Special {};
struct Leader {int threshold;int getTechRefuseAttitudeThreshold()const{return threshold;}};
struct Random {unsigned seed;Random():seed(91){}unsigned getSeed()const{return seed;}};
struct Game {int turn;Random rng,mapRng;Game():turn(1){}bool isFinalInitialized()const{return true;}int getGameTurn()const{return turn;}Random&getSorenRand(){return rng;}Random&getMapRand(){return mapRng;}};
struct Team {std::vector<bool> tech;bool isHasTech(int i)const{return tech[i];}} teams[MAX_TEAMS];
long memberReads=0,calculations=0;
struct Player {
 int team,personality,attitude;bool alive;int getTeam()const{return team;}
 bool isAliveAndTeam(int t)const{++memberReads;return alive&&team==t;}
 int getPersonalityType()const{return personality;}
 int getTradeDenial(int,const TradeData&)const;
 int AI_dealVal(int,const CLinkList<TradeData>*,bool,int)const;
 bool AI_considerOffer(int,const CLinkList<TradeData>*,const CLinkList<TradeData>*,int)const;
} players[MAX_PLAYERS];
#define GET_PLAYER(i) players[i]
#define GET_TEAM(i) teams[i]
struct Globals {
 Game game;std::vector<CvUnitInfo>units;std::vector<CvBuildingInfo>buildings;std::vector<CvProjectInfo>projects;std::vector<Special>specials;Leader leaders[MAX_PLAYERS];int technologies;
 int getNumBonusInfos()const{return NUMBONUSES;}Game&getGame(){return game;}int getNumTechInfos()const{return technologies;}int getNumUnitInfos()const{return (int)units.size();}int getNumBuildingInfos()const{return (int)buildings.size();}int getNumProjectInfos()const{return(int)projects.size();}int getNumSpecialBuildingInfos()const{return(int)specials.size();}
 const CvUnitInfo&getUnitInfo(int i)const{return units[i];}const CvBuildingInfo&getBuildingInfo(int i)const{return buildings[i];}const CvProjectInfo&getProjectInfo(int i)const{return projects[i];}const Special&getSpecialBuildingInfo(int i)const{return specials[i];}const Leader&getLeaderHeadInfo(int i)const{return leaders[i];}
} GC;
#include "TradeDecisionCache.inl"
int pureDenial(int source,int target,const TradeData&item){
 if(item.m_eItemType==TRADE_WAR){++GC.game.rng.seed;return 0;}
 if(item.m_eItemType==TRADE_TECHNOLOGIES){
  int threshold=INT_MIN;for(int p=0;p<MAX_PLAYERS;++p)if(players[p].alive&&players[p].team==players[source].team)threshold=std::max(threshold,GC.leaders[players[p].personality].threshold);
  bool refused=TradeDecisionCache::indexed()?TradeDecisionCache::technologyRefused(players[source].team,players[target].team,players[source].attitude):players[source].attitude<=threshold;
  return refused?1:0;
 }
 return item.m_iData%3;
}
int Player::getTradeDenial(int other,const TradeData&item)const{
 int id=(int)(this-players);TradeDecisionCache::Query q(id,other,item.m_eItemType,item.m_iData);int value;if(q.lookup(value))return value;
 ++calculations;return q.result(pureDenial(id,other,item));
}
int rawValue(const CLinkList<TradeData>*list){int result=0;if(list)for(CLLNode<TradeData>*n=list->head();n;n=list->next(n))result=result*3+n->m_data.m_iData+(int)n->m_data.m_eItemType;return result;}
int Player::AI_dealVal(int other,const CLinkList<TradeData>*list,bool ignore,int change)const{
 TradeDecisionCache::Query q(TradeDecisionCache::DealValue,(int)(this-players),other,list,NULL,ignore,change);int value;if(q.lookup(value))return value;
 ++calculations;return q.result(rawValue(list)+(ignore?1:0)+change);
}
bool Player::AI_considerOffer(int other,const CLinkList<TradeData>*a,const CLinkList<TradeData>*b,int change)const{
 TradeDecisionCache::Query q(TradeDecisionCache::ConsiderOffer,(int)(this-players),other,a,b,0,change);int value;if(q.lookup(value))return value!=0;
 ++calculations;return q.result(rawValue(a)>=rawValue(b)+change)!=0;
}
unsigned seed=129311;unsigned randomInt(unsigned n){seed=seed*1664525U+1013904223U;return(seed>>8)%n;}
void checkIndex(){
 for(int bonus=0;bonus<NUMBONUSES;++bonus){std::vector<int> expected;
  for(size_t i=0;i<GC.units.size();++i){const CvUnitInfo&v=GC.units[i];if(v.bonus==bonus||v.modifiers[bonus]!=0||std::find(v.bonusChoices.begin(),v.bonusChoices.end(),bonus)!=v.bonusChoices.end())expected.push_back((int)i);}
  assert(TradeDecisionCache::bonusUnits(bonus)==expected);
 }

 for(int t=0;t<GC.technologies;++t){std::vector<int>u,b,p;
  for(size_t i=0;i<GC.units.size();++i){const CvUnitInfo&v=GC.units[i];if(v.tech==t||std::find(v.extra.begin(),v.extra.end(),t)!=v.extra.end())u.push_back((int)i);}
  for(size_t i=0;i<GC.buildings.size();++i){const CvBuildingInfo&v=GC.buildings[i];if(v.tech==t||std::find(v.extra.begin(),v.extra.end(),t)!=v.extra.end()||(v.special>=0&&GC.specials[v.special].tech==t))b.push_back((int)i);}
  for(size_t i=0;i<GC.projects.size();++i)if(GC.projects[i].tech==t)p.push_back((int)i);
  assert(TradeDecisionCache::techUnits(t)==u);assert(TradeDecisionCache::techBuildings(t)==b);assert(TradeDecisionCache::techProjects(t)==p);
 }
}
int main(int argc,char**argv){
 GC.technologies=19;GC.units.resize(60);GC.buildings.resize(75);GC.projects.resize(21);GC.specials.resize(4);
 for(int p=0;p<MAX_PLAYERS;++p){players[p].team=p%MAX_TEAMS;players[p].personality=p;players[p].attitude=2;players[p].alive=true;GC.leaders[p].threshold=p%3;}
 for(int t=0;t<MAX_TEAMS;++t)teams[t].tech.assign(GC.technologies,false);
 for(size_t i=0;i<GC.specials.size();++i)GC.specials[i].tech=randomInt(GC.technologies);
 for(size_t i=0;i<GC.units.size();++i){GC.units[i].tech=randomInt(GC.technologies);for(int j=0;j<4;++j)GC.units[i].extra.push_back(randomInt(GC.technologies));}
 for(size_t i=0;i<GC.units.size();++i){GC.units[i].bonus=(int)randomInt(NUMBONUSES+1)-1;for(int j=0;j<3;++j)GC.units[i].bonusChoices.push_back(randomInt(NUMBONUSES));for(int b=0;b<NUMBONUSES;++b)GC.units[i].modifiers[b]=randomInt(8)==0?(int)randomInt(5)-2:0;}
 for(size_t i=0;i<GC.buildings.size();++i){GC.buildings[i].tech=randomInt(GC.technologies);GC.buildings[i].special=(int)randomInt(5)-1;for(int j=0;j<4;++j)GC.buildings[i].extra.push_back(randomInt(GC.technologies));}
 for(size_t i=0;i<GC.projects.size();++i)GC.projects[i].tech=randomInt(GC.technologies);
 if(argc>1){assert(!TradeDecisionCache::enabled());TradeDecisionCache::Evaluation eval;TradeData item;setTradeItem(&item,TRADE_RESOURCES,8);long before=calculations;assert(players[0].getTradeDenial(1,item)==2);assert(players[0].getTradeDenial(1,item)==2);assert(calculations-before==2);printf("PASS original control mode disables memo, policy and indexed branches\n");return 0;}
 _putenv("C2C_TRADE_BONUS_INDEX_VERIFY=1");checkIndex();
 // Persistent policy keeps exact direction and actual dependency values.
 bool first=TradeDecisionCache::technologyRefused(0,1,2);long reads=memberReads;
 for(int turn=0;turn<200;++turn){GC.game.turn++;assert(TradeDecisionCache::technologyRefused(0,1,2)==first);}assert(memberReads==reads);
 {TradeDecisionCache::MemberChange changed;players[4].personality=5;assert(TradeDecisionCache::technologyRefused(0,1,1)==true);players[4].alive=false;}
 assert(TradeDecisionCache::technologyRefused(0,1,1)==false);
 // Known technology lists survive turns and update on acquisition/removal.
 teams[0].tech[3]=true;TradeDecisionCache::technologyChanged(0);assert(TradeDecisionCache::knownTechnologies(0).size()==1);
 teams[0].tech[3]=false;teams[0].tech[5]=true;TradeDecisionCache::technologyChanged(0);assert(TradeDecisionCache::knownTechnologies(0)[0]==5);
 for(int event=0;event<1000;++event){
  int p=randomInt(MAX_PLAYERS);{TradeDecisionCache::MemberChange change;players[p].team=randomInt(MAX_TEAMS);players[p].personality=randomInt(MAX_PLAYERS);players[p].alive=randomInt(3)!=0;}
  for(int a=0;a<MAX_TEAMS;++a)for(int b=0;b<MAX_TEAMS;++b)for(int att=-1;att<5;++att){int maxThreshold=INT_MIN;for(int j=0;j<MAX_PLAYERS;++j)if(players[j].alive&&players[j].team==a)maxThreshold=std::max(maxThreshold,GC.leaders[players[j].personality].threshold);assert(TradeDecisionCache::technologyRefused(a,b,att)==(att<=maxThreshold));}
 }
 // Serial deal snapshots share these production invalidation/suspension rules.
 unsigned epoch, nextEpoch;
 assert(!TradeDecisionCache::snapshotEpoch(epoch));
 {
  TradeDecisionCache::Evaluation evaluation;
  assert(TradeDecisionCache::snapshotEpoch(epoch));
  {TradeDecisionCache::Mutation mutation;assert(!TradeDecisionCache::snapshotEpoch(nextEpoch));}
  assert(TradeDecisionCache::snapshotEpoch(nextEpoch)&&nextEpoch!=epoch);epoch=nextEpoch;
  TradeDecisionCache::technologyChanged(0);
  assert(TradeDecisionCache::snapshotEpoch(nextEpoch)&&nextEpoch!=epoch);epoch=nextEpoch;
  {TradeDecisionCache::MemberChange members;assert(!TradeDecisionCache::snapshotEpoch(nextEpoch));}
  assert(TradeDecisionCache::snapshotEpoch(nextEpoch)&&nextEpoch!=epoch);epoch=nextEpoch;
  {TradeDecisionCache::DatabaseChange database;assert(!TradeDecisionCache::snapshotEpoch(nextEpoch));}
  assert(TradeDecisionCache::snapshotEpoch(nextEpoch)&&nextEpoch!=epoch);epoch=nextEpoch;
  TradeDecisionCache::reset();
  assert(TradeDecisionCache::snapshotEpoch(nextEpoch)&&nextEpoch!=epoch);
 }
 assert(!TradeDecisionCache::snapshotEpoch(epoch));
 // Query keys include direction, quantities, mode and ordered entire offers.
 _putenv("C2C_TRADE_CACHE_VERIFY=0");
 TradeData item;setTradeItem(&item,TRADE_RESOURCES,8);
 {TradeDecisionCache::Evaluation eval;long before=calculations;assert(players[0].getTradeDenial(1,item)==2);assert(players[0].getTradeDenial(1,item)==2);assert(calculations-before==1);
  players[1].getTradeDenial(0,item);assert(calculations-before==2);
  {TradeDecisionCache::Mutation mutation;players[0].getTradeDenial(1,item);players[0].getTradeDenial(1,item);}assert(calculations-before==4);
  players[0].getTradeDenial(1,item);assert(calculations-before==5);
  TradeDecisionCache::Query outstanding(0,1,TRADE_RESOURCES,9);{TradeDecisionCache::Mutation mutation;}outstanding.result(0);
  before=calculations;setTradeItem(&item,TRADE_RESOURCES,9);players[0].getTradeDenial(1,item);assert(calculations-before==1);
  CLinkList<TradeData>a,b;setTradeItem(&item,TRADE_GOLD,100);a.insertAtEnd(item);setTradeItem(&item,TRADE_GOLD,500);b.insertAtEnd(item);
  assert(!players[0].AI_considerOffer(1,&a,&b,0));assert(players[0].AI_considerOffer(1,&b,&a,0));
  int value=players[0].AI_dealVal(1,&a,false,1);assert(players[0].AI_dealVal(1,&a,true,1)==value+1);
  unsigned rng=GC.game.rng.seed;setTradeItem(&item,TRADE_WAR,0);players[0].getTradeDenial(1,item);players[0].getTradeDenial(1,item);assert(GC.game.rng.seed==rng+2);
 }
 // A later evaluation starts fresh even if it repeats the same offer.
 {TradeDecisionCache::Evaluation eval;long before=calculations;setTradeItem(&item,TRADE_RESOURCES,8);players[0].getTradeDenial(1,item);assert(calculations-before==1);}
 _putenv("C2C_TRADE_CACHE_VERIFY=1");
 {TradeDecisionCache::Evaluation eval;for(int i=0;i<2000;++i){setTradeItem(&item,TRADE_TECHNOLOGIES,randomInt(GC.technologies));players[0].getTradeDenial(1,item);}}
 // XML replacement, including special-building prerequisites, rebuilds index.
 {TradeDecisionCache::DatabaseChange changed;GC.specials[0].tech=18;GC.units[0].extra.push_back(18);GC.units[0].modifiers[10]=-99;}
 checkIndex();TradeDecisionCache::reset();checkIndex();
 printf("PASS 96000 political-reference comparisons, 200 unchanged turns, 2000 original-query audits\n");
 printf("PASS shared directed keys, exact offer amounts/modes/order, transaction barriers, stale-write guard, known-tech changes, unsupported RNG actions, XML/special-building and bonus-unit indices (including modifier-only units)\n");
}
'''
def main():
 p=argparse.ArgumentParser();p.add_argument('--output-directory',type=Path,required=True);p.add_argument('--dependency-root',type=Path,required=True);a=p.parse_args();out=a.output_directory.resolve();out.mkdir(parents=True,exist_ok=True)
 (out/'trade_cache.cpp').write_text(fixture(),encoding='ascii');sdk=a.dependency_root.resolve()/'Microsoft Visual C++ Toolkit 2003';env=dict(os.environ);env['PATH']=str(sdk/'bin')+os.pathsep+env['PATH'];env['C2C_TRADE_CACHE_MODE']='1';env['C2C_TRADE_CACHE_ERROR']=str(out/'audit-errors.txt')
 subprocess.run([str(sdk/'bin/cl.exe'),'/nologo','/O2','/MD','/EHsc','/Zc:forScope','/I'+str(sdk/'include'),'/I'+str(ROOT/'Sources'),'/Fetrade_cache.exe','trade_cache.cpp','/link','/LIBPATH:'+str(sdk/'lib')],cwd=out,env=env,check=True)
 subprocess.run([str(out/'trade_cache.exe')],cwd=out,env=env,check=True)
 control=dict(env);control['C2C_TRADE_CACHE_MODE']='0';subprocess.run([str(out/'trade_cache.exe'),'control'],cwd=out,env=control,check=True)
 assert not (out/'audit-errors.txt').exists(),'Reference mismatch; inspect audit-errors.txt'
if __name__=='__main__':main()
