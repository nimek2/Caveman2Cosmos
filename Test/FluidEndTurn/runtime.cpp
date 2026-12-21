// Win32 events and the interpreter lock are stand-ins. Exercise the production
// worker, message queue and handoff protocol with actual competing threads.
#include <algorithm>
#include <atomic>
#include <cassert>
#include <chrono>
#include <condition_variable>
#include <cstring>
#include <cstdlib>
#include <cstdio>
#include <map>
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
struct Player
{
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
	std::vector<int> getPopups()
	{
		return {};
	}
} players[3];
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
struct CvMap
{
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
struct CvDLLInterfaceIFaceBase
{
	bool isPopupUp()
	{
		return false;
	}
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
#include "WorldTurnRuntime.inl"
#include "eligibility.inc"
namespace WorldTurn
{
CvDLLUtilityIFaceBase *originalDll()
{
	return gDLL;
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
}
void previewMessage(CvMessageData *)
{
}
} // namespace WorldTurn
struct ReadEngine : WorldTurn::Call
{
	bool called = false;
	void execute()
	{
		assert(GetCurrentThreadId() == 1 && !WorldTurn::pump());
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
	shutdown();
	assert(!pending() && live == 0 && commits.empty());
	gil.unlock();
}
