#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>
#include <set>
#include "SceneRedraw.h"
#define PROFILE_FUNC()
#define PROFILE_EXTRA_FUNC()
#define GET_PLAYER(id) testPlayer
typedef int PlayerTypes;
enum { GAMESTATE_OVER = 1, MPOPTION_SIMULTANEOUS_TURNS, GlobeLayer_DIRTY_BIT,
	ColoredPlots_DIRTY_BIT, BlockadedPlots_DIRTY_BIT, MAX_PC_PLAYERS = 50 };
enum { VIEWPORT_MODE_INITIALIZED, VIEWPORT_ACTION_STATE_NONE, VIEWPORT_ACTION_STATE_BRING_INTO_VIEW, LOADING };
typedef int MapTypes; const int NO_MAP=-1;
struct Win32 { static bool isRenderWindowReady(){return true;}  static bool shouldUpdateScene(); };
struct CvViewport
{
	int m_mode, m_state, calls;
	bool m_bDisplayCityScreen, m_bSelectCity;
	void processActionState();
} viewport;
int callsToBug, sorts, pressure, evictions, graphics, memoryChecks, scans, mode;
bool enabled = true, autoRun, activeTurn, autoplay, computer, selected;
bool getBugOptionBOOL(const char* key, bool fallback)
{
	assert(fallback && !std::strcmp(key, "MainInterface__LimitSceneRedraw"));
	++callsToBug;
	return enabled;
}
unsigned GetTickCount() { return 123; }
struct CvPlayerAI
{
	static bool areStaticsInitialized() { return mode != 1; }
	bool isAlive() const { return mode != 2; }
	bool isHumanPlayer() const { return !computer; }
	bool isTurnActive() const { return activeTurn; }
	int getAdvancedStartPoints() const { return mode == 3 ? 0 : -1; }
} testPlayer;
struct CvGame
{
	int calls, id;
	unsigned m_lastGraphicUpdateRequestTickCount;
	int getActivePlayer() const { return id; }
	int getGameState() const { return mode == 4 ? GAMESTATE_OVER : 0; }
	bool isFinalInitialized() const { return mode != 5; }
	bool isPaused() const { return mode == 6; }
	bool isGameMultiPlayer() const { return mode == 7; }
	bool isMPOption(int) const { return mode == 8; }
	bool isSimultaneousTeamTurns() const { return mode == 9; }
	int getAIAutoPlay(int) const { return autoplay ? 2 : 0; }
	void noteGraphicRebuildNeeded();
	void updateColoredPlots();
	void updateBlockadedPlots();
} game;
namespace win32 { struct Stopwatch { void Start() {} int ElapsedMilliseconds() { return 0; } }; }
namespace algo
{
	template<class T> void sort(T& v) { ++sorts; std::sort(v.begin(), v.end()); }
}
namespace ECvPlotGraphics { enum { UNIT=1, NUM=6 }; int fromIndex(int i) { return i; } }
namespace TurnIndexes { bool mapEnabled=false; }
namespace SmartPlots { bool flagsReady=false; std::set<int> flags; }
struct CvUnit {
	int reloads;
	void reloadEntity(bool){ ++reloads; }
	void setInfoBarDirty(bool){}
};
typedef int IDInfo;
template <class T> struct CLLNode { T m_data; };
CvUnit* getUnit(int){ return NULL; }
struct CvPlot
{
	int x, y;
	bool dirty;
	int centers, colors;
	CvUnit *m_pCenterUnit, *preferred;
	bool m_bInhibitCenterUnitCalculation;
	bool isGraphicsVisible(int) const { return true; }
	bool isActiveVisible(bool) const { return true; }
	bool shouldHaveGraphics() const { return true; }
	const CLLNode<IDInfo>* headUnitNode()const { return NULL; }
	CvUnit* getPreferredCenterUnit(){ ++centers; return preferred; }
	void refreshCenterUnit(bool);
	void updateCenterUnit();
	CvUnit* getCenterUnit() const;
	void updateMinimapColor();
	void detach(CvUnit* pUnit);
	bool isFlagDirty() const { return dirty; }
	void setFlagDirty(bool value) { dirty=value; }
	void updateFlagSymbol() {}
	int getX() const { return x; }
	int getY() const { return y; }
	void setRequireGraphicsVisible(int, bool) { ++graphics; }
	void disableGraphicsPaging() {}
} tiles[13824];
struct CvMap
{
    int getType()const{return 0;}
	int calls, minimaps;
	int plotNum(int x, int y) const { return y*144+x; }
	int getGridWidth() const { return 144; }
	int getGridHeight() const { return 96; }
	int numPlots() const { return 13824; }
	CvPlot* plotByIndex(int i) const { return &tiles[i]; }
	void updateFlagSymbolsInternal(bool bForce);
	void updateFlagSymbols() { updateFlagSymbolsInternal(false); }
	void updateMinimapColor() { ++minimaps; }
} world;
struct CyMap { CvMap* m_pMap; void updateMinimapColor(); };
struct Globals
{
	CvGame& getGame() { return game; }
	CvGame* getGamePointer() { return mode == 10 ? NULL : &game; }
	bool IsGraphicsInitialized() { return mode != 11; }
	CvMap& getMap() { return world; }
	bool isGraphicalPaging() { return true; }
	int getDefineINT(const char*, int fallback) { return fallback; }
} GC;
Globals* gGlobals = &GC;
struct Engine
{
	int rebuilds, dirty[6];
	bool GetAutorun() { return autoRun; }
	bool GetWorldBuilderMode() { return mode == 12; }
	bool isDiplomacy() { return mode == 13; }
	bool isPopupUp() { return mode == 14; }
	bool isCityScreenUp() { return mode == 15; }
	bool getHeadSelectedCity() { return selected; }
	bool getHeadSelectedUnit() { return false; }
	Engine* getInterfaceIFace() { return mode == 16 ? NULL : this; }
	Engine* getEngineIFace() { return this; }
	CvPlot* getLookAtPlot() { ++scans; return &tiles[34 + scans % 2]; } // alternate camera centers to exercise sorting
	void RebuildAllPlots() { assert(!SceneRedraw::state.active); ++rebuilds; }
	void setDirty(int layer, bool on) { assert(on && !SceneRedraw::state.active); ++dirty[layer]; }
} engine;
Engine* gDLL = &engine;
int g_iLastLookatX = -1, g_iLastLookatY = -1;
bool g_bWasGraphicsPagingEnabled = true;
bool NeedToFreeMemory() { ++memoryChecks; return pressure > 0; }
bool EvictGraphics() { --pressure; ++evictions; return true; }
struct CvPlotPaging { static bool landmarksOnly(){return false;} static void UpdatePaging(); };
namespace TurnBatch { bool armed=false; bool pending() { return armed; } }
namespace Diagnostics { void event(const char*,int,int,int,int){} }
#include "SceneRedraw.inl"
#include "redraw.inc"

int main()
{
	using namespace SceneRedraw;
	game.id = 49;
	for (int i=0; i<world.numPlots(); ++i) { tiles[i].x = i%144; tiles[i].y = i/144; }
	for (mode=1; mode<=16; ++mode) { sync(); assert(!state.active); }
	mode = 0;
	game.id = -1; sync(); assert(!state.active);
	game.id = 50; sync(); assert(!state.active);
	game.id = 49;
	computer = true; sync(); assert(!state.active);
	autoRun = true; sync(); assert(state.active);
	autoRun = false; sync(); assert(!state.active);
	activeTurn = true; autoplay = true; sync(); assert(state.active);
	computer = autoplay = false; sync(); assert(!state.active);

	enabled = activeTurn = false;
	int reads = callsToBug;
	for (int i=0; i<120; ++i) { sync(); CvPlotPaging::UpdatePaging(); }
	assert(callsToBug == reads+1 && sorts == 120 && scans == 120 && graphics == 120*13824*6);
	game.noteGraphicRebuildNeeded();
	assert(game.m_lastGraphicUpdateRequestTickCount == 123);
	activeTurn = true; sync();
	activeTurn = false; enabled = true;
	CyMap wrapper = { &world };
	viewport.m_mode = VIEWPORT_MODE_INITIALIZED;
	viewport.m_state = VIEWPORT_ACTION_STATE_BRING_INTO_VIEW;
	pressure = 3;
	reads = callsToBug;
	int checks = memoryChecks;
	for (int i=0; i<120; ++i)
	{
		sync();
		assert(!Win32::shouldUpdateScene());
		CvPlotPaging::UpdatePaging();
		viewport.processActionState();
		wrapper.updateMinimapColor();
		world.updateFlagSymbols();
		game.updateColoredPlots();
		game.updateBlockadedPlots();
		game.noteGraphicRebuildNeeded();
	}
	assert(callsToBug == reads+1 && sorts == 120 && scans == 120 && graphics == 120*13824*6);
	assert(memoryChecks >= checks+120 && evictions == 3);
	assert(!viewport.calls && !world.calls && !world.minimaps && !game.calls && !engine.rebuilds);
	assert(game.m_lastGraphicUpdateRequestTickCount == 0);
	world.updateFlagSymbolsInternal(true);
	selected = true; game.updateColoredPlots(); selected = false;
	viewport.m_state = LOADING; viewport.processActionState();
	assert(viewport.calls == 1 && world.calls == 1 && game.calls == 1);
	activeTurn = true;
	assert(Win32::shouldUpdateScene());
	assert(!state.active && !state.pending && engine.rebuilds == 1 && world.calls == 2 && world.minimaps == 1);
	assert(engine.dirty[GlobeLayer_DIRTY_BIT] == 1 && engine.dirty[ColoredPlots_DIRTY_BIT] == 1
		&& engine.dirty[BlockadedPlots_DIRTY_BIT] == 1);
	finish();
	assert(engine.rebuilds == 1);
	CvPlotPaging::UpdatePaging();
	assert(sorts == 121 && scans == 121);
	activeTurn = false; sync(); game.noteGraphicRebuildNeeded();
	mode = 13; assert(Win32::shouldUpdateScene() && engine.rebuilds == 2);
	mode = 0; sync(); game.noteGraphicRebuildNeeded();
	mode = 11; sync(); assert(!state.pending && engine.rebuilds == 2);
	mode=0; activeTurn=true; enabled=true; autoRun=autoplay=false;
	TurnBatch::armed=true;
	sync(); assert(state.active);
	game.noteGraphicRebuildNeeded();
	mode=13; sync(); assert(!state.active && engine.rebuilds==3);
	mode=0; sync(); assert(state.active);
	game.noteGraphicRebuildNeeded();
	TurnBatch::armed=false;
	sync(); sync(); assert(!state.active && !state.pending && engine.rebuilds==4);
	// A stack moves repeatedly. A read during the burst consumes only its center.
	activeTurn=false; sync();
	for (int n=0; n<100; ++n)
	{
		tiles[0].updateCenterUnit();
		tiles[5].updateMinimapColor();
		tiles[13].updateCenterUnit();
	}
	assert(state.dirty.size()==3 && !tiles[13].centers);
	CvUnit old = {0}, fresh = {0};
	tiles[13].preferred = &old;
	assert(tiles[13].getCenterUnit()==&old && old.reloads==1);
	assert(tiles[13].getCenterUnit()==&old && tiles[13].centers==1);
	tiles[13].detach(&old);
	assert(!tiles[13].m_pCenterUnit);
	tiles[13].preferred = &fresh;
	tiles[13].updateCenterUnit();
	CvPlot foreign = tiles[0];
	assert(!queue(foreign, true));
	finish();
	assert(tiles[0].centers==1 && tiles[0].colors==1);
	assert(!tiles[5].centers && tiles[5].colors==1);
	assert(tiles[13].centers==2 && tiles[13].colors==1 && fresh.reloads==1);
	assert(tiles[13].getCenterUnit()==&fresh);
	sync(); tiles[13].updateCenterUnit(); finish();
	assert(fresh.reloads==1);
	sync(); queue(tiles[0], true); state.defer(MINIMAP); finish();
	assert(tiles[0].centers==2 && tiles[0].colors==1 && world.minimaps==2);
	activeTurn=true;
	TurnIndexes::mapEnabled=true;
	world.updateFlagSymbolsInternal(true);
	tiles[17].dirty=true; SmartPlots::flags.insert(17);
	world.updateFlagSymbols();
	assert(!tiles[17].dirty && SmartPlots::flags.empty());
	std::puts("PASS 13824 plots, 120 AI slices: sorts 120 OFF / 0 ON. Eviction, UI exceptions and one final flush passed.");
}
