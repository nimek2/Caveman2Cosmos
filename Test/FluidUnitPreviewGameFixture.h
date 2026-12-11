// Included only by the private native game test, after WorldTurnUnits.inl.
#include "CvMessageControl.h"
#include "CvRandom.h"
namespace WorldTurn {
static int fixtureKind=0,fixtureOwner=-1,fixtureUnit=-1,fixtureEnemy=-1,fixtureTarget=-1,fixtureFog=-1;
static bool fixtureStarted=false,fixtureReleased=false,fixtureNewFog=false;
static DWORD fixtureFirstFrame=0;
static unsigned fixtureCleanups=0;
static int fixtureActorDamage=0,fixtureEnemyDamage=0;
static std::vector<int> fixtureWitness;
static void requireUnitFixture(bool ok,const char* message){
 if(ok)return;
 const char* directory=getenv("FLUID_UNIT_OUTPUT");
 if(directory){FILE* file=fopen((std::string(directory)+"/native-fixture-error.txt").c_str(),"a");if(file){fprintf(file,"%s\n",message);fclose(file);}}
 throw std::runtime_error(message);
}
static void unitFixtureLog(const char* phase){
 const char* directory=getenv("FLUID_UNIT_OUTPUT");if(!directory)return;
 FILE* file=fopen((std::string(directory)+"/native-fixture.tsv").c_str(),"a");
 if(file){fprintf(file,"%lu\t%d\t%s\t%d\t%u\t%u\t%u\n",GetTickCount(),fixtureKind,phase,(int)pending(),active?active->queued:0,active?active->executed:0,active?(unsigned)active->unitPreview.units.size():0);fclose(file);}
}
static std::vector<int> liveUnitWitness(){
 const bool frame=active->inputFrame;active->inputFrame=false;
 std::vector<int> result;
 result.push_back(GC.getGame().getSorenRand().getSeed());result.push_back(GC.getGame().getMapRand().getSeed());
 for(int side=0;side<2;++side){
  CvPlayer& player=GET_PLAYER((PlayerTypes)(side?BARBARIAN_PLAYER:fixtureOwner));
  CvUnit* unit=player.getUnit(side?fixtureEnemy:fixtureUnit);
  result.push_back(player.getNumUnits());
  if(unit){result.push_back(unit->getX());result.push_back(unit->getY());result.push_back(unit->getMoves());result.push_back(unit->getDamage());result.push_back(unit->getExperience());}
 }
 CvPlot* fog=GC.getMap().plotByIndex(fixtureFog);
 result.push_back(fog->isRevealed(GET_PLAYER((PlayerTypes)fixtureOwner).getTeam(),false));
 result.push_back(fog->getVisibilityDecay(GET_PLAYER((PlayerTypes)fixtureOwner).getTeam()));
 active->inputFrame=frame;return result;
}
int prepareFluidUnitFixture(int kind){
 requireUnitFixture(!pending(),"Fixture setup during Fluid");
 fixtureKind=kind;fixtureOwner=GC.getGame().getActivePlayer();
 fixtureStarted=fixtureReleased=fixtureNewFog=false;fixtureEnemy=-1;fixtureFirstFrame=0;fixtureCleanups=0;
 const TeamTypes team=GET_PLAYER((PlayerTypes)fixtureOwner).getTeam();
 CvPlot* origin=NULL;CvPlot* target=NULL;CvPlot* fog=NULL;
 for(int i=0;i<GC.getMap().numPlots()&&!origin;++i){
  CvPlot* candidate=GC.getMap().plotByIndex(i);
  if(candidate->getOwner()!=fixtureOwner||!GC.getCurrentViewport()->isInViewport(candidate->getX(),candidate->getY(),GC.getVIEWPORT_FOCUS_BORDER()+3))continue;
  if(candidate->getX()<4||candidate->getY()<4||candidate->getX()+5>=GC.getMap().getGridWidth()||candidate->getY()+4>=GC.getMap().getGridHeight())continue;
  bool good=true;
  for(int dx=0;dx<=2;++dx)for(int dy=0;dy<=0;++dy){
   CvPlot* plot=plotXY(candidate->getX(),candidate->getY(),dx,dy);
   if(!plot||plot->isWater()||plot->isImpassable()||plot->getNumUnits()||plot->getPlotCity()||(plot->getOwner()!=NO_PLAYER&&plot->getOwner()!=fixtureOwner))good=false;
  }
  CvPlot* frontier=plotXY(candidate->getX(),candidate->getY(),2,0);
  if(good&&frontier){
   origin=candidate;target=plotXY(candidate->getX(),candidate->getY(),1,0);fog=frontier;
  }
 }
 requireUnitFixture(origin&&target&&fog,"No empty friendly land strip for the fixture");
 const char* configuredType=getenv("FLUID_UNIT_TYPE");
 const UnitTypes type=(UnitTypes)GC.getInfoTypeForString(configuredType?configuredType:kind>=2?"UNIT_CLUBMAN":"UNIT_SCOUT");
 requireUnitFixture(type!=NO_UNIT,"Missing fixture unit type");
 CvUnit* actor=GET_PLAYER((PlayerTypes)fixtureOwner).initUnit(type,origin->getX(),origin->getY(),UNITAI_ATTACK,DIRECTION_EAST,0);
 fixtureUnit=actor->getID();fixtureTarget=GC.getMap().plotNum(target->getX(),target->getY());fixtureFog=GC.getMap().plotNum(fog->getX(),fog->getY());
 fog->setRevealed(team,false,false,NO_TEAM,false,true);
 if(kind>=2){
  CvUnit* enemy=GET_PLAYER(BARBARIAN_PLAYER).initUnit(type,target->getX(),target->getY(),UNITAI_ATTACK,DIRECTION_WEST,0);
  enemy->setImmobileTimer(100);fixtureEnemy=enemy->getID();
 }
 // Selection is deferred until ordinary paging has processed the new unit.
 // Never select a new dummy entity while a viewport transition is pending.
 unitFixtureLog("prepared");return fixtureUnit;
}
bool beginFluidUnitFixture(){
 if(GC.getCurrentViewport()->hasPendingAction()||GC.getCurrentViewport()->isSelectionInhibitted()||GC.getCurrentViewport()->isRollingGraphicsBusy())return false;
 CvUnit* actor=GET_PLAYER((PlayerTypes)fixtureOwner).getUnit(fixtureUnit);
 requireUnitFixture(actor&&actor->isInViewport(),"Fixture actor left the prepared viewport");
 actor->reloadEntity(true,true);
 originalDll()->getInterfaceIFace()->selectUnit(actor,true,false,false);
 CvPlayer& player=GET_PLAYER((PlayerTypes)fixtureOwner);
 originalDll()->getInterfaceIFace()->clearSelectedCities();
 player.changeEndTurn(true,true);
 return true;
}
bool inputFluidUnitFixture(){
 requireUnitFixture(inputPresentation()&&diagnosticCalculated,"Input was not on the completed-world preview frame");
 requireUnitFixture(!fixtureStarted,"Duplicate initial fixture input");
 // Arrange an unrevealed tile after world calculation, before the invariant
 // baseline. This old, populated save need not contain a natural frontier.
 active->inputFrame=false;
 GC.getMap().plotByIndex(fixtureFog)->setRevealed(GET_PLAYER((PlayerTypes)fixtureOwner).getTeam(),false,false,NO_TEAM,false,true);
 GC.getMap().plotByIndex(fixtureFog)->setVisibilityDecay(GET_PLAYER((PlayerTypes)fixtureOwner).getTeam(),7);
 active->inputFrame=true;
 CvUnit* actor=GET_PLAYER((PlayerTypes)fixtureOwner).getUnit(fixtureUnit);
 requireUnitFixture(actor!=NULL,"Fixture actor disappeared before input");
 fixtureActorDamage=actor->getDamage();
 if(fixtureKind>=2){CvUnit* enemy=GET_PLAYER(BARBARIAN_PLAYER).getUnit(fixtureEnemy);requireUnitFixture(enemy!=NULL,"Fixture defender disappeared before input");fixtureEnemyDamage=enemy->getDamage();}
 fixtureWitness=liveUnitWitness();fixtureStarted=true;
 CvPlot* target=GC.getMap().plotByIndex(fixtureTarget);
 CvMessageControl::getInstance().sendPushMission(fixtureUnit,MISSION_MOVE_TO,target->getX(),target->getY(),0,false);
 requireUnitFixture(active->queued==1&&active->executed==0,"Mission did not enter the pending FIFO");
 requireUnitFixture(liveUnitWitness()==fixtureWitness,"Input changed live units, fog, counts or RNG");
 unitFixtureLog("buffered");return true;
}
bool frameFluidUnitFixture(){
 if(!fixtureStarted||fixtureReleased)return true;
 requireUnitFixture(inputPresentation(),"Preview frame outside input ownership");
 requireUnitFixture(liveUnitWitness()==fixtureWitness,"Animation changed live units, fog, counts or RNG");
 UnitPreviews::Units::iterator i=active->unitPreview.units.find(std::make_pair(fixtureOwner,fixtureUnit));
 requireUnitFixture(i!=active->unitPreview.units.end()&&i->second.actor,"No graphical unit copy");
 UnitMotionPreview& p=i->second;
 requireUnitFixture(CvUnit::isRealEntity(p.actor->getEntity()),"Preview has no native graphical entity");
 CvUnit* real=GET_PLAYER((PlayerTypes)fixtureOwner).getUnit(fixtureUnit);
 requireUnitFixture(p.actor!=real&&real->plot()->unitHere(real)&&!real->plot()->unitHere(p.actor),"Graphical copy entered the world plot list");
 if(!fixtureFirstFrame)fixtureFirstFrame=GetTickCount();
 if(previewPlotRevealed(*GC.getMap().plotByIndex(fixtureFog),real->getTeam()))fixtureNewFog=true;
 bool release=false;
 if(fixtureKind==0)release=p.moving;
 if(fixtureKind==1)release=!p.moving&&p.next==p.path.size();
 if(fixtureKind==2)release=p.fighting;
 if(fixtureKind==3)release=p.fighting&&GetTickCount()-fixtureFirstFrame>=1600;
 if(release){
  if(fixtureKind==1)requireUnitFixture(p.position==fixtureTarget&&fixtureNewFog,"Completed preview failed to move and discover the frontier");
  if(fixtureKind>=2)requireUnitFixture(p.defender&&p.actor->getDamage()==real->getDamage(),"Preview fight resolved damage");
  fixtureReleased=true;unitFixtureLog(p.fighting?"released-during-combat":p.moving?"released-during-move":"released-after-move");
  InterlockedExchange(&diagnosticHoldReleased,1);
 }
 return true;
}
int reportFluidUnitFixture(){
 if(!fixtureReleased||pending())return 0;
 requireUnitFixture(active->unitPreview.units.empty()&&active->unitPreview.revealed.empty()&&active->unitPreview.visible.empty(),"Preview survived publication");
 requireUnitFixture(active->executed==1&&active->messages.empty(),"Mission was lost or executed twice");
 requireUnitFixture(fixtureCleanups==1,"Graphical buffer was not cleaned exactly once");
 requireUnitFixture(pump()&&pump()&&active->executed==1&&fixtureCleanups==1,"Repeated pump republished the mission or graphical buffer");
 CvUnit* actor=GET_PLAYER((PlayerTypes)fixtureOwner).getUnit(fixtureUnit);
 if(fixtureKind<2){
  requireUnitFixture(actor!=NULL,"Moving actor disappeared");
  if(GC.getMap().plotNum(actor->getX(),actor->getY())!=fixtureTarget)return 0;
 }else{
  CvUnit* enemy=GET_PLAYER(BARBARIAN_PLAYER).getUnit(fixtureEnemy);
  if(actor&&enemy&&actor->getDamage()==fixtureActorDamage&&enemy->getDamage()==fixtureEnemyDamage&&!actor->isMadeAttack())return 0;
 }
 unitFixtureLog("PASS-merged-once");return 1;
}
void verifyFluidUnitFixtureCleanup(){
 if(!fixtureReleased||active->unitPreview.units.empty())return;
 ++fixtureCleanups;requireUnitFixture(fixtureCleanups==1,"Duplicate graphical cleanup");
 requireUnitFixture(liveUnitWitness()==fixtureWitness,"Live state changed before publication");
 UnitMotionPreview& p=active->unitPreview.units.find(std::make_pair(fixtureOwner,fixtureUnit))->second;
 if(fixtureKind==0)requireUnitFixture(p.moving&&(LONG)(GetTickCount()-p.until)<0,"Fluid did not finish before the movement animation deadline");
 if(fixtureKind==2)requireUnitFixture(p.fighting&&(LONG)(GetTickCount()-p.until)<0,"Fluid did not finish before the combat animation deadline");
 unitFixtureLog(fixtureKind==0?"verified-merge-mid-move":fixtureKind==2?"verified-merge-mid-combat":"verified-merge");
}
}
