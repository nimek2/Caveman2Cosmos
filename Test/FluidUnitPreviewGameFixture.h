// Private visual demonstration only. Never included by the repository build.
#include "CvMessageControl.h"
#include "CvRandom.h"
namespace WorldTurn {
static int demoOwner=-1,demoScout=-1,demoFighter=-1,demoEnemy=-1,demoTarget=-1,demoBattle=-1,demoFog=-1,demoStage=0;
static DWORD demoStarted=0,demoFightStarted=0,demoPublished=0;
static bool demoReleased=false;
static unsigned demoCleanups=0;
static int demoKind=1;
static DWORD demoTraceAt=0;
static std::vector<int> demoWitness;
static void demoRequire(bool value,const char* text){
 if(value)return;
 const char* dir=getenv("FLUID_UNIT_OUTPUT");
 if(dir){FILE* f=fopen((std::string(dir)+"/native-fixture-error.txt").c_str(),"a");if(f){fprintf(f,"%s\n",text);fclose(f);}}
 throw std::runtime_error(text);
}
static void demoLog(const char* text){
 const char* dir=getenv("FLUID_UNIT_OUTPUT");if(!dir)return;
 FILE* f=fopen((std::string(dir)+"/camera-demo.tsv").c_str(),"a");
 if(f){CvPlot* camera=originalDll()->getInterfaceIFace()->getLookAtPlot();fprintf(f,"%lu\t%s\t%d\t%u\t%u\t%d\t%d\n",GetTickCount(),text,(int)pending(),active?active->queued:0,active?active->executed:0,camera?camera->getX():-1,camera?camera->getY():-1);fclose(f);}
}
static void demoFocus(CvPlot* plot){
 demoRequire(plot&&plot->isInViewport(),"Demo camera destination left the resident viewport");
 originalDll()->getInterfaceIFace()->lookAt(plot->getPoint(),CAMERALOOKAT_IMMEDIATE);
}
static void demoCaption(const wchar_t* text){
 originalDll()->getInterfaceIFace()->addMessage((PlayerTypes)demoOwner,true,10,text,NULL,MESSAGE_TYPE_INFO,NULL,GC.getCOLOR_UNIT_TEXT());
}
static std::vector<int> demoLive(){
 const bool input=active->inputFrame;active->inputFrame=false;std::vector<int> values;
 values.push_back(GC.getGame().getSorenRand().getSeed());values.push_back(GC.getGame().getMapRand().getSeed());
 const int ids[3]={demoScout,demoFighter,demoEnemy};
 for(int i=0;i<3;++i){CvPlayer& player=GET_PLAYER((PlayerTypes)(i==2?BARBARIAN_PLAYER:demoOwner));CvUnit* unit=player.getUnit(ids[i]);
  values.push_back(player.getNumUnits());values.push_back(player.getNumSelectionGroups());values.push_back(unit?unit->getX():-1);values.push_back(unit?unit->getY():-1);values.push_back(unit?unit->getMoves():-1);values.push_back(unit?unit->getDamage():-1);}
 CvPlot* fog=GC.getMap().plotByIndex(demoFog);const TeamTypes team=GET_PLAYER((PlayerTypes)demoOwner).getTeam();
 values.push_back(fog->isRevealed(team,false));values.push_back(fog->getVisibilityCount(team));values.push_back(fog->getVisibilityDecay(team));
 active->inputFrame=input;return values;
}
int prepareFluidUnitFixture(int kind){
 demoRequire(!pending(),"Demo setup during Fluid");demoOwner=GC.getGame().getActivePlayer();
 demoKind=kind;demoStarted=demoFightStarted=demoPublished=demoTraceAt=0;demoStage=0;demoReleased=false;demoCleanups=0;
 {const char* dir=getenv("FLUID_UNIT_OUTPUT");if(dir){FILE* f=fopen((std::string(dir)+"/native-entity-methods.tsv").c_str(),"w");if(f){DWORD* table=*reinterpret_cast<DWORD**>(originalDll()->getEntityIFace());fprintf(f,"base\t%08lx\n",(DWORD)GetModuleHandle(NULL));for(int i=0;i<26;++i)fprintf(f,"%d\t%08lx\n",i,table[i]);fclose(f);}}}
 CvPlot* origin=NULL;CvPlot* battle=NULL;std::vector<int> route;
 for(int index=0;index<GC.getMap().numPlots()&&!origin;++index){
  CvPlot* candidate=GC.getMap().plotByIndex(index);
  if(candidate->getOwner()!=demoOwner||!GC.getCurrentViewport()->isInViewport(candidate->getX(),candidate->getY(),GC.getVIEWPORT_FOCUS_BORDER()+3))continue;
  if(candidate->isWater()||candidate->isImpassable()||candidate->getNumUnits()||candidate->getPlotCity())continue;
  std::vector<int> parent(GC.getMap().numPlots(),-1);std::queue<int> open;parent[index]=index;open.push(index);
  while(!open.empty()&&!battle){const int at=open.front();open.pop();CvPlot* current=GC.getMap().plotByIndex(at);
   if(stepDistance(candidate->getX(),candidate->getY(),current->getX(),current->getY())>=4){battle=current;break;}
   for(int direction=0;direction<NUM_DIRECTION_TYPES;++direction){CvPlot* p=plotDirection(current->getX(),current->getY(),(DirectionTypes)direction);
    if(!p||!p->isInViewport()||p->isWater()||p->isImpassable()||p->getNumUnits()||p->getPlotCity()||(p->getOwner()!=NO_PLAYER&&p->getOwner()!=demoOwner))continue;
    const int next=GC.getMap().plotNum(p->getX(),p->getY());if(parent[next]>=0)continue;parent[next]=at;open.push(next);}}
  if(battle){origin=candidate;for(int at=GC.getMap().plotNum(battle->getX(),battle->getY());at!=index;at=parent[at])route.push_back(at);std::reverse(route.begin(),route.end());}
 }
 demoRequire(origin!=NULL,"No clear resident demo area");
 const UnitTypes scoutType=(UnitTypes)GC.getInfoTypeForString("UNIT_CLUBMAN"),fighterType=scoutType;
 demoRequire(scoutType!=NO_UNIT&&fighterType!=NO_UNIT,"Demo unit types missing");
 CvUnit* scout=GET_PLAYER((PlayerTypes)demoOwner).initUnit(scoutType,origin->getX(),origin->getY(),UNITAI_EXPLORE,DIRECTION_EAST,0);demoScout=scout->getID();
 // Make two visible steps affordable despite terrain costs in this old save.
 scout->changeExtraMoves(30);scout->changeExtraCombatPercent(1000);demoFighter=demoScout;
 demoRequire(route.size()>=4,"Demo approach is too short");CvPlot* target=GC.getMap().plotByIndex(route[1]);
 demoEnemy=-1; // Spawn after world computation so no AI can kill the fixture first.
 demoTarget=GC.getMap().plotNum(target->getX(),target->getY());demoBattle=GC.getMap().plotNum(battle->getX(),battle->getY());
 demoFog=-1;
 // Keep the approach corridor known: entering an unrevealed tile correctly
 // consumes all remaining movement, even for this fast demonstration unit.
 for(unsigned i=0;i<route.size();++i)GC.getMap().plotByIndex(route[i])->setRevealed(scout->getTeam(),true,false,NO_TEAM,false,true);
 const int sight=scout->visibilityRange(target);
 for(int x=-sight;x<=sight&&demoFog<0;++x)for(int y=-sight;y<=sight&&demoFog<0;++y){CvPlot* p=plotXY(target->getX(),target->getY(),x,y);
  if(p&&p!=battle&&std::find(route.begin(),route.end(),GC.getMap().plotNum(p->getX(),p->getY()))==route.end()&&p->isInViewport()&&stepDistance(origin->getX(),origin->getY(),p->getX(),p->getY())>scout->visibilityRange(origin)&&target->canSeePlot(p,scout->getTeam()))demoFog=GC.getMap().plotNum(p->getX(),p->getY());}
 demoRequire(demoFog>=0,"No demonstrable discovery beyond the scout's initial sight");
 demoFocus(target);demoCaption(L"FLUID DEMO: camera ready. Movement, discovery, then combat.");demoLog("prepared-camera");return demoScout;
}
bool beginFluidUnitFixture(){
 if(GC.getCurrentViewport()->hasPendingAction()||GC.getCurrentViewport()->isSelectionInhibitted()||GC.getCurrentViewport()->isRollingGraphicsBusy())return false;
 CvUnit* scout=GET_PLAYER((PlayerTypes)demoOwner).getUnit(demoScout);demoRequire(scout&&scout->isInViewport(),"Demo scout not resident");
 scout->reloadEntity(true,true);
 originalDll()->getInterfaceIFace()->selectUnit(scout,true,false,false);originalDll()->getInterfaceIFace()->clearSelectedCities();
 demoFocus(GC.getMap().plotByIndex(demoTarget));GET_PLAYER((PlayerTypes)demoOwner).changeEndTurn(true,true);return true;
}
bool inputFluidUnitFixture(){
 demoRequire(inputPresentation()&&diagnosticCalculated,"Demo input outside completed-world presentation");
 // Arrange a visible black frontier only in this disposable scenario, before
 // taking the invariant baseline. The preview itself never changes live fog.
 active->inputFrame=false;CvPlot* fog=GC.getMap().plotByIndex(demoFog);const TeamTypes team=GET_PLAYER((PlayerTypes)demoOwner).getTeam();
 CvPlot* enemyPlot=GC.getMap().plotByIndex(demoBattle);demoRequire(enemyPlot->getNumUnits()==0,"AI occupied the planned enemy plot before the demo");
 CvUnit* enemy=GET_PLAYER(BARBARIAN_PLAYER).initUnit((UnitTypes)GC.getInfoTypeForString("UNIT_CLUBMAN"),enemyPlot->getX(),enemyPlot->getY(),UNITAI_ATTACK,DIRECTION_WEST,0);enemy->setImmobileTimer(100);enemy->setDamage(enemy->maxHitPoints()-1,NO_PLAYER);enemy->reloadEntity(true,true);demoEnemy=enemy->getID();
 {CvPlot* p=fog;
  const int visible=p->getVisibilityCount(team),stolen=p->getStolenVisibilityCount(team);
  if(visible)p->changeVisibilityCount(team,-visible,NO_INVISIBLE,false);
  if(stolen)p->changeStolenVisibilityCount(team,-stolen);
  p->setRevealed(team,false,false,NO_TEAM,false,true);p->setVisibilityDecay(team,7);p->updateFog(false);p->updateVisibility();}
 CvPlot* battlefield=GC.getMap().plotByIndex(demoBattle);if(!battlefield->isVisible(team,false))battlefield->changeVisibilityCount(team,1,NO_INVISIBLE,false);battlefield->setRevealed(team,true,false,NO_TEAM,false,true);
 enemy->reveal();
 demoRequire(battlefield->isVisibleEnemyUnit(GET_PLAYER((PlayerTypes)demoOwner).getUnit(demoScout)),"Prepared opponent is not a visible enemy");
 demoRequire(battlefield->getBestDefender(NO_PLAYER,(PlayerTypes)demoOwner,GET_PLAYER((PlayerTypes)demoOwner).getUnit(demoScout),true)==enemy,"Prepared opponent cannot defend against the demo unit");
 demoRequire(!fog->isVisible(team,false)&&!fog->isRevealed(team,false),"Demo frontier is not black");
 active->inputFrame=true;demoWitness=demoLive();demoStarted=GetTickCount();demoFocus(GC.getMap().plotByIndex(demoTarget));
 demoCaption(L"FLUID: world is buffered. Watch the dark frontier ahead of the scout.");demoLog("fluid-frontier-visible");return true;
}
bool frameFluidUnitFixture(){
 if(!demoStarted||demoReleased)return true;demoRequire(inputPresentation(),"Demo frame lost presentation ownership");demoRequire(demoLive()==demoWitness,"Demo animation changed live units, fog or RNG");
 const DWORD elapsed=GetTickCount()-demoStarted;
 if(GetTickCount()-demoTraceAt>=250){demoTraceAt=GetTickCount();const char* dir=getenv("FLUID_UNIT_OUTPUT");if(dir){FILE* f=fopen((std::string(dir)+"/motion-state.tsv").c_str(),"a");if(f){UnitPreviews::Units::iterator i=active->unitPreview.units.find(std::make_pair(demoOwner,demoScout));if(i!=active->unitPreview.units.end()){UnitMotionPreview& p=i->second;CvPlot* pos=GC.getMap().plotByIndex(p.position);fprintf(f,"%lu\t%d\t%d\t%d\t%u\t%u\t%d\t%d\t%d\t%d\t%d\t%d\t%p\n",GetTickCount(),demoStage,pos->getX(),pos->getY(),p.next,(unsigned)p.path.size(),p.moving,p.fighting,p.combatPlot,p.actor->getX(),p.actor->getY(),p.actor->getGroup()->isBusy(),p.actor->getEntity());}fclose(f);}}}
 if(demoStage==0&&elapsed>=5000){CvPlot* p=GC.getMap().plotByIndex(demoTarget);CvMessageControl::getInstance().sendPushMission(demoScout,MISSION_MOVE_TO,p->getX(),p->getY(),0,false);
  demoStage=1;demoCaption(L"FLUID 1/3: scout movement is animation in the buffer.");demoLog("movement-buffered");}
 if(demoStage==1){UnitPreviews::Units::iterator i=active->unitPreview.units.find(std::make_pair(demoOwner,demoScout));demoRequire(i!=active->unitPreview.units.end(),"Demo movement preview missing");
  CvUnit* real=GET_PLAYER((PlayerTypes)demoOwner).getUnit(demoScout);demoRequire(i->second.actor->isGroupHead()&&i->second.actor->getGroup()->getUnitIndex(i->second.actor,GC.getUNIT_MULTISELECT_MAX())==0&&i->second.actor->getGroup()!=real->getGroup()&&i->second.actor->getEntity()!=real->getEntity()&&i->second.actor->getID()!=real->getID(),"Graphics identity/group/entity is shared or missing its native movement index");
  if(demoKind==0&&elapsed>=5250&&i->second.moving){demoReleased=true;InterlockedExchange(&diagnosticHoldReleased,1);demoLog("release-fluid-mid-move");return true;}
  if(!i->second.moving&&i->second.next==i->second.path.size()){
   demoRequire(previewPlotRevealed(*GC.getMap().plotByIndex(demoFog),GET_PLAYER((PlayerTypes)demoOwner).getTeam()),"Demo scout did not discover the black frontier");
   demoRequire(i->second.remaining>0,"Discovery exhausted movement before the approach");
   demoStage=2;demoCaption(L"FLUID 2/3: terrain discovered in the preview; live map still unchanged.");demoLog("map-discovered-in-buffer");}}
 if(demoStage==2&&elapsed>=21000){CvPlot* p=GC.getMap().plotByIndex(demoBattle);demoFocus(p);CvMessageControl::getInstance().sendPushMission(demoFighter,MISSION_MOVE_TO,p->getX(),p->getY(),0,true);
  demoStage=3;demoCaption(L"FLUID 3/3: the SAME unit approaches the enemy, then fights. Result waits for merge.");demoLog("approach-buffered-camera");}
 if(demoStage==3){UnitMotionPreview& p=active->unitPreview.units.find(std::make_pair(demoOwner,demoScout))->second;
  if(p.fighting&&!demoFightStarted){demoRequire(p.next>=1&&p.actor->isGroupHead()&&p.defender&&p.defender->isGroupHead(),"Combat started without an isolated moving approach");demoFightStarted=GetTickCount();demoLog("combat-after-approach");}
  if(demoFightStarted&&elapsed>=38000&&GetTickCount()-demoFightStarted>=6000){demoRequire(active->queued==2&&active->executed==0,"Demo commands escaped the FIFO");demoReleased=true;InterlockedExchange(&diagnosticHoldReleased,1);demoLog("release-fluid");}}
 return true;
}
void verifyFluidUnitFixtureCleanup(){if(demoReleased&&!active->unitPreview.units.empty()){++demoCleanups;demoRequire(demoCleanups==1&&demoLive()==demoWitness,"Demo merge cleanup repeated or live world changed early");if(demoKind==0){UnitMotionPreview& p=active->unitPreview.units.find(std::make_pair(demoOwner,demoScout))->second;demoRequire(p.moving&&(LONG)(GetTickCount()-p.until)<0,"Fluid did not finish inside a movement step");}demoLog("cleanup-once");}}
int reportFluidUnitFixture(){
 if(!demoReleased||pending())return 0;
 const unsigned expected=demoKind==0?1:2;
 demoRequire(active->executed==expected&&active->unitPreview.units.empty()&&demoCleanups==1,"Demo publication incomplete");
 demoRequire(pump()&&pump()&&active->executed==expected&&demoCleanups==1,"Demo publication repeated");
 demoRequire(graphicalObjects.empty(),"Graphical identity registry survived publication");
 CvUnit* real=GET_PLAYER((PlayerTypes)demoOwner).getUnit(demoScout);demoRequire(real&&real->isGroupHead()&&CvUnit::isRealEntity(real->getEntity()),"Real unit/model/head disappeared after merge");
 if(!demoPublished){demoPublished=GetTickCount();demoLog("published-await-real-combat");}
 if(GetTickCount()-demoPublished<4000)return 0;
 if(demoKind==0){if(real->plot()!=GC.getMap().plotByIndex(demoTarget))return 0;}else if(!real->isMadeAttack()||real->isFighting()||real->plot()!=GC.getMap().plotByIndex(demoBattle))return 0;
 demoFocus(real->plot());
 demoCaption(L"FLUID FINISHED: buffer merged once. Real movement and combat now resolve.");demoLog(demoKind==0?"PASS-one-command-one-merge":"PASS-two-commands-one-merge");return 1;
}
}
