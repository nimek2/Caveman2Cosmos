// Win32 events and the interpreter lock are stand-ins. Exercise the production
// worker, message queue and handoff protocol with actual competing threads.
#include <algorithm>
#include <atomic>
#include <cassert>
#include <cstdarg>
#include <deque>
#include <chrono>
#include <condition_variable>
#include <cstring>
#include <cstdlib>
#include <cstdio>
#include <map>
#include <memory>
#include <mutex>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>
#include "WorldTurnRpc.h"
#include "WorldInputPreview.h"
#include "WorldCitizenPreview.h"
#include "TurnPhaseTiming.h"
#include "TurnBatch.h"
#define __int64 long long
#define __stdcall
using namespace std::chrono;
using DWORD = unsigned;
using LONG = int;
using CvWString = std::wstring;
const int FALSE = 0, TRUE = 1, WAIT_OBJECT_0 = 0, MAX_PATH = 260;
const DWORD INFINITE = ~0u;
struct LARGE_INTEGER
{
	long long QuadPart;
};
union ULARGE_INTEGER {
	struct
	{
		unsigned LowPart, HighPart;
	};
	unsigned long long QuadPart;
};
struct FILETIME
{
	unsigned dwLowDateTime, dwHighDateTime;
};
const auto mainId = std::this_thread::get_id();
DWORD GetCurrentThreadId()
{
	return std::this_thread::get_id() == mainId ? 1 : 2;
}
int GetCurrentThread()
{
	return 0;
}
bool GetThreadTimes(int, FILETIME *, FILETIME *, FILETIME *, FILETIME *)
{
	return false;
}
long long clockTicks()
{
	return duration_cast<microseconds>(steady_clock::now().time_since_epoch()).count();
}
DWORD GetTickCount()
{
	return clockTicks() / 1000;
}
void QueryPerformanceCounter(LARGE_INTEGER *c)
{
	c->QuadPart = clockTicks();
}
int QueryPerformanceFrequency(LARGE_INTEGER *c)
{
	c->QuadPart = 1000000;
	return 1;
}
DWORD GetEnvironmentVariableA(const char *k, char *buf, int size)
{
	const char *s = getenv(k);
	return s ? snprintf(buf, size, "%s", s) : 0;
}
namespace Diagnostics {
    void event(const char*,int=0,int=0,int=0,int=0){}
    void configure(){}
    void begin(){}
    void finish(int){}
    void cancel(){}
    bool active(){return false;}
}
#include "TurnPhaseTiming.inl"
struct Event
{
	std::thread worker;
	std::mutex mutex;
	std::condition_variable cv;
	bool manual = false, signaled = false;
};
using HANDLE = Event *;
HANDLE CreateEvent(void *, bool manual, bool ready, void *)
{
	auto p = new Event;
	p->manual = manual;
	p->signaled = ready;
	return p;
}
void SetEvent(Event *p)
{
	std::lock_guard<std::mutex> lock(p->mutex);
	p->signaled = true;
	p->cv.notify_all();
}
void ResetEvent(Event *p)
{
	std::lock_guard<std::mutex> lock(p->mutex);
	p->signaled = false;
}
void CloseHandle(Event *p)
{
	delete p;
}
int WaitForSingleObject(Event *p, DWORD ms)
{
	if (p->worker.joinable())
	{
		p->worker.join();
		return 0;
	}
	std::unique_lock<std::mutex> lock(p->mutex);
	if (!p->cv.wait_for(lock, milliseconds(ms), [&] { return p->signaled; }))
		return 258;
	if (!p->manual)
		p->signaled = false;
	return 0;
}
LONG InterlockedExchange(volatile LONG *val, LONG next)
{
	return __atomic_exchange_n(val, next, __ATOMIC_SEQ_CST);
}
LONG InterlockedCompareExchange(volatile LONG *val, LONG next, LONG old)
{
	return __sync_val_compare_and_swap(val, old, next);
}
bool failStart = false;
HANDLE _beginthreadex(void *, int, unsigned (*fn)(void *), void *p, int, void *)
{
	if (failStart)
		return nullptr;
	auto event = new Event;
	event->worker = std::thread(fn, p);
	return event;
}
#include "ValueTask.h"
std::mutex gil;
struct PyThreadState
{
	int interp;
};
PyThreadState state;
PyThreadState *PyThreadState_Get()
{
	return &state;
}
void PyEval_InitThreads()
{
}
bool PyErr_Occurred()
{
	return false;
}
void PyErr_Clear()
{
}
PyThreadState *PyThreadState_New(int)
{
	return &state;
}
void PyThreadState_Clear(PyThreadState *)
{
}
void PyThreadState_Delete(PyThreadState *)
{
}
void PyEval_RestoreThread(PyThreadState *)
{
	gil.lock();
}
PyThreadState *PyEval_SaveThread()
{
	gil.unlock();
	return &state;
}
void PyEval_AcquireThread(PyThreadState *)
{
	gil.lock();
}
void PyEval_ReleaseThread(PyThreadState *)
{
	gil.unlock();
}
using PlayerTypes = int;
enum
{
	ORDER_MAINTAIN = 3,
	MAX_PLAYERS = 3,
	MAX_PC_PLAYERS = 2,
	MAP_EARTH = 0,
	GAMESTATE_OVER = 1,
	MPOPTION_SIMULTANEOUS_TURNS = 1
};
struct OrderData
{
	int eOrderType;
};
#include "WorldCityQueuePreview.h"
static int popupLive = 0;
struct CvPopupInfo
{
	CvWString body;
	explicit CvPopupInfo(const CvWString& value) : body(value) { ++popupLive; }
	const CvWString& getText() const { return body; }
	~CvPopupInfo() { --popupLive; }
};
struct CvPopup { CvWString header, body; };
enum { POPUPSTATE_IMMEDIATE = 1 };
using PopupStates = int;
struct Player
{
	std::deque<CvPopupInfo*> m_listPopups;
	void addPopup(CvPopupInfo*, bool);
	int getID() const;
	bool alive = true, human = true;
	int ends = 0;
	bool isAlive()
	{
		return alive;
	}
	bool isHumanPlayer(bool = false)
	{
		return human;
	}
	bool isTurnActive()
	{
		return true;
	}
	void setEndTurn(bool)
	{
		++ends;
	}
	const std::deque<CvPopupInfo*>& getPopups() const { return m_listPopups; }
} players[3];
using CvPlayer = Player;
int Player::getID() const { return int(this - players); }
#define GET_PLAYER(i) players[i]
struct CvGame
{
	int turn = 1, owner = 0, automatic = 0;
	bool multiplayer = false;
	bool isNetworkMultiPlayer()
	{
		return multiplayer;
	}
	bool isHotSeat()
	{
		return false;
	}
	bool isPbem()
	{
		return false;
	}
	bool isMPOption(int)
	{
		return false;
	}
	bool isSimultaneousTeamTurns()
	{
		return false;
	}
	int getActivePlayer()
	{
		return owner;
	}
	int getGameTurn()
	{
		return turn;
	}
	int getGameState()
	{
		return 0;
	}
	int getCurrentMap()
	{
		return 0;
	}
	int getAIAutoPlay(int)
	{
		return automatic;
	}
	bool isPaused()
	{
		return false;
	}
} game;
struct CvPlot
{
	int route = 0, river = 0, flags = 0, symbols = 0, feature = 0;
	void updateRouteSymbol(bool, bool adjacent) { route |= adjacent ? 3 : 1; }
	void updateRiverSymbol(bool, bool adjacent) { river |= adjacent ? 3 : 1; }
	void updateFeatureSymbol() { feature = 1; }
	void updateSymbols() { symbols = 1; }
	void updateFlagSymbol() { flags = 1; }
} tile;
struct CvMap
{
	CvPlot* plot(int, int) { return &tile; }
	int type = 0;
	int getType()
	{
		return type;
	}
	bool plotsInitialized()
	{
		return true;
	}
} earth, moon{1};
struct Globals
{
	CvMap& getMap() { return earth; }
	std::vector<CvMap *> maps{&earth};
	CvGame &getGame()
	{
		return game;
	}
	bool IsGraphicsInitialized()
	{
		return true;
	}
	std::vector<CvMap *> &getMaps()
	{
		return maps;
	}
} GC;
#define foreach_(x, y) for (x : y)
namespace PerformanceOptions
{
bool eligible(CvGame &g)
{
	return !g.multiplayer;
}
} // namespace PerformanceOptions
namespace TurnBatch
{
bool enabled()
{
	return true;
}
} // namespace TurnBatch
struct CyArgsList
{
	int makeFunctionArgs()
	{
		return 0;
	}
};
namespace CvEventReporter
{
struct Reporter
{
	void genericEvent(const char *, int)
	{
	}
} r;
Reporter &getInstance()
{
	return r;
}
} // namespace CvEventReporter
using MinimapModeTypes = int;
using ColorTypes = int;
struct CvDLLEngineIFaceBase
{
	int fog = -1, terrain = 0;
	void LightenVisibility(unsigned) { fog = 0; }
	void DarkenVisibility(unsigned) { fog = 1; }
	void BlackenVisibility(unsigned) { fog = 2; }
	void RebuildPlot(int,int,bool heights,bool textures)
	{
		terrain |= heights | (textures << 1);
		fog = -1;
	}
} graphics;
struct CvDLLInterfaceIFaceBase
{
	int writes = 0;
	std::map<int,int> colors;
	void setMinimapColor(int mode, int x, int y, int color, float alpha)
	{
		assert(GetCurrentThreadId() == 1 && alpha == 0.5f);
		colors[mode * 100000 + x + y * 1000] = color;
		++writes;
	}
	bool visible = false;
	std::vector<CvWString> shown;
	void playGeneralSound(const char* sound) { assert(strcmp(sound, "AS2D_ALARM") == 0); }
	void popupSetBodyString(CvPopup* p, const CvWString& body) { p->body = body; }
	void popupSetHeaderString(CvPopup* p, CvWString text, unsigned = 0)
	{
		assert(GetCurrentThreadId() == 1);
		p->header = text;
	}
	void addPopup(CvPopupInfo* p, int owner, bool immediate, bool front)
	{
		assert(GetCurrentThreadId() == 1 && !visible && owner == 0 && immediate && !front);
		shown.push_back(p->body);
		delete p;
		visible = true;
	}
	void popupLaunch(CvPopup* p, bool ok, int state, int scroll = 0)
	{
		assert(GetCurrentThreadId() == 1 && !visible && ok);
		assert((state == 3 && scroll == 9) || (state == POPUPSTATE_IMMEDIATE && scroll == 0));
		shown.push_back(p->header);
		visible = true;
	}
	bool isPopupUp() { return visible; }
	bool isPopupQueued()
	{
		return false;
	}
	void setEndTurnMessage(bool)
	{
	}
} ui;
struct CvDLLUtilityIFaceBase
{
	virtual CvWString getTextRaw(CvWString tag, ...);
#include "WorldTurnTextDecl.inl"
	int reads = 0, language = 0;
	CvWString getObjectText(CvWString tag, unsigned, bool)
	{
		assert(GetCurrentThreadId() == 1);
		++reads;
		return tag + std::to_wstring(language);
	}
	void setCurrentLanguage(int id) { assert(GetCurrentThreadId() == 1); language = id; }
	void addText(const char*, const wchar_t*, const wchar_t*, const wchar_t*)
	{
		assert(GetCurrentThreadId() == 1);
		++language;
	}
	CvDLLEngineIFaceBase* getEngineIFace() { return &graphics; }
	CvDLLInterfaceIFaceBase *getInterfaceIFace()
	{
		return &ui;
	}
	bool isDiplomacy()
	{
		return false;
	}
	bool GetAutorun()
	{
		return false;
	}
} engine, *gDLL = &engine;
namespace Win32
{
void update_hooks()
{
}
bool isRenderWindowReady()
{
	return true;
}
} // namespace Win32
using GameMessageTypes = int;
enum
{
	GAMEMESSAGE_TURN_COMPLETE = 0
};
std::vector<int> commits;
int live = 0;
struct CvMessageData
{
	int id;
	CvMessageData(int i) : id(i)
	{
		++live;
	}
	~CvMessageData()
	{
		--live;
	}
	int getType()
	{
		return id;
	}
	void Execute()
	{
		assert(!WorldTurn::inputPresentation() && GetCurrentThreadId() == 1);
		commits.push_back(id);
	}
};
namespace WorldTurnView
{
bool window = true, mouse = true;
struct FrozenView
{
	bool windowFound = false, need = false;
	int begins = 0, ends = 0, captured = 0, delivered = 0, paintBlocked = 0, cursorRestores = 0, blockedMessage = 0;
	long long firstCollectQpc = 0, firstInputQpc = 0, releasedQpc = 0;
	static int replayModifier(int)
	{
		return -1;
	}
	static void cancelPending()
	{
	}
	void begin()
	{
		windowFound = window;
		need = mouse;
	}
	void end(bool)
	{
	}
	void collect()
	{
	}
	bool hasPreviewInput()
	{
		return need;
	}
	void previewBegin()
	{
	}
	void previewEnd()
	{
	}
	void redrawPreview()
	{
	}
	void dispatchPreviewInput()
	{
		assert(WorldTurn::planningView(0) && !WorldTurn::planningView(1));
		assert(WorldTurn::deferMessage(new CvMessageData(1)));
		assert(WorldTurn::deferMessage(new CvMessageData(2)));
		assert(WorldTurn::deferMessage(new CvMessageData(0)));
		assert(commits.empty());
		need = false;
	}
};
} // namespace WorldTurnView
#include "WorldPlotRefresh.h"
static bool failStats = false, failPopup = false;
template<class Map> struct ProbeMethods : Map
{
	typename Map::mapped_type& operator[](const char* key)
	{
		if (failStats) throw std::bad_alloc();
		return Map::operator[](key);
	}
};
template<class T> struct ProbePopups : std::vector<T>
{
	void push_back(T value)
	{
		if (failPopup) throw std::bad_alloc();
		std::vector<T>::push_back(value);
	}
};
#include "WorldTurnRuntime.inl"
#include "eligibility.inc"
namespace WorldTurn
{
CvDLLUtilityIFaceBase *originalDll()
{
	return &engine;
}
bool failHooks = false;
void installPopupPython()
{
	if (failHooks)
		throw std::runtime_error("hook failure");
}
void removePopupPython()
{
}
void installExitPython()
{
}
void installEngineFacade()
{
}
void removeEngineFacade()
{
}
void captureEngineView()
{
}
void rememberInputSelection(int)
{
}
void prepareInputPresentation()
{
}
void redrawInputPresentation()
{
}
void refreshEngineView()
{
}
void flushEngineBatch()
{
	flushPlotWrites();
}
void previewMessage(CvMessageData *)
{
}
} // namespace WorldTurn
#include "WorldPlotRefresh.inl"
#include "popupCapture.h"
#include "popupText.h"
struct Color : WorldTurn::Call
{
	int x, color;
	void execute() { ui.setMinimapColor(1, x, 2, color, 0.5f); }
};
void draw(void* context)
{
	using namespace WorldTurn;
	using namespace WorldPlotRefresh;
	for (int x = 0; x < 160; ++x)
		for (int c = 0; c < 3; ++c)
		{
			if (queuePlotWrite(MINIMAP, x, 2, 1, c, 0.5f, "color")) continue;
			Color immediate;
			immediate.x = x;
			immediate.color = c;
			dispatch(immediate, "color");
		}
	if (!context) return;
	assert(queuePlotWrite(FOG, 4, 0, 0, 1, 0, "fog"));
	assert(queuePlotWrite(TERRAIN, 3, 4, 0, 1, 0, "terrain"));
	assert(queuePlotWrite(TERRAIN, 3, 4, 0, 2, 0, "terrain"));
	assert(queuePlotWrite(FOG, 4, 0, 0, 0, 0, "fog"));
	assert(queuePlotWrite(FOG, 4, 0, 0, 2, 0, "fog"));
	assert(symbol(ROUTE, 3, 4, true) && symbol(ROUTE, 3, 4, false));
	assert(symbol(RIVER, 3, 4, false) && symbol(RIVER, 3, 4, true));
	assert(symbol(FLAG, 3, 4) && symbol(SYMBOLS, 3, 4) && symbol(FEATURE, 3, 4));
}
void readAfterDraw(void*)
{
	using namespace WorldPlotRefresh;
	tile.feature = 0;
	assert(symbol(FEATURE, 3, 4));
	// A worker must see the replacement before copying the handle into an RPC.
	beforeSymbolRead();
	assert(tile.feature == 1);
}
static int namedWrites = 0, queuedNames = 0;
struct NamedSave : WorldTurn::Call
{
	NamedSave() { ++queuedNames; }
	~NamedSave() { --queuedNames; }
	void execute()
	{
		assert(GetCurrentThreadId() == 1 && !WorldTurn::pending());
		++namedWrites;
	}
};
struct ReadEngine : WorldTurn::Call
{
	bool called = false;
	void execute()
	{
		assert(GetCurrentThreadId() == 1 && !WorldTurn::pump());
		const int writes = namedWrites;
		WorldTurn::submitPythonAutoSave(new NamedSave);
		assert(writes == namedWrites && queuedNames == 1);
		called = true;
	}
};
struct Save : WorldTurn::Call
{
	void execute()
	{
		assert(!WorldTurn::pending());
		commits.push_back(3);
	}
};
void roundBody(void *)
{
	using namespace WorldTurn;
	assert(onWorker() && !planningView(0));
	TurnPhaseTiming::phase(TurnPhaseTiming::ROUTES);
	ReadEngine rpc;
	dispatch(rpc, "test");
	assert(rpc.called);
	for (int i = TurnPhaseTiming::DEALS; i <= TurnPhaseTiming::PUBLISH; ++i)
	{
		TurnPhaseTiming::phase(static_cast<TurnPhaseTiming::Phase>(i));
		checkpoint();
	}
	Save *save = new Save;
	save->afterWorldPublication = true;
	assert(deferCompletion(save, "test save"));
}
struct Popup : WorldTurn::Call
{
	int id;
	Popup(int value) : id(value) {}
	void execute()
	{
		assert(GetCurrentThreadId() == 1);
		commits.push_back(id);
	}
};
void withPopups(void *ctx)
{
	roundBody(ctx);
	assert(WorldTurn::holdPopups());
	WorldTurn::queuePopup(new Popup(4), "first");
	WorldTurn::queuePopup(new Popup(5), "second");
}
int main()
{
	using namespace WorldTurn;
	gil.lock();
	TurnPhaseTiming::begin(0);
	TurnPhaseTiming::finish(false);
	TurnPhaseTiming::phase(TurnPhaseTiming::PUBLISH);
	TurnPhaseTiming::finish(false);
	assert(!canPlanWorldTurn(game));
	setFluidEndTurn(true);
	acceptedEndTurn(0);
	assert(canPlanWorldTurn(game));
	game.multiplayer = true;
	assert(!canPlanWorldTurn(game));
	game.multiplayer = false;
	game.automatic = 1;
	assert(!canPlanWorldTurn(game));
	game.automatic = 0;
	GC.maps.push_back(&moon);
	assert(!canPlanWorldTurn(game));
	GC.maps.pop_back();
	game.owner = 1;
	game.turn++;
	acceptedEndTurn(1);
	assert(!canPlanWorldTurn(game));
	game.owner = 0;
	game.turn++;
	acceptedEndTurn(0);
	failHooks = true;
	assert(!begin(roundBody, NULL) && !pending() && !active);
	failHooks = false;
	setFluidEndTurn(true);
	acceptedEndTurn(0);
	WorldTurnView::window = false;
	assert(!begin(roundBody, NULL) && !pending());
	WorldTurnView::window = true;
	failStart = true;
	assert(!begin(roundBody, NULL) && !pending());
	failStart = false;
	submitPythonAutoSave(new NamedSave);
	assert(namedWrites == 1 && !queuedNames);
	for (int i = 0; i < 120; ++i)
	{
		commits.clear();
		game.turn++;
		acceptedEndTurn(0);
		TurnPhaseTiming::begin(game.turn);
		assert(begin(roundBody, NULL) && pending() && !begin(roundBody, NULL));
		assert(!pump() && inputPresentation() && commits.empty());
		std::this_thread::sleep_for(milliseconds(17));
		assert(pump() && !pending() && !inputPresentation());
		assert(namedWrites == i + 2 && !queuedNames);
		assert(commits == std::vector<int>({1, 2, 3}) && live == 0 && players[0].ends == i + 1);
	}
	// A second End Turn waits for both dialogs to be acknowledged.
	commits.clear();
	game.turn++;
	acceptedEndTurn(0);
	assert(begin(withPopups, NULL) && !pump());
	std::this_thread::sleep_for(milliseconds(17));
	assert(pump() && commits == std::vector<int>({1, 2, 4, 3}) && players[0].ends == 120);
	poll();
	assert(commits.back() == 5 && players[0].ends == 120);
	poll();
	assert(players[0].ends == 121);
	// An idle window never produces a fictitious first preview timestamp.
	commits.clear();
	WorldTurnView::mouse = false;
	game.turn++;
	acceptedEndTurn(0);
	TurnPhaseTiming::begin(game.turn);
	assert(begin(roundBody, NULL) && pump() && commits == std::vector<int>({3}));
	assert(begin(draw, NULL, false) && pump());
	assert(ui.writes == 480 && active->calls == 480);
	const auto reference = ui.colors;
	ui.colors.clear();
	ui.writes = 0;
	assert(begin(draw, &tile, true) && pump());
	assert(ui.colors == reference && ui.writes == 160 && active->calls == 2);
	assert(graphics.terrain == 3 && graphics.fog == 2 && tile.route == 3 && tile.river == 3);
	assert(tile.flags && tile.symbols && tile.feature && !active->plots.count);
	assert(begin(readAfterDraw, NULL, true) && pump());
	testPopupOwnership();
	testPopupText();
	puts("PF1 PASS 480 -> 160 minimap writes, 480 -> 2 worker RPC plus publication, same colors");
	WorldTurnView::mouse = true;
	assert(active->task.creations() == 1);
	setFluidEndTurn(false);
	poll();
	assert(!active && !canPlanWorldTurn(game));
	setFluidEndTurn(true);
	game.turn++;
	acceptedEndTurn(0);
	commits.clear();
	assert(begin(roundBody, NULL));
	assert(!pump());
	players[0].alive = false;
	const int beforeCancel = namedWrites;
	shutdown();
	assert(!queuedNames && namedWrites == beforeCancel);
	assert(!pending() && live == 0 && commits.empty());
	gil.unlock();
}
