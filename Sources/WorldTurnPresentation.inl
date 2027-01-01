#pragma once
#include "CvInfos.h"
#include "CvDiploParameters.h"
#include "CvGameTextMgr.h"
#include "CvPopupInfo.h"
#include "WorldTurnPopup.h"
#include "CvUnit.h"
#include "CvCity.h"
#include "CvDLLPythonIFaceBase.h"
#include "WorldTurnCitizens.inl"
#include "WorldTurnUnits.inl"
namespace WorldTurn {
bool bufferDiplomacy(CvDiploParameters* params,int owner){
 if(!holdPopups() || !active->planning || !active->unitPreview.enabled || !active->planningHuman
    || owner!=active->owner || !params->getAIContact())return false;
 const PlayerTypes other=params->getWhoTalkingTo();
 if(other<0 || other>=MAX_PC_PLAYERS || other==owner)return false;
 const bool war=params->getDiploComment()==GC.getAI_DIPLOCOMMENT_DECLARE_WAR();
 struct Contact : Call {
  CvDiploParameters* params;
  PlayerTypes human;
  Contact(CvDiploParameters* p,PlayerTypes h):params(p),human(h){}
  ~Contact(){delete params;}
  void execute(){
   if(GC.getGame().getActivePlayer()!=human || !GET_PLAYER(human).isAlive() || !GET_PLAYER(params->getWhoTalkingTo()).isAlive())return;
   const bool declaration=inputPresentation() && params->getDiploComment()==GC.getAI_DIPLOCOMMENT_DECLARE_WAR();
   if(declaration){
    active->warLeader=params->getWhoTalkingTo();
    active->awaiting=State::WAR;
   }
   CvDiploParameters* contact=params;
   params=NULL;
   originalDll()->beginDiplomacy(contact,human);
   logPopupFlow(declaration?"native-war":"native-diplomacy");
  }
 };
 Call* call=new Contact(params,(PlayerTypes)owner);
 queuePopup(call,"player::beginDiplomacy");
 // Interactive contacts stay in the normal post-turn queue.
 if(war){
  active->decisions[call]=NULL;
  active->refreshDecisions=true;
 }
 MT_ADD(fluidOfferQueued,1);
 return true;
}

bool deferPlayerPopup(CvPopupInfo* info,int owner,bool front){
 if(!holdPopups())return false;
 const bool research=info->getButtonPopupType()==BUTTONPOPUP_CHOOSETECH;
 const bool eligible=active->unitPreview.enabled && active->planningHuman && active->owner==owner;
 if(research && !eligible)return false;
 struct Owned:Call{
  CvPopupInfo* info;int owner;bool front;
  Owned():info(NULL){}~Owned(){delete info;}
  void execute(){
   CvPopupInfo* value=info;info=NULL;
   if(inputPresentation() || value->getButtonPopupType()==BUTTONPOPUP_CHOOSETECH)
    originalDll()->getInterfaceIFace()->addPopup(value,(PlayerTypes)owner,inputPresentation(),front);
   else GET_PLAYER((PlayerTypes)owner).addPopup(value,front);
  }
 };
 Owned* call=new Owned;call->info=info;call->owner=owner;call->front=front;
 queuePopup(call,"player::addPopup");
 if(eligible && (research || info->getButtonPopupType()==BUTTONPOPUP_EVENT)){
  active->decisions[call]=info;
  active->refreshDecisions=true;
 }
 return true;
}

// The EXE may build a popup on a later frame than addPopup(). Do not
// send that same decision through the end-of-world queue a second time.
bool launchDecision(CvPopup* popup){
 if(!active || !active->unitPreview.enabled || !active->planningHuman || !active->planning
    || onWorker() || active->awaiting==State::WAR || (!active->popupPublishing && !active->waiting()))return false;
 originalDll()->getInterfaceIFace()->popupLaunch(popup,false,POPUPSTATE_IMMEDIATE);
 logPopupFlow("planning-launch");
 return true;
}

// Publish one already-triggered private decision with the worker parked.
// Cross-player events and arbitrary Python callbacks retain the
// normal end-of-world ordering. Never roll for a second event here.
void presentDecision(){
 State& s=*active;
 CvDLLInterfaceIFaceBase* ui=originalDll()->getInterfaceIFace();
 if(!s.planning || s.awaiting==State::WAR || s.popupPublishing || !ownerValid() || originalDll()->isDiplomacy())return;
 if(blockingPopup() || (s.waiting() && ui->isPopupQueued()))return;
 CvPlayer& player=GET_PLAYER((PlayerTypes)s.owner);
 for(size_t i=0;i<s.popups.size();++i){
  Call* call=s.popups[i];
  std::map<Call*,CvPopupInfo*>::iterator item=s.decisions.find(call);
  if(item==s.decisions.end())continue;
  CvPopupInfo* info=item->second;
  if(!info){
   s.decisions.erase(item);
   s.popups.erase(s.popups.begin()+i);
   s.publishPopup(call,State::NONE);
   return;
  }
  const bool research=info->getButtonPopupType()==BUTTONPOPUP_CHOOSETECH;
  bool stale=false;
  if(research){
   stale=info->getData1()==0 && player.getCurrentResearch()!=NO_TECH;
  }else{
   const EventTriggeredData* data=player.getEventTriggered(info->getData1());
   if(!data || data->m_eTrigger==NO_EVENTTRIGGER)stale=true;
   else{
    const CvEventTriggerInfo& trigger=GC.getEventTriggerInfo(data->m_eTrigger);
    if(trigger.isGlobal() || trigger.isTeam() || trigger.isPickPlayer()
       || data->m_eOtherPlayer!=NO_PLAYER || (data->m_iCityId>=0 && !player.getCity(data->m_iCityId)))continue;
   }
  }
  s.decisions.erase(item);
  s.popups.erase(s.popups.begin()+i);
  if(stale){delete call;++s.popupDropped;return;}
  State::Wait kind=State::DIALOG;
  if(research && info->getData1()==0)kind=State::RESEARCH;
  s.publishPopup(call,kind);
  logPopupFlow(research?"planning-tech":"planning-event");
  return;
 }
}
static int inputSelectionOwner=-1,inputSelectionUnit=-1;
// IDs, never city pointers, may survive between two presentation frames.
static int productionChoice=-1;
static bool advanceChoice=false;
void rememberInputSelection(int owner){
 CvUnit* unit=originalDll()->getInterfaceIFace()->getHeadSelectedUnit();
 inputSelectionOwner=owner;inputSelectionUnit=unit&&unit->getOwner()==owner?unit->getID():-1;
}
bool previewCityMessage(CvMessageData* message){
 const bool push=message->getType()==GAMEMESSAGE_PUSH_ORDER;
 if(!push&&message->getType()!=GAMEMESSAGE_POP_ORDER)return false;
 CvNetPushOrder* add=push?static_cast<CvNetPushOrder*>(message):NULL;
 CvNetPopOrder* remove=push?NULL:static_cast<CvNetPopOrder*>(message);
 const int owner=push?add->planningPlayer():remove->planningPlayer();
 const int id=push?add->planningCity():remove->planningCity();
 if(owner!=active->owner)return true;
 CvCity* city=GET_PLAYER((PlayerTypes)owner).getCity(id);
 if(!city)return true;
 active->cityPreview.capture(owner,id,city->getOrderQueueForRead());
 if(push){
  const int data=add->planningData();const bool save=add->planningAlt();
  OrderData order;
  switch(add->planningOrder()){
   case ORDER_TRAIN:
    if(data<0||data>=GC.getNumUnitInfos())return true;
    order=OrderData::createUnitOrder((UnitTypes)data,GC.getUnitInfo((UnitTypes)data).getDefaultUnitAIType(),0xFFFF,0,(UnitAITypes)0xFF,save);break;
   case ORDER_CONSTRUCT:
    if(data<0||data>=GC.getNumBuildingInfos())return true;
    order=OrderData::createBuildingOrder((BuildingTypes)data,save);break;
   case ORDER_CREATE:
    if(data<0||data>=GC.getNumProjectInfos())return true;
    order=OrderData::createProjectOrder((ProjectTypes)data,save);break;
   case ORDER_MAINTAIN:
    if(data<0||data>=GC.getNumProcessInfos())return true;
    order=OrderData::createProcessOrder((ProcessTypes)data,save);break;
   case ORDER_LIST: order=OrderData(ORDER_LIST,data,0,save);break;
   default:return true;
  }
  if(!active->view.choosingProduction && active->unitPreview.enabled && id==productionChoice && !city->getNumOrdersQueued()
     && !add->planningShift() && !add->planningCtrl() && !save){
   advanceChoice=true;
   active->refreshDecisions=true;
  }
  active->cityPreview.push(owner,id,order,!(add->planningShift()||add->planningCtrl()),add->planningShift());
 }else active->cityPreview.pop(owner,id,remove->planningIndex());
 CvDLLInterfaceIFaceBase* ui=originalDll()->getInterfaceIFace();
 ui->setDirty(InfoPane_DIRTY_BIT,true);ui->setDirty(CityScreen_DIRTY_BIT,true);ui->setDirty(SelectionButtons_DIRTY_BIT,true);
 return true;
}
static void reserveOne(CvUnit& unit,UnitTypes target,int data)
{
 State& s=*active;
 const int id=unit.getID();
 if(s.upgrades.count(id) || s.unitPreview.units.count(std::make_pair(s.owner,id))
    || unit.isDelayedDeath() || !unit.getGroup() || unit.getGroup()->isBusy()
    || !unit.canUpgrade(target,false))return;
 s.upgrades[id]=target;
 s.reservedGold+=unit.upgradePrice(target);
 s.messages.push_back(new CvNetDoCommand((PlayerTypes)s.owner,id,COMMAND_UPGRADE,target,data,false));
 ++s.queued;
 s.refreshDecisions=true;
}
bool reserveUpgrade(CvNetDoCommand& command)
{
 if(command.planningCommand()!=COMMAND_UPGRADE || command.planningPlayer()!=active->owner)return false;
 CvPlayer& player=GET_PLAYER(command.planningPlayer());
 CvUnit* unit=player.getUnit(command.planningUnit());
 const UnitTypes target=(UnitTypes)command.planningData1();
 if(!unit || target<0 || target>=GC.getNumUnitInfos())return true;
 if(command.planningAll() && GC.getCommandInfo(COMMAND_UPGRADE).getAll()){
  // Snapshot only currently eligible IDs. Replaying a blanket Alt command
  // would also charge for units created after the player's choice.
  const UnitTypes type=unit->getUnitType();
  foreach_(CvUnit* other,player.units())
   if(other->getUnitType()==type)reserveOne(*other,target,command.planningData2());
 }else reserveOne(*unit,target,command.planningData2());
 if(active->refreshDecisions){
  CvDLLInterfaceIFaceBase* ui=originalDll()->getInterfaceIFace();
  ui->setDirty(GameData_DIRTY_BIT,true);
  ui->setDirty(UnitInfo_DIRTY_BIT,true);
  ui->setDirty(InfoPane_DIRTY_BIT,true);
  ui->setDirty(SelectionButtons_DIRTY_BIT,true);
 }
 return true;
}
void previewMessage(CvMessageData* message){
 if(active->unitPreview.enabled && previewUnitMessage(message))return;
 if(previewCitizenMessage(message)){
  const CvNetDoTask* task=static_cast<const CvNetDoTask*>(message);
  if(active->unitPreview.enabled && task->planningTask()==TASK_CHANGE_SPECIALIST && task->planningPlayer()==active->owner){
   CvCity* city=GET_PLAYER(task->planningPlayer()).getCity(task->planningCity());
   const int type=task->planningData1();
   if(city && !city->isCitizensAutomated() && type>=0 && type<GC.getNumSpecialistInfos())
    active->specialistTargets[message]=city->getSpecialistCount((SpecialistTypes)type);
  }
  return;
 }
 if(previewCityMessage(message))return;
 if(message->getType()!=GAMEMESSAGE_DO_COMMAND)return;
 CvNetDoCommand* command=static_cast<CvNetDoCommand*>(message);
 if(command->planningPlayer()!=active->owner||command->planningCommand()!=COMMAND_PROMOTION||command->planningAll()||command->planningData2()>=0)return;
 const int promotion=command->planningData1();
 if(promotion<0||promotion>=GC.getNumPromotionInfos())return;
 CvUnit* unit=GET_PLAYER((PlayerTypes)active->owner).getUnit(command->planningUnit());
 if(!unit||!unit->canPromote((PromotionTypes)promotion,-1)||GC.getPromotionInfo((PromotionTypes)promotion).isLeader())return;
 active->preview.add(active->owner,unit->getID(),promotion,unit->getRetrainsAvailable()==0);
 // Input may arrive during the normal EXE frame while the worker remains
 // parked. Invalidate the usual panels without entering a nested update.
 CvDLLInterfaceIFaceBase* ui=originalDll()->getInterfaceIFace();
 ui->setDirty(UnitInfo_DIRTY_BIT,true);ui->setDirty(InfoPane_DIRTY_BIT,true);ui->setDirty(SelectionButtons_DIRTY_BIT,true);ui->setDirty(PlotListButtons_DIRTY_BIT,true);
}
// Called while the EXE still owns the input frame, including when a dialog
// was dismissed without another mouse event. Never poll the UI on the worker.
bool cityChoiceClosed(){
 if(!active->unitPreview.enabled || !advanceChoice || GC.getCurrentViewport()->hasPendingAction())return false;
 CvDLLInterfaceIFaceBase* ui=originalDll()->getInterfaceIFace();
 if(blockingPopup() || originalDll()->isDiplomacy())return false;
 const CvCity* selected=ui->getHeadSelectedCity();
 if(ui->getHeadSelectedUnit() || (selected && (selected->getOwner()!=active->owner || selected->getID()!=productionChoice))){
  advanceChoice=false; // Respect a new manual selection.
  return false;
 }
 return !selected && !ui->isCityScreenUp();
}
void prepareInputPresentation(CvCity* choice){
 CvDLLInterfaceIFaceBase* ui=originalDll()->getInterfaceIFace();
 const bool first=active->unitPreview.enabled && active->inputFrames==1;
 bool advance=false;
 if(first){
  productionChoice=-1;
  advanceChoice=false;
  ui->setDirty(GameData_DIRTY_BIT,true);
  ui->setDirty(ResearchButtons_DIRTY_BIT,true);
  ui->setDirty(MiscButtons_DIRTY_BIT,true);
  prepareUnitCycle(inputSelectionOwner==active->owner ? inputSelectionUnit : -1);
 }
 if(cityChoiceClosed()){
  advanceChoice=false;
  const CvCity* city=GET_PLAYER((PlayerTypes)active->owner).getCity(productionChoice);
  advance=city && city->getNumOrdersQueued()>0;
 }
 if(first || advance){
  productionChoice=-1;
  // Prefer a local empty queue. Keep the completed city as a fallback
  // instead of switching viewports before the first interactive frame.
  if(!choice || !choice->isInViewport()){
   foreach_(CvCity* city,GET_PLAYER((PlayerTypes)active->owner).cities()){
    if(city->getNumOrdersQueued() || city->isProductionAutomated() || city->isDisorder())continue;
    if(!choice)choice=city;
    if(city->isInViewport()){choice=city;break;}
   }
  }
 }
 if(choice){
  productionChoice=choice->getID();
  // Use the same city selection as CONTROL_ENDTURN. The HUD opens its
  // production chooser when the selected player's queue is empty.
  inputSelectionUnit=-1;
  ui->clearSelectionList();
  ui->clearSelectedCities();
  if(getBugOptionBOOL("CityScreen__FullCityScreenOnEmptyBuildQueue",false))ui->selectCity(choice,true);
  else{
   // SET_LOOKAT selects a remote city once the viewport is ready.
   if(!active->unitPreview.enabled || choice->isInViewport())ui->addSelectedCity(choice,false);
   GC.getCurrentViewport()->bringIntoView(choice->getX(),choice->getY(),NULL,false,false,true,true);
   active->cityTransition=active->unitPreview.enabled && (early ? GC.getCurrentViewport()->isSelectionInhibitted()
       : active->view.choosingProduction && GC.getCurrentViewport()->hasPendingAction());
  }
  ui->setDirty(MiscButtons_DIRTY_BIT,true);
  ui->setDirty(CityScreen_DIRTY_BIT,true);
  return;
 }
 if(first || advance){
  inputSelectionUnit=-1;
  cycleUnitInput(true,false,true);
  return;
 }
 if(!ui->getHeadSelectedUnit()&&inputSelectionOwner==active->owner&&inputSelectionUnit>=0){
  CvUnit* unit=GET_PLAYER((PlayerTypes)inputSelectionOwner).getUnit(inputSelectionUnit);
  if(CvUnit::isValidCommandUnit(unit))ui->selectUnit(unit,true,false,false);
 }
}
void redrawInputPresentation(){
 CvDLLInterfaceIFaceBase* ui=originalDll()->getInterfaceIFace();
 ui->setDirty(UnitInfo_DIRTY_BIT,true);ui->setDirty(InfoPane_DIRTY_BIT,true);ui->setDirty(SelectionButtons_DIRTY_BIT,true);ui->setDirty(PlotListButtons_DIRTY_BIT,true);
 // Existing native/Python main-interface redraw, with the worker stopped and
 // simulation re-entry blocked by rpcDepth/pending. No Python worker thread.
 CyArgsList args;args.add(99); // CvScreenEnums.MAIN_INTERFACE in this pinned tree.
 if(!originalDll()->getPythonIFace()->callFunction("CvScreensInterface","forceScreenRedraw",args.makeFunctionArgs()))throw std::runtime_error("Buffered-input interface redraw failed");
 originalDll()->callUpdater();
}
}
