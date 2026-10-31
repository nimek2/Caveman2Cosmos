"""Compile the production legacy-save offer, popup and answer handlers."""
from pathlib import Path
import re, sys
W=Path(__file__).resolve().parents[1]
out=Path(sys.argv[1])
def read(path):return (W/path).read_bytes().decode('latin-1')
def function(text,sig):
    start=text.index(sig);at=text.index('{',start);end=at+1;depth=1
    while depth:depth+=(text[end]=='{')-(text[end]=='}');end+=1
    return text[start:end]
core=read('Sources/CvInitCore.cpp');popup=read('Sources/CvDLLButtonPopup.cpp')
read_option=function(core,'void CvInitCore::readDoctrinePromotionsOption(')
offer=function(core,'void CvInitCore::checkDoctrinePromotionsOption(')
launch=function(popup,'bool CvDLLButtonPopup::launchMilitaryDoctrinesMigrationPopup(')
answer=re.search(r'case BUTTONPOPUP_MILITARY_DOCTRINES_MIGRATION:\s*\{(.*?)\n\s*break;\s*\}',popup,re.S).group(1)
for token in ['m_bDoctrinePromotionsMissingFromSave = false;', 'm_bDoctrinePromotionsMissingFromSave = pSource->m_bDoctrinePromotionsMissingFromSave;']:assert token in core
assert 'checkDoctrinePromotionsOption();' in read('Sources/CvGame.cpp')
assert 'return launchMilitaryDoctrinesMigrationPopup(pPopup, info);' in popup
enums=read('Sources/CvEnums.h');assert re.search(r'BUTTONPOPUP_RAIL_ROAD_REVOLUTION_MIGRATION,\s*BUTTONPOPUP_MILITARY_DOCTRINES_MIGRATION,\s*NUM_BUTTONPOPUP_TYPES',enums)
for key in re.findall(r'"(TXT_KEY_[A-Z_]+)"',launch):
    if 'MILITARY_DOCTRINES' in key:assert '<Tag>'+key+'</Tag>' in read('Assets/XML/GameText/DoctrinePromotions_CIV4GameText.xml')
stub=r'''
#include <cassert>
#include <cstdio>
#include <vector>
typedef int PlayerTypes;typedef int GameOptionTypes;
const int GAMEOPTION_COMBAT_MILITARY_DOCTRINES=1,REMAPPED_CLASS_TYPE_GAMEOPTIONS=0,NO_PLAYER=-1;
const int BUTTONPOPUP_MILITARY_DOCTRINES_MIGRATION=77,InfoPane_DIRTY_BIT=1,SelectionButtons_DIRTY_BIT=2,WIDGET_GENERAL=0,POPUPSTATE_IMMEDIATE=0;
struct CvTaggedSaveFormatWrapper{bool tagged,present;bool isUsingTaggedFormat(){return tagged;}bool hasSavedClassEnumValue(int,int){return present;}};
struct Game{bool on,network;int active,changes;Game():on(false),network(false),active(0),changes(0){}bool isOption(int){return on;}bool isNetworkMultiPlayer(){return network;}int getActivePlayer(){return active;}void setOption(int,bool value){on=value;++changes;}};
struct Globals{Game game;Game&getGame(){return game;}}GC;
struct Player{bool alive,human;Player():alive(true),human(true){}bool isAlive(){return alive;}bool isHumanPlayer(){return human;}}player;
#define GET_PLAYER(p) ::player
struct CvPopupInfo{int type;CvPopupInfo(int value=0):type(value){}};
struct CvPopup{};
struct Return{int button;int getButtonClicked(){return button;}};
struct Interface{int queued,dirty,launched;std::vector<int>buttons;Interface():queued(0),dirty(0),launched(0){}void addPopup(CvPopupInfo*p,int,bool,bool){assert(p->type==BUTTONPOPUP_MILITARY_DOCTRINES_MIGRATION);++queued;delete p;}void setDirty(int,bool){++dirty;}void popupSetHeaderString(CvPopup*,const char*){}void popupSetBodyString(CvPopup*,const char*){}void popupAddGenericButton(CvPopup*,const char*,void*,int id,int){buttons.push_back(id);}void popupLaunch(CvPopup*,bool,int){++launched;}}iface;
struct DLL{Interface*getInterfaceIFace(){return &iface;}const char*getText(const char*text){return text;}}dll,*gDLL=&dll;
struct CvInitCore{bool m_bDoctrinePromotionsMissingFromSave;CvInitCore():m_bDoctrinePromotionsMissingFromSave(false){}void setOption(int,bool value){GC.game.on=value;}bool getOption(int){return GC.game.on;}void readDoctrinePromotionsOption(CvTaggedSaveFormatWrapper&);void checkDoctrinePromotionsOption();};
struct CvDLLButtonPopup{bool launchMilitaryDoctrinesMigrationPopup(CvPopup*,CvPopupInfo&);};
'''
tests=r'''
int main(){
 CvInitCore init;CvTaggedSaveFormatWrapper save;save.tagged=true;save.present=false;
 GC.game.on=true;init.readDoctrinePromotionsOption(save);assert(!GC.game.on&&init.m_bDoctrinePromotionsMissingFromSave);
 GC.game.network=true;init.checkDoctrinePromotionsOption();assert(iface.queued==0&&init.m_bDoctrinePromotionsMissingFromSave);GC.game.network=false;
 GC.game.active=NO_PLAYER;init.checkDoctrinePromotionsOption();assert(iface.queued==0);GC.game.active=0;
 player.alive=false;init.checkDoctrinePromotionsOption();assert(iface.queued==0);player.alive=true;
 player.human=false;init.checkDoctrinePromotionsOption();assert(iface.queued==0);player.human=true;
 init.checkDoctrinePromotionsOption();assert(iface.queued==1&&!init.m_bDoctrinePromotionsMissingFromSave&&!GC.game.on);
 init.checkDoctrinePromotionsOption();assert(iface.queued==1);
 CvPopup popup;CvPopupInfo info;CvDLLButtonPopup handler;
 assert(handler.launchMilitaryDoctrinesMigrationPopup(&popup,info));assert(iface.buttons.size()==2&&iface.buttons[0]==1&&iface.buttons[1]==0);
 Return response;response.button=0;click(&response);assert(!GC.game.on&&GC.game.changes==0);
 response.button=-1;click(&response);assert(!GC.game.on&&GC.game.changes==0);
 response.button=1;GC.game.network=true;click(&response);assert(!GC.game.on&&GC.game.changes==0);assert(!handler.launchMilitaryDoctrinesMigrationPopup(&popup,info));GC.game.network=false;
 click(&response);assert(GC.game.on&&GC.game.changes==1&&iface.dirty==2);assert(!handler.launchMilitaryDoctrinesMigrationPopup(&popup,info));
 save.present=true;init.readDoctrinePromotionsOption(save);assert(GC.game.on&&!init.m_bDoctrinePromotionsMissingFromSave);init.checkDoctrinePromotionsOption();assert(iface.queued==1);
 GC.game.on=false;init.readDoctrinePromotionsOption(save);assert(!GC.game.on&&!init.m_bDoctrinePromotionsMissingFromSave);init.checkDoctrinePromotionsOption();assert(iface.queued==1);
 save.tagged=false;save.present=false;init.readDoctrinePromotionsOption(save);assert(!init.m_bDoctrinePromotionsMissingFromSave);init.checkDoctrinePromotionsOption();assert(iface.queued==1);
 CvInitCore newGame;newGame.checkDoctrinePromotionsOption();assert(iface.queued==1);
 puts("PASS: production legacy popup: only missing option, once per load, Yes/No/close, saved ON/OFF, new games, no active player, dead/AI players and multiplayer guards.");
}
'''
(out/'DoctrineMigration.cpp').write_text(stub+read_option+'\n'+offer+'\n'+launch+'\nvoid click(Return*pPopupReturn){'+answer+'}\n'+tests)
