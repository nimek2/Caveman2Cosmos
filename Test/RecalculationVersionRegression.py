"""Actual recalc metadata I/O, popup policy and completion gate; no game needed."""
from NativeRegression import ROOT, function, compile_and_run

init = (ROOT/'Sources/CvInitCore.cpp').read_text('latin1')
game = (ROOT/'Sources/CvGame.cpp').read_text('latin1')
popup = (ROOT/'Sources/CvDLLButtonPopup.cpp').read_text('latin1')
read = function(init, 'void CvInitCore::read(FDataStreamBase*')
write = function(init, 'void CvInitCore::write(FDataStreamBase*')
reset = function(init, 'void CvInitCore::resetGame()')
copy = function(init, 'void CvInitCore::resetGame(CvInitCore *')
recalc = function(game, 'void CvGame::recalculateModifiers()')
fresh = function(game, 'void CvGame::onFinalInitialized(')
assert read.index('readRecalculationState(wrapper)') > read.rindex('WRAPPER_READ(')
assert read.index('readRecalculationState(wrapper)') < read.index('WRAPPER_READ_OBJECT_END(wrapper)')
assert write.index('writeRecalculationState(wrapper)') > write.rindex('WRAPPER_WRITE(')
assert write.index('writeRecalculationState(wrapper)') < write.index('WRAPPER_WRITE_OBJECT_END(wrapper)')
assert 'wrapper.reset(true)' in write and 'wrapper.reset(false)' not in write
assert 'finishRecalculation' not in write and 'complete(' not in write
assert 'finishRecalculation(true)' in reset
assert 'm_recalculationState = pSource->m_recalculationState;' in copy
assert 'if (bNewGame)\n\t{\n\t\t// A fresh world' in fresh
assert recalc.index('beginRecalculation()') < recalc.index('m_bRecalculatingModifiers = true')
assert recalc.index('finishRecalculation(') > recalc.index('RoadConnectivity::rebuild()')
assert recalc.index('finishRecalculation(') > recalc.index('Cy::call_optional(')
if 'rebuildRouteReachCache' in recalc:
    assert recalc.index('finishRecalculation(') > recalc.index('rebuildRouteReachCache')
completion = recalc[recalc.index('// Publish completion'):recalc.rindex('}')]
handler = function(popup, 'case BUTTONPOPUP_MODIFIER_RECALCULATION:')
methods = '\n'.join(function(init, sig) for sig in (
    'void CvInitCore::readRecalculationState(',
    'void CvInitCore::writeRecalculationState(',
    'bool CvInitCore::isRecalculationRequired()',
    'void CvInitCore::beginRecalculation()',
    'void CvInitCore::finishRecalculation(',
    'void CvInitCore::checkVersions()'))
fixture = r'''
#include <cassert>
#include <cstdio>
#include <map>
#include <vector>
#include <utility>
#include <string>
#include <stdexcept>
#include "ModifierRecalculationState.h"
#define FAssert(x) assert(x)
#define WRAPPER_READ_DECORATED(w,c,v,n) (w).Read(c "::" n,v)
#define WRAPPER_WRITE_DECORATED(w,c,v,n) (w).Write(c "::" n,v)
typedef int PlayerTypes;
const int NO_PLAYER=-1, BUTTONPOPUP_MODIFIER_RECALCULATION=7;
struct CvTaggedSaveFormatWrapper {
 bool tagged;int reads;size_t cursor=0;std::map<std::string,unsigned int> values;
 std::vector<std::pair<std::string,unsigned int> > records;
 CvTaggedSaveFormatWrapper(bool tagged_=true):tagged(tagged_),reads(0){}
 bool isUsingTaggedFormat()const{return tagged;}
 template<class T>void Read(const char* name,T* value){
  assert(tagged);++reads;
  if(cursor<records.size()&&records[cursor].first==name)*value=(T)records[cursor++].second;
 }
 template<class T>void Write(const char* name,T value){assert(tagged);values[name]=(unsigned int)value;records.push_back({name,(unsigned int)value});}
};
struct CvInitCore {
 static unsigned int m_uiAssetCheckSum,m_uiSavegameAssetCheckSum;
 ModifierRecalculation::State m_recalculationState;
 void readRecalculationState(CvTaggedSaveFormatWrapper&);
 void writeRecalculationState(CvTaggedSaveFormatWrapper&);
 bool isRecalculationRequired()const;
 void beginRecalculation();void finishRecalculation(bool);void checkVersions();
};
unsigned int CvInitCore::m_uiAssetCheckSum=100,CvInitCore::m_uiSavegameAssetCheckSum=100;
struct CvPlayer {bool alive=true,human=true;bool isAlive()const{return alive;}bool isHumanPlayer()const{return human;}} player;
#define GET_PLAYER(p) player
struct Game {int activePlayer=0;int getActivePlayer()const{return activePlayer;}} game;
struct Globals {CvInitCore* core;Game& getGame(){return game;}CvInitCore& getInitCore(){return *core;}} GC;
struct CvPopupInfo {int type;CvPopupInfo(int t):type(t){}};
struct Interface {
 int offered=0;
 void addPopup(CvPopupInfo* info,int p,bool front,bool immediate){assert(info->type==BUTTONPOPUP_MODIFIER_RECALCULATION&&p==0&&!front&&immediate);++offered;delete info;}
} ui;
struct DLL {int failures=0;Interface* getInterfaceIFace(){return &ui;}void logMsg(const char*,const char*){++failures;}} dll,*gDLL=&dll;
struct PopupReturn {int clicked;int getButtonClicked()const{return clicked;}};
struct CvMessageControl {int sent=0;static CvMessageControl& getInstance(){static CvMessageControl c;return c;}void sendRecalculateModifiers(){++sent;}};
'''
fixture += methods + '\n'
fixture += 'void finishProductionRebuild(bool buildingsSettled,bool pythonModifiersRestored){'+completion+'}\n'
fixture += 'void answer(PopupReturn* pPopupReturn){switch(BUTTONPOPUP_MODIFIER_RECALCULATION){'+handler+'}}\n'
checks = r'''
void offer(CvInitCore& core,bool expected){ui.offered=0;core.checkVersions();assert(ui.offered==(expected?1:0));}
CvTaggedSaveFormatWrapper save(CvInitCore& core){
 CvTaggedSaveFormatWrapper wrapper;
 // The existing build-provenance checksum is deliberately independent.
 wrapper.Write("CvInitCore::m_uiSavegameAssetCheckSum",CvInitCore::m_uiAssetCheckSum);
 wrapper.Write("CvInitCore::m_eType",42);
 core.writeRecalculationState(wrapper);return wrapper;
}
void load(CvInitCore& core,CvTaggedSaveFormatWrapper& wrapper){
 wrapper.Read("CvInitCore::m_uiSavegameAssetCheckSum",&CvInitCore::m_uiSavegameAssetCheckSum);
 int gameType=0;wrapper.Read("CvInitCore::m_eType",&gameType);assert(gameType==42);
 core.readRecalculationState(wrapper);
}
int main(){
 CvInitCore core;GC.core=&core;
 core.finishRecalculation(true);assert(!core.isRecalculationRequired());offer(core,false);
 // Both old tagged and positional saves require the one-time repair, even
 // after loading a clean game in the same process. Positional data is untouched.
 for(int tagged=0;tagged<2;++tagged){
  CvTaggedSaveFormatWrapper legacy(tagged!=0);core.finishRecalculation(true);
  core.readRecalculationState(legacy);assert(core.isRecalculationRequired());
  assert(legacy.reads==(tagged?2:0));offer(core,true);
  for(int cycle=0;cycle<32;++cycle){
   PopupReturn no{0};answer(&no);assert(CvMessageControl::getInstance().sent==0);
   CvTaggedSaveFormatWrapper persisted=save(core);CvInitCore next;load(next,persisted);
   assert(next.isRecalculationRequired());core=next;
  }
 }
 // Yes/No/close route through the actual popup handler. Sending a request
 // alone must never acknowledge work which has not yet completed.
 for(int clicked=-1;clicked<=2;++clicked){
  int before=CvMessageControl::getInstance().sent;PopupReturn result{clicked};answer(&result);
  assert(CvMessageControl::getInstance().sent==before+(clicked==1));
  assert(core.isRecalculationRequired());
 }
 for(int settled=0;settled<2;++settled)for(int python=0;python<2;++python){
  core.finishRecalculation(true);core.beginRecalculation();
  finishProductionRebuild(settled!=0,python!=0);
  assert(core.isRecalculationRequired()!=bool(settled&&python));
  auto persisted=save(core);CvInitCore reloaded;load(reloaded,persisted);
  assert(reloaded.isRecalculationRequired()==core.isRecalculationRequired());
 }
 // An interrupted manual rebuild also invalidates a previously clean world.
 core.finishRecalculation(true);
 try{core.beginRecalculation();throw std::runtime_error("interrupted");}catch(const std::runtime_error&){}
 assert(core.isRecalculationRequired());core.finishRecalculation(true);
 // Changing XML while declining and saving repeatedly retains the OLD applied
 // checksum, even though build provenance is rewritten to the NEW checksum.
 CvInitCore::m_uiAssetCheckSum=200;assert(core.isRecalculationRequired());
 for(int cycle=0;cycle<32;++cycle){
  auto persisted=save(core);assert(persisted.values["CvInitCore::m_uiSavegameAssetCheckSum"]==200);
  assert(persisted.values["CvInitCore::recalculatedAssetCheckSum"]==100);
  CvInitCore reloaded;load(reloaded,persisted);assert(reloaded.isRecalculationRequired());core=reloaded;
 }
 CvInitCore::m_uiAssetCheckSum=100;assert(!core.isRecalculationRequired());
 CvInitCore::m_uiAssetCheckSum=200;core.beginRecalculation();finishProductionRebuild(true,true);
 assert(!core.isRecalculationRequired());
 // Repeated DLL/performance-only updates with unchanged definitions/version
 // leave the completed metadata valid across ordinary saves and reloads.
 for(int cycle=0;cycle<32;++cycle){auto persisted=save(core);CvInitCore reloaded;load(reloaded,persisted);assert(!reloaded.isRecalculationRequired());core=reloaded;}
 // The repair version is checked independently of XML. Future/mismatched
 // repair versions are not silently treated as the current implementation.
 core.m_recalculationState.completedVersion=ModifierRecalculation::CURRENT_VERSION+1;
 assert(core.isRecalculationRequired());
 // Popup eligibility does not erase the pending state for AI/dead/no player.
 for(int active=-1;active<=0;++active)for(int alive=0;alive<2;++alive)for(int human=0;human<2;++human){
  game.activePlayer=active;player.alive=alive!=0;player.human=human!=0;
  offer(core,active==0&&alive&&human);assert(core.isRecalculationRequired());
 }
 // An older sequential tagged reader can read all its known fields and
 // skip the metadata suffix on ReadEndObject without losing ordinary data.
 auto savedForOldReader=save(core);unsigned int provenance=0;int gameType=0;
 savedForOldReader.Read("CvInitCore::m_uiSavegameAssetCheckSum",&provenance);
 savedForOldReader.Read("CvInitCore::m_eType",&gameType);
 assert(gameType==42&&savedForOldReader.cursor==2&&savedForOldReader.records.size()==4);
 // Completion is per setup object; it must not clear another world's pending repair.
 CvInitCore other;core.finishRecalculation(true);assert(!core.isRecalculationRequired()&&other.isRecalculationRequired());
 puts("PASS actual recalc version metadata: legacy tagged/positional migration; persistent No/save/reload; XML baseline; performance-only reloads; popup Yes/No/close and eligibility; native/Python failure and interruption; per-world state");
}
'''
compile_and_run(fixture+checks, 'RecalculationVersionRegression')
print('PASS production wiring: appended setup state, setup copy/reset, new-game baseline, all save paths tagged, completion after final restoration')
