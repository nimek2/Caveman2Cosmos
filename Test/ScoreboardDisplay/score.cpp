#include <cassert>
#include <cstdio>
#include "ScoreboardDisplay.h"
typedef int PlayerTypes, TeamTypes;
enum { MAX_PC_TEAMS=42, MAX_PLAYERS=51, NO_TEAM=-1, TRADE_WAR=1, DENIAL_TOO_MANY_WARS=2 };
struct TradeData { int m_eItemType, m_iData; };
namespace WorldTurn { bool busy; bool pending() { return busy; } }
struct Team {
	int id;
	bool isAtWar(int t) const { return (id+t)%7==0; }
	bool isHasMet(int t) const { return (id+t)%4!=0; }
};
struct Player {
	int id, target, calls;
	int getTeam() const { return id; }
	bool canTradeItem(int, TradeData d, bool test) {
		assert(!test && d.m_eItemType==TRADE_WAR);
		++calls;
		return d.m_iData%5!=0;
	}
	int getTradeDenial(int, TradeData d) { return d.m_iData==target?DENIAL_TOO_MANY_WARS:0; }
};
Player viewer;
#define GET_PLAYER(i) ::viewer
#define GET_TEAM(i) Team{i}
struct CyPlayer { Player* m_pPlayer; bool isBusyWithWarsForDisplay(int) const; };
#include "war.inc"
namespace SmartPython { bool enabled; }
namespace WorldTurn { bool fluid; bool enabled() { return fluid; } }
enum { WIDGET_CONTACT_CIV, Score_DIRTY_BIT };
struct FakeDLL {
	bool alt, ctrl, shift, dirty;
	bool altKey() const { return alt; }
	bool ctrlKey() const { return ctrl; }
	bool shiftKey() const { return shift; }
	bool isDirty(int) const { return dirty; }
	FakeDLL* getInterfaceIFace() { return this; }
} engine, *gDLL=&engine;
struct CvGame {
	int viewer, slice;
	int getActivePlayer() const { return viewer; }
	int getTurnSlice() const { return slice; }
};
struct Globals {
	CvGame game;
	const CvGame& getGame() const { return game; }
} GC;
struct CyGame { int getScoreboardMode(bool) const; };
#include "mode.inc"
struct Widget { int m_iData1; };
struct Buffer:std::wstring {
	bool isEmpty() const { return empty(); }
	const wchar_t* getCString() const { return c_str(); }
};
int parses;
void parseContactCivHelp(Widget&, Buffer& result) {
	++parses;
	result.assign(engine.ctrl ? L"private" : L"plain");
}
Buffer hover(int player) {
	Widget widgetDataStruct={player};
	Buffer szBuffer;
	switch(WIDGET_CONTACT_CIV) {
#include "contact.inc"
	}
	return szBuffer;
}
void testContact() {
	CyGame game;
	WorldTurn::busy=false;
	for (int smart=0;smart<2;++smart) for (int fluid=0;fluid<2;++fluid) {
		SmartPython::enabled=smart;
		WorldTurn::fluid=fluid;
		parses=0;
		assert(game.getScoreboardMode(true)==smart);
		assert(hover(3)==L"plain" && hover(3)==L"plain" && parses==2-smart);
		++GC.game.slice;
		hover(3);
		++GC.game.viewer;
		hover(3);
		engine.dirty=true;
		hover(3);
		engine.dirty=false;
		assert(parses==5-smart);
		if (fluid) {
			WorldTurn::busy=true;
			assert(game.getScoreboardMode(true)==-1);
			assert(hover(3)==L"plain" && hover(4).empty() && parses==5-smart);
			WorldTurn::busy=false;
			assert(game.getScoreboardMode(true)==smart);
			hover(3);
			assert(parses==6-smart);
			engine.ctrl=true;
			assert(hover(3)==L"private");
			engine.ctrl=false;
			WorldTurn::busy=true;
			assert(hover(3).empty() && parses==7-smart);
			WorldTurn::busy=false;
		}
	}
	puts("PF6: real contact and redraw gates, 4 switch pairs, publication and Ctrl OK");
}
int main() {
	testContact();
	Player civ = {};
	CyPlayer py = {&civ};
	for (int a=0; a<42; ++a) for (int b=0; b<42; ++b) for (int t=0; t<42; ++t) {
		viewer.id=a; civ.id=b; civ.target=t;
		assert(py.isBusyWithWarsForDisplay(a)==(t!=a && t!=b && (b+t)%7 && (b+t)%4 && (a+t)%4 && t%5));
	}
	WorldTurn::busy=true;
	civ.calls=0;
	assert(!py.isBusyWithWarsForDisplay(0) && !civ.calls);
	ScoreboardDisplay::Contact& help = ScoreboardDisplay::contact();
	help.save(3,1,7,L"ok");
	assert(help.matches(3,1,7) && !help.matches(4,1,7) && !help.matches(3,2,7) && !help.matches(3,1,8));
	help.clear();
	assert(help.text.empty() && !help.matches(3,1,7));
	puts("PF6: 74088 war target checks, pending guard and contact lifecycle OK");
}
