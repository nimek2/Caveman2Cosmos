#pragma once
#include "WorldTurnRpc.h"
#include "WorldPlotRefresh.h"

#include "TurnPhaseTiming.h"
#include "TurnBatch.h"
#include "FrozenWorldView.h"
#include "Win32.h"
#include "ValueTask.h"
#include "CvGameAI.h"
#include "CvGlobals.h"
#include "CvPlayerAI.h"
#include "CvMessageData.h"
#include "CvEventReporter.h"
#include "CyArgsList.h"
#include "CvDLLUtilityIFaceBase.h"
#include "CvDLLInterfaceIFaceBase.h"
#include "CvPlotPaging.h"

#include "WorldInputPreview.h"
#include "WorldCityQueuePreview.h"
#include "WorldCitizenPreview.h"
#include <stdexcept>
#include <vector>
#include <map>
#include <string>
#include "Diagnostics.h"
namespace WorldTurn
{
static DWORD workerThread = 0;
static bool requestedDynamicTurns = false, worldRuntimeInstalled = false;
void setFluidEndTurn(bool enabled)
{
	requestedDynamicTurns = enabled;
}
static volatile LONG worldPending = 0;
static volatile LONG publishing = 0;
static unsigned rpcDepth = 0;
static bool testPlanning = false;
// Main-thread logical End Turn marker, captured before queued/automatic moves.
// Autoplay is labelled separately; it is not a physical mouse-click timestamp.
static __int64 endTurnQpc = 0;
static int endTurnOwner = -1, endTurnNumber = -1, endTurnSource = 0;
void rememberInputSelection(int owner);
void acceptedEndTurn(int owner, bool autoplay)
{
	if (!enabled() || pending() || owner != (int)GC.getGame().getActivePlayer())
		return;
	const int turn = GC.getGame().getGameTurn();
	if (endTurnQpc && endTurnOwner == owner && endTurnNumber == turn)
		return;
	LARGE_INTEGER q;
	QueryPerformanceCounter(&q);
	endTurnQpc = q.QuadPart;
	endTurnOwner = owner;
	endTurnNumber = turn;
	endTurnSource = autoplay ? 2 : 1;
	if (!autoplay)
		rememberInputSelection(owner);
}
int mode()
{
	static const char *p = getenv("C2C_WORLD_WORKER");
	static int overrideMode = p ? atoi(p) : -1;
	return overrideMode >= 0 ? overrideMode : (requestedDynamicTurns ? 1 : 0);
}
bool enabled()
{
	return (mode() != 0 || worldRuntimeInstalled) && !GC.getGame().isNetworkMultiPlayer() &&
	       !GC.getGame().isHotSeat() && !GC.getGame().isPbem() &&
	       !GC.getGame().isMPOption(MPOPTION_SIMULTANEOUS_TURNS) && !GC.getGame().isSimultaneousTeamTurns();
}
bool requestedFor(int owner, int turn)
{
	return enabled() && mode() != 0 && owner == endTurnOwner && turn == endTurnNumber && endTurnQpc != 0;
}
bool onWorker()
{
	return workerThread != 0 && GetCurrentThreadId() == workerThread;
}
bool pending()
{
	return worldPending != 0 || publishing != 0;
}
bool continuous()
{
	static const char *p = getenv("C2C_WORLD_CONTINUOUS");
	return p ? atoi(p) != 0 : true;
}
bool engineRpcActive()
{
	return rpcDepth != 0 || inSimulation() || inputPresentation();
}
int replayModifier(int key)
{
	return WorldTurnView::FrozenView::replayModifier(key);
}
struct Cancelled
{
};
struct MethodStat
{
	unsigned rpc, cached, batched;
	MethodStat() : rpc(0), cached(0), batched(0)
	{
	}
};
struct MethodLess
{
	bool operator()(const char *a, const char *b) const
	{
		return strcmp(a, b) < 0;
	}
};
enum Status
{
	IDLE,
	RUNNING,
	PARKED,
	RPC,
	DONE
};
struct State
{
	ValueTask task;
	WorldPlotRefresh::Queue plots;
	HANDLE signal, resume;
	volatile LONG status, pause, cancel;
	unsigned textEpoch;
	std::map<std::pair<std::string, unsigned>, CvWString> objectTexts;
	Call *call;
	PyThreadState *python;
	PyThreadState *mainPython;
	bool released, planning, endRequested, replaying, serialRunning;
	int owner, turn, finishedTurn;
	void (*callback)(void *);
	void *context;
	std::vector<CvMessageData *> messages, publicationMessages;
	WorldTurnView::FrozenView view;
	bool planningHuman;
	InputPreview preview;
	CityQueuePreview cityPreview;
	CitizenPreviews citizens;
	bool projectingCitizen;
	bool inputFrame;
	unsigned inputFrames;
	bool renderPending;
	DWORD renderUntil;
	typedef std::map<const char *, MethodStat, MethodLess> Methods;
	Methods methods;
	bool collectMethodStats, updaterQueued;
	std::map<std::pair<int, int>, bool> dirty;
	std::vector<Call *> completion;
	// Python callbacks run on the engine thread. Never append to the worker's
	// completion vector from a main-thread callback during Fluid End Turn.
	std::vector<Call *> pythonSaves;
	std::vector<Call *> popups;
	bool popupPublishing, popupReady, popupAwaiting;
	unsigned popupQueued, popupReleased, popupDropped;
	std::vector<Call *> glows;
	std::map<void *, unsigned> glowIndex, promotionIndex;
	__int64 started, finished, workerCpu;
	unsigned calls, yields, queued, replaced, executed, dropped;
	char error[512];
	__int64 acceptedQpc;
	int acceptedSource;
	State()
	    : signal(NULL), resume(NULL), status(IDLE), pause(0), cancel(0), textEpoch(0), call(NULL), python(NULL),
	      mainPython(NULL), released(false), planning(false), endRequested(false), replaying(false),
	      serialRunning(false), owner(-1), turn(-1), finishedTurn(-1), callback(NULL), context(NULL),
	      planningHuman(false), projectingCitizen(false), inputFrame(false), inputFrames(0), renderPending(false),
	      renderUntil(0), collectMethodStats(false), updaterQueued(false), popupPublishing(false), popupReady(false),
	      popupAwaiting(false), popupQueued(0), popupReleased(0), popupDropped(0), started(0), finished(0),
	      workerCpu(0), calls(0), yields(0), queued(0), replaced(0), executed(0), dropped(0)
	{
		error[0] = 0;
	}
};
static State *active = NULL;
// Both tested optimizations are active for ordinary Fluid by default.
// Keep a diagnostic override without depending on the serial-economy experiment.
int fluidOptMode()
{
	static const char *setting = getenv("C2C_FLUID_OPT");
	static const int selected = setting ? atoi(setting) : 5;
	return selected == 0 || selected == 1 || selected == 4 || selected == 5 ? selected : 5;
}
typedef std::pair<std::string, unsigned> ObjectTextKey;
inline ObjectTextKey objectTextKey(const CvWString &text, unsigned form)
{
	return std::make_pair(std::string(reinterpret_cast<const char *>(text.c_str()), text.size() * sizeof(wchar_t)),
	                      form);
}
bool cachedObjectText(const CvWString &tag, unsigned form, bool noSubs, CvWString &result)
{
	if (!(fluidOptMode() & 1) || !onWorker() || !continuous() || !noSubs)
		return false;
	checkpoint();
	std::map<ObjectTextKey, CvWString>::const_iterator i = active->objectTexts.find(objectTextKey(tag, form));
	if (i == active->objectTexts.end())
		return false;
	result = i->second;
	noteCached("objectText::literalCache");
	return true;
}
unsigned objectTextEpoch()
{
	return active ? active->textEpoch : 0;
}
void cacheObjectText(const CvWString &tag, unsigned form, bool noSubs, const CvWString &value, unsigned epoch)
{
	if ((fluidOptMode() & 1) && onWorker() && continuous() && noSubs && active->textEpoch == epoch &&
	    active->objectTexts.size() < 4096)
		active->objectTexts[objectTextKey(tag, form)] = value;
}
void invalidateObjectText()
{
	if (active)
	{
		++active->textEpoch;
		active->objectTexts.clear();
	}
}

void submitPythonAutoSave(Call *request)
{
	std::auto_ptr<Call> owner(request);
	if (active && continuous() && pending())
	{
		active->pythonSaves.push_back(request);
		owner.release();
	}
	else
		request->execute();
}

void discardCompletions()
{
	State &s = *active;
	for (unsigned i = 0; i < s.completion.size(); ++i)
		delete s.completion[i];
	s.completion.clear();
	for (unsigned i = 0; i < s.pythonSaves.size(); ++i)
		delete s.pythonSaves[i];
	s.pythonSaves.clear();
}
void executeCompletions(bool afterPublication)
{
	State &s = *active;
	for (unsigned i = 0; i < s.completion.size(); ++i)
	{
		Call *c = s.completion[i];
		if (!c || c->afterWorldPublication != afterPublication)
			continue;
		s.completion[i] = NULL;
		try
		{
			c->execute();
		}
		catch (...)
		{
			delete c;
			throw;
		}
		delete c;
	}
}

void installEngineFacade();
void removeEngineFacade();
void refreshEngineView();
void captureEngineView();
void flushEngineBatch();
void flushPlotWrites();
void prepareInputPresentation();
void previewMessage(CvMessageData *);
void redrawInputPresentation();
void queueGlow(Call *call, void *entity)
{
	State &s = *active;
	if (s.collectMethodStats)
		++s.methods["CvDLLEntityIFaceBase::updateEnemyGlow"].batched;
	std::map<void *, unsigned>::iterator i = s.glowIndex.find(entity);
	if (i != s.glowIndex.end())
	{
		delete s.glows[i->second];
		s.glows[i->second] = call;
	}
	else
	{
		s.glowIndex[entity] = (unsigned)s.glows.size();
		s.glows.push_back(call);
	}
}
// Separate keys preserve glow and promotion updates for the same live entity.
void queuePromotionLayers(Call *call, void *entity)
{
	State &s = *active;
	if (s.collectMethodStats)
		++s.methods["CvDLLEntityIFaceBase::updatePromotionLayers"].batched;
	std::map<void *, unsigned>::iterator i = s.promotionIndex.find(entity);
	if (i != s.promotionIndex.end())
	{
		delete s.glows[i->second];
		s.glows[i->second] = call;
	}
	else
	{
		s.promotionIndex[entity] = (unsigned)s.glows.size();
		s.glows.push_back(call);
	}
}
void flushGlows()
{
	State &s = *active;
	std::vector<Call *> calls;
	calls.swap(s.glows);
	s.glowIndex.clear();
	s.promotionIndex.clear();
	for (unsigned i = 0; i < calls.size(); ++i)
	{
		try
		{
			calls[i]->execute();
		}
		catch (...)
		{
			for (unsigned j = i; j < calls.size(); ++j)
				delete calls[j];
			throw;
		}
		delete calls[i];
	}
}
void noteCached(const char *name)
{
	if (active && active->collectMethodStats)
		++active->methods[name].cached;
}
bool queuePlotWrite(WorldPlotRefresh::Layer layer, int x, int y, int mode, int value, float alpha, const char* name)
{
	if (!onWorker() || !active->plots.enabled || active->cancel) return false;
	WorldPlotRefresh::Write w = {layer, x, y, mode, value, alpha};
	if (!active->plots.add(w))
	{
		// A normal presentation barrier parks the worker and flushes the
		// entire previous burst. Do not split a single visibility update.
		struct Drain : Call { void execute() {} } drain;
		dispatch(drain, "plot::drain");
		if (active->cancel || !active->plots.add(w)) return false;
	}
	if (active->collectMethodStats) ++active->methods[name].batched;
	return true;
}
bool batchDirty(int domain, int bit, bool value)
{
	if (!onWorker() || !continuous())
		return false;
	active->dirty[std::make_pair(domain, bit)] = value;
	if (active->collectMethodStats)
		++active->methods[domain ? "engine::SetDirty" : "interface::setDirty"].batched;
	return true;
}
bool pendingDirty(int domain, int bit, bool &value)
{
	if (!onWorker() || !continuous())
		return false;
	std::map<std::pair<int, int>, bool>::const_iterator i = active->dirty.find(std::make_pair(domain, bit));
	if (i == active->dirty.end())
		return false;
	value = i->second;
	return true;
}
bool deferCompletion(Call *call, const char *name)
{
	if (!onWorker() || !continuous())
	{
		delete call;
		return false;
	}
	if (active->collectMethodStats)
		++active->methods[name].batched;
	if (strcmp(name, "CvDLLUtilityIFaceBase::callUpdater") == 0)
	{
		if (active->updaterQueued)
		{
			delete call;
			return true;
		}
		active->updaterQueued = true;
	}
	active->completion.push_back(call);
	return true;
}
bool holdPopups()
{
	return active && continuous() && !active->popupPublishing && (pending() || active->serialRunning);
}
void queuePopup(Call *call, const char *name)
{
	// This function takes ownership on entry, including on insertion failure.
	// Once queued, the caller must never free the call or its Python references.
	try
	{
		active->popups.push_back(call);
	}
	catch (...)
	{
		delete call;
		throw;
	}
	++active->popupQueued;
	if (active->collectMethodStats)
	{
		try
		{
			++active->methods[name].batched;
		}
		catch (const std::bad_alloc &)
		{
			// Diagnostics are optional. The popup has already been accepted.
			active->collectMethodStats = false;
		}
	}
}
void discardPopups()
{
	State &s = *active;
	for (unsigned i = 0; i < s.popups.size(); ++i)
	{
		delete s.popups[i];
		++s.popupDropped;
	}
	s.popups.clear();
}
void logPopupFlow(const char *action)
{
	State &s = *active;
	Diagnostics::event(action,s.popupQueued,s.popupReleased,s.popups.size(),s.executed);
	const char *path = getenv("C2C_WORLD_WORKER_LOG");
	if (!path || !*path)
		return;
	const std::string file = std::string(path) + ".popup-flow.tsv";
	FILE *f = fopen(file.c_str(), "a");
	if (!f)
		return;
	fseek(f, 0, SEEK_END);
	if (!ftell(f))
		fprintf(f, "turn\taction\tqueued\treleased\tremaining\tawaiting\tordersCommitted\n");
	fprintf(f, "%d\t%s\t%u\t%u\t%u\t%d\t%u\n", s.turn, action, s.popupQueued, s.popupReleased,
	        (unsigned)s.popups.size(), (int)s.popupAwaiting, s.executed);
	fclose(f);
}
void publishPopups()
{
	State &s = *active;
	if (s.cancel)
	{
		discardPopups();
		s.popupAwaiting = false;
		return;
	}
	if (!s.popupReady || worldPending || s.serialRunning || s.popupPublishing || rpcDepth)
		return;
	if (s.popups.empty() && !s.popupAwaiting)
		return;
	CvDLLInterfaceIFaceBase *ui = originalDll()->getInterfaceIFace();
	const int owner = (int)GC.getGame().getActivePlayer();
	if (ui->isPopupUp() || ui->isPopupQueued() ||
	    (owner >= 0 && owner < MAX_PLAYERS && !GET_PLAYER((PlayerTypes)owner).getPopups().empty()))
		return;
	if (s.popupAwaiting)
	{
		s.popupAwaiting = false;
		logPopupFlow("acknowledged");
	}
	if (s.popups.empty())
	{
		if (s.endRequested && s.owner >= 0 && GET_PLAYER((PlayerTypes)s.owner).isTurnActive())
		{
			s.endRequested = false;
			GET_PLAYER((PlayerTypes)s.owner).setEndTurn(true);
		}
		return;
	}
	Call *call = s.popups.front();
	s.popups.erase(s.popups.begin());
	s.popupPublishing = true;
	try
	{
		call->execute();
		++s.popupReleased;
		s.popupAwaiting = true;
	}
	catch (...)
	{
		delete call;
		s.popupPublishing = false;
		throw;
	}
	delete call;
	s.popupPublishing = false;
	logPopupFlow("released");
}
void installPopupPython();
void removePopupPython();
void installExitPython();
inline __int64 ticks()
{
	LARGE_INTEGER q;
	QueryPerformanceCounter(&q);
	return q.QuadPart;
}
inline void mainAcquire()
{
	State &s = *active;
	if (s.released)
	{
		PyEval_RestoreThread(s.mainPython);
		s.mainPython = NULL;
		s.released = false;
	}
}
inline void mainRelease()
{
	State &s = *active;
	if (!s.released)
	{
		s.mainPython = PyEval_SaveThread();
		s.released = true;
	}
}
inline void workerRelease()
{
	PyEval_ReleaseThread(active->python);
}
inline void workerAcquire()
{
	PyEval_AcquireThread(active->python);
}
bool inSimulation()
{
	return onWorker() || (active && active->serialRunning);
}
bool awaitingEnd()
{
	return active && active->endRequested;
}
bool inputPresentation()
{
	return active && active->inputFrame && !onWorker() && !active->replaying;
}
const std::vector<OrderData> *previewCityOrders(int owner, int city)
{
	return inputPresentation() ? active->cityPreview.find(owner, city) : NULL;
}
const CitizenPreviewState *previewCitizens(int owner, int city)
{
	return inputPresentation() ? active->citizens.find(owner, city) : NULL;
}
bool projectingCitizenInput()
{
	return inputPresentation() && active->projectingCitizen;
}
bool previewPromotion(int owner, int unit, int promotion)
{
	return inputPresentation() && active->preview.has(owner, unit, promotion);
}
int previewLevels(int owner, int unit)
{
	return inputPresentation() ? active->preview.levels(owner, unit) : 0;
}
int previewRetrains(int owner, int unit)
{
	return inputPresentation() ? active->preview.retrains(owner, unit) : 0;
}
bool planningView(int owner)
{
	if (!active || !pending() || !active->planning || active->replaying || inSimulation() ||
	    (rpcDepth && !inputPresentation()) || owner != active->owner)
		return false;
	return active->planningHuman;
}
void dispatch(Call &call, const char *name)
{
	if (!onWorker())
	{
		call.execute();
		return;
	}
	State &s = *active;
	++s.calls;
	if (s.collectMethodStats)
		++s.methods[name].rpc;
	s.call = &call;
	workerRelease();
	InterlockedExchange(&s.status, RPC);
	SetEvent(s.signal);
	WaitForSingleObject(s.resume, INFINITE);
	workerAcquire();
	if (call.failed)
		throw std::runtime_error(call.error[0] ? call.error : name);
}
void checkpoint()
{
	if (!onWorker())
		return;
	State &s = *active;
	if (InterlockedCompareExchange(&s.cancel, 0, 0))
		throw Cancelled();
	if (!InterlockedCompareExchange(&s.pause, 0, 0))
		return;
	workerRelease();
	InterlockedExchange(&s.status, PARKED);
	SetEvent(s.signal);
	WaitForSingleObject(s.resume, INFINITE);
	workerAcquire();
	if (InterlockedCompareExchange(&s.cancel, 0, 0))
		throw Cancelled();
}
inline __int64 cpuTicks()
{
	FILETIME c, e, k, u;
	if (!GetThreadTimes(GetCurrentThread(), &c, &e, &k, &u))
		return 0;
	ULARGE_INTEGER a, b;
	a.LowPart = k.dwLowDateTime;
	a.HighPart = k.dwHighDateTime;
	b.LowPart = u.dwLowDateTime;
	b.HighPart = u.dwHighDateTime;
	return a.QuadPart + b.QuadPart;
}
inline void record()
{
	State &s = *active;
	Diagnostics::event("fluid.rpc",s.calls,s.yields,s.workerCpu/10000,s.view.paintBlocked);
	Diagnostics::event("fluid.orders",s.queued,s.executed,s.dropped,s.messages.size());
	Diagnostics::event("fluid.popup",s.popupQueued,s.popupReleased,s.popupDropped,s.popups.size());
	const char *path = getenv("C2C_WORLD_WORKER_LOG");
	if (!path || !*path)
		return;
	FILE *f = fopen(path, "a");
	if (!f)
		return;
	fseek(f, 0, SEEK_END);
	if (ftell(f) == 0)
		fprintf(f,
		        "turn\tworkerThread\tcreations\trpcCalls\tyields\tqueued\texecuted\tdropped\tstartQpc\tendQpc\tworkerCp"
		        "u100ns\terror\tviewBegins\tviewEnds\tinputCaptured\tinputDelivered\tpaintsBlocked\twindowFound\n");
	fprintf(f, "%d\t%lu\t%u\t%u\t%u\t%u\t%u\t%u\t%I64d\t%I64d\t%I64d\t%s\t%u\t%u\t%u\t%u\t%u\t%d\n", s.turn,
	        (unsigned long)workerThread, s.task.creations(), s.calls, s.yields, s.queued, s.executed, s.dropped,
	        s.started, s.finished, s.workerCpu, s.error, s.view.begins, s.view.ends, s.view.captured, s.view.delivered,
	        s.view.paintBlocked, (int)s.view.windowFound);
	fclose(f);
	const std::string cursor = std::string(path) + ".cursor.tsv";
	f = fopen(cursor.c_str(), "a");
	if (f)
	{
		fseek(f, 0, SEEK_END);
		if (!ftell(f))
			fprintf(f, "turn\tcursorRestores\tblockedMessage\tinputFrames\tcaptured\tdelivered\tbuffered\tcommitted\n");
		fprintf(f, "%d\t%u\t%u\t%u\t%u\t%u\t%u\t%u\n", s.turn, s.view.cursorRestores, (unsigned)s.view.blockedMessage,
		        s.inputFrames, s.view.captured, s.view.delivered, s.queued, s.executed);
		fclose(f);
	}
	const std::string methods = std::string(path) + ".calls.tsv";
	f = fopen(methods.c_str(), "a");
	if (!f)
		return;
	fseek(f, 0, SEEK_END);
	if (ftell(f) == 0)
		fprintf(f, "turn\tmethod\trpcCalls\tcacheHits\tbatchedCalls\n");
	for (State::Methods::const_iterator i = s.methods.begin(); i != s.methods.end(); ++i)
		fprintf(f, "%d\t%s\t%u\t%u\t%u\n", s.turn, i->first, i->second.rpc, i->second.cached, i->second.batched);
	fclose(f);
	const std::string timing = std::string(path) + ".handoff.tsv";
	f = fopen(timing.c_str(), "a");
	if (f)
	{
		LARGE_INTEGER hz;
		QueryPerformanceFrequency(&hz);
		fseek(f, 0, SEEK_END);
		if (!ftell(f))
			fprintf(f, "turn\tsource\tacceptedQpc\tfirstCollectQpc\tfirstInputQpc\tuiAllowedQpc\tqpcHz\n");
		fprintf(f, "%d\t%d\t%I64d\t%I64d\t%I64d\t%I64d\t%I64d\n", s.turn, s.acceptedSource, s.acceptedQpc,
		        s.view.firstCollectQpc, s.view.firstInputQpc, s.view.releasedQpc, hz.QuadPart);
		fclose(f);
	}

	const std::string buffer = std::string(path) + ".buffer.tsv";
	f = fopen(buffer.c_str(), "a");
	if (f)
	{
		fseek(f, 0, SEEK_END);
		if (!ftell(f))
			fprintf(f, "turn\tinputFrames\tbuffered\tcommitted\tremaining\tpending\n");
		fprintf(f, "%d\t%u\t%u\t%u\t%u\t%d\n", s.turn, s.inputFrames, s.queued, s.executed, (unsigned)s.messages.size(),
		        (int)pending());
		fclose(f);
	}
	const std::string popup = std::string(path) + ".popups.tsv";
	f = fopen(popup.c_str(), "a");
	if (f)
	{
		fseek(f, 0, SEEK_END);
		if (!ftell(f))
			fprintf(f, "turn\tqueued\treleased\tdropped\tremaining\tordersCommitted\n");
		fprintf(f, "%d\t%u\t%u\t%u\t%u\t%u\n", s.turn, s.popupQueued, s.popupReleased, s.popupDropped,
		        (unsigned)s.popups.size(), s.executed);
		fclose(f);
	}
}
static void run(void *)
{
	State &s = *active;
	workerThread = GetCurrentThreadId();
	workerAcquire();
	const __int64 cpu = cpuTicks();
	try
	{
		s.callback(s.context);
	}
	catch (const Cancelled &)
	{
	}
	catch (const std::exception &e)
	{
		strncpy(s.error, e.what(), sizeof(s.error) - 1);
		s.error[sizeof(s.error) - 1] = 0;
	}
	catch (...)
	{
		strcpy(s.error, "Unhandled world worker exception");
	}
	s.workerCpu = cpuTicks() - cpu;
	s.finished = ticks();
	workerRelease();
	InterlockedExchange(&s.status, DONE);
	SetEvent(s.signal);
}
// Normal UI frames must keep the original EXE interfaces during startup.
// Only begin() needs to allocate Python state and install the engine facade.
// Once initialized, keep publishing deferred popups across ordinary frames.
void poll()
{
	if (!active || pending() || rpcDepth || active->popupPublishing)
		return;
	publishPopups();
	if (active && mode() == 0 && active->popups.empty() && !active->popupAwaiting)
		shutdown();
}
void initialize()
{
	if (!enabled())
		return;
	if (active)
	{
		publishPopups();
		return;
	}
	installExitPython();
	active = new State();
	State &s = *active;
	s.owner = (int)GC.getGame().getActivePlayer();
	s.planning = s.owner >= 0 && GET_PLAYER((PlayerTypes)s.owner).isHumanPlayer();
	PyEval_InitThreads();
	s.python = PyThreadState_New(PyThreadState_Get()->interp);
	s.signal = CreateEvent(NULL, FALSE, FALSE, NULL);
	s.resume = CreateEvent(NULL, FALSE, FALSE, NULL);
	if (!s.python || !s.signal || !s.resume)
		throw std::runtime_error("World worker initialization failed");
	s.planning = false;
	installEngineFacade();
	installPopupPython();
	worldRuntimeInstalled = true;
	if (continuous())
		Win32::update_hooks();
}
inline bool testQueue()
{
	const char *p = getenv("C2C_WORLD_WORKER_QUEUE_TEST");
	return p && atoi(p) != 0;
}
inline void planningFrame()
{
	if (!testQueue())
		return;
	CyArgsList args;
	testPlanning = true;
	try
	{
		CvEventReporter::getInstance().genericEvent("worldWorkerPlanning", args.makeFunctionArgs());
	}
	catch (...)
	{
		testPlanning = false;
		throw;
	}
	testPlanning = false;
}
inline bool ownerValid()
{
	return active && active->owner >= 0 && active->owner < MAX_PLAYERS &&
	       GC.getGame().getActivePlayer() == active->owner && GET_PLAYER((PlayerTypes)active->owner).isAlive() &&
	       GET_PLAYER((PlayerTypes)active->owner).isHumanPlayer(testQueue());
}
inline void clearMessages(std::vector<CvMessageData *> &list)
{
	for (unsigned i = 0; i < list.size(); ++i)
		delete list[i];
	list.clear();
}
// One FIFO, merged immediately after world computation. Nothing waits for the
// next End Turn, and ordinary idle-turn commands never enter this buffer.
inline void publishMessages()
{
	State &s = *active;
	if (s.cancel || !ownerValid())
	{
		s.dropped += (unsigned)(s.messages.size() + s.publicationMessages.size());
		clearMessages(s.messages);
		clearMessages(s.publicationMessages);
		s.preview.clear();
		s.cityPreview.clear();
		s.citizens.clear();
		s.endRequested = s.planning = false;
		return;
	}
	s.replaying = true;
	s.planning = false;
	s.preview.clear();
	s.cityPreview.clear();
	s.citizens.clear();
	try
	{
		for (unsigned i = 0; i < s.messages.size(); ++i)
		{
			CvMessageData *m = s.messages[i];
			s.messages[i] = NULL;
			try
			{
				m->Execute();
			}
			catch (...)
			{
				delete m;
				throw;
			}
			delete m;
			++s.executed;
			Diagnostics::event("fluid.commit",s.executed);
		}
	}
	catch (...)
	{
		s.replaying = false;
		clearMessages(s.messages);
		throw;
	}
	s.messages.clear();
	s.replaying = false;
}
inline bool presentInput()
{
	State &s = *active;
	bool fixture = false;
#ifdef C2C_WORKER120_DIAGNOSTICS
	static bool tested = false;
	const char *test = getenv("C2C_WORLD_INPUT_TEST");
	fixture = !tested && test && atoi(test) != 0;
	if (fixture)
		tested = true;
#endif
	if (!continuous() || s.cancel || (!fixture && !s.view.hasPreviewInput()))
		return false;
	// The EXE presents its frame only after CvGame::update returns. Keep the
	// worker blocked, the GIL on main and the preview active across that frame.
	// This handoff is input-driven, never a periodic simulation timeslice.
	++rpcDepth;
	s.inputFrame = true;
	++s.inputFrames;
	try
	{
		flushEngineBatch();
		s.view.previewBegin();
		prepareInputPresentation();
#ifdef C2C_WORKER120_DIAGNOSTICS
		if (fixture)
		{
			CyArgsList args;
			CvEventReporter::getInstance().genericEvent("worldWorkerBufferedInput", args.makeFunctionArgs());
		}
#endif
		s.view.dispatchPreviewInput();
		redrawInputPresentation();
		s.view.redrawPreview();
		TurnPhaseTiming::firstPreview();
		DWORD duration = 16;
#ifdef C2C_WORKER120_DIAGNOSTICS
		if (fixture)
		{
			CyArgsList args;
			CvEventReporter::getInstance().genericEvent("worldWorkerPreviewDrawn", args.makeFunctionArgs());
			const char *hold = getenv("C2C_WORLD_INPUT_HOLD_MS");
			if (hold)
				duration = std::max(16, std::min(30000, atoi(hold)));
		}
#endif
		s.renderUntil = GetTickCount() + duration;
		s.renderPending = true;
	}
	catch (...)
	{
		s.view.previewEnd();
		s.inputFrame = false;
		--rpcDepth;
		throw;
	}
	--rpcDepth;
	return true;
}
bool begin(void (*callback)(void *), void *context, bool limitRedraw)
{
	// A second End Turn must not replace the callback/input of an active job.
	if (pending() || !enabled() || mode() == 0)
		return false;
	if (!active)
	{
		// No turn work has started. A failed hook or event allocation can still
		// fall back to the ordinary doTurn without executing any phase twice.
		try
		{
			initialize();
		}
		catch (const std::exception &)
		{
			shutdown();
			if (PyErr_Occurred())
				PyErr_Clear();
			return false;
		}
	}
	else
		publishPopups();
	if (!active || pending() || mode() == 0)
		return false;
	ValueTask::finishContinuations();
	State &s = *active;
	s.plots.count = 0;
	s.plots.enabled = limitRedraw && continuous();
	s.callback = callback;
	s.context = context;
	s.turn = GC.getGame().getGameTurn();
	s.owner = (int)GC.getGame().getActivePlayer();
	s.planning = true;
	s.endRequested = false;
	s.finishedTurn = -1;
	s.calls = s.yields = 0;
	s.started = ticks();
	s.finished = s.workerCpu = 0;
	s.error[0] = 0;
	s.cancel = s.pause = 0;
	s.status = RUNNING;
	invalidateObjectText();
	s.methods.clear();
	const char *statsPath = getenv("C2C_WORLD_WORKER_LOG");
	s.collectMethodStats = statsPath && *statsPath;
	s.updaterQueued = false;
	s.planningHuman = s.owner >= 0 && GET_PLAYER((PlayerTypes)s.owner).isAlive() &&
	                  GET_PLAYER((PlayerTypes)s.owner).isHumanPlayer(testQueue());
	s.queued = s.executed = s.dropped = s.replaced = s.inputFrames = 0;
	s.preview.clear();
	s.cityPreview.clear();
	s.citizens.clear();
	s.renderPending = s.inputFrame = false;
	s.popupQueued = s.popupReleased = s.popupDropped = 0;
	s.popupReady = false;
	s.acceptedQpc = endTurnOwner == s.owner && endTurnNumber == s.turn ? endTurnQpc : 0;
	s.acceptedSource = s.acceptedQpc ? endTurnSource : 0;

	planningFrame();
	if (continuous())
	{
		Win32::update_hooks();
		captureEngineView();
		s.view.begin();
	}
#ifndef C2C_WORLD_NATIVE_FIXTURE
	if (continuous() && !s.view.windowFound)
	{
		// No worker or GIL handoff has begun. Let CvGame::doTurn execute its normal
		// synchronous path; a transient window state must not terminate the game.
		s.view.end(false);
		s.planning = false;
		s.status = IDLE;
		s.callback = NULL;
		s.context = NULL;
		const char *path = getenv("C2C_WORLD_WORKER_LOG");
		if (path && *path)
		{
			const std::string name = std::string(path) + ".fallback.tsv";
			FILE *f = fopen(name.c_str(), "a");
			if (f)
			{
				fseek(f, 0, SEEK_END);
				if (!ftell(f))
					fprintf(f, "turn\treason\n");
				fprintf(f, "%d\tno verified game window; synchronous world resolution\n", s.turn);
				fclose(f);
			}
		}
		return false;
	}
#endif
	if (mode() == 2)
	{
		s.serialRunning = true;
		try
		{
			callback(context);
		}
		catch (...)
		{
			s.serialRunning = false;
			discardPopups();
			if (continuous())
				s.view.end(false);
			throw;
		}
		s.serialRunning = false;
		s.finished = ticks();
		publishMessages();
		s.popupReady = true;
		publishPopups();
		if (continuous())
			s.view.end(true);
		record();
		return true;
	}
	originalDll()->getInterfaceIFace()->setEndTurnMessage(false);
	InterlockedExchange(&worldPending, 1);
	mainRelease();
	if (!s.task.start(run, NULL, false, true))
	{
		mainAcquire();
		InterlockedExchange(&worldPending, 0);
		s.status = IDLE;
		if (continuous())
			s.view.end(true);
		s.planning = false;
		return false;
	}
	if (continuous())
		TurnPhaseTiming::ready();
	return true;
}
void noteTurnFinished(int turn)
{
	if (active && inSimulation())
		active->finishedTurn = turn;
}
bool pump()
{
	if (!pending())
		return true;
	static bool pumping = false;
	if (pumping || publishing || rpcDepth || inSimulation())
		return false;
	struct Guard
	{
		bool &flag;
		Guard(bool &f) : flag(f)
		{
			flag = true;
		}
		~Guard()
		{
			flag = false;
		}
	} guard(pumping);
	State &s = *active;
	LARGE_INTEGER hz;
	QueryPerformanceFrequency(&hz);
	if (s.renderPending)
	{
		// Main owns the live world until the EXE has had its render opportunity.
		// Cancellation must not wait for a private screenshot-fixture hold.
		if (!s.cancel && (LONG)(GetTickCount() - s.renderUntil) < 0)
			return false;
		s.view.previewEnd();
		s.inputFrame = s.renderPending = false;
		if (s.status == RPC)
			s.call = NULL;
		InterlockedExchange(&s.pause, 0);
		mainRelease();
		InterlockedExchange(&s.status, RUNNING);
		SetEvent(s.resume);
	}
	const char *budget = getenv("C2C_WORLD_WORKER_SLICE_MS");
	const int slice = budget ? std::max(1, std::min(50, atoi(budget))) : 8;
	const __int64 until = ticks() + hz.QuadPart * slice / 1000;
	mainRelease();
	DWORD nextInput = GetTickCount();
	if (s.status == PARKED)
	{
		InterlockedExchange(&s.pause, 0);
		InterlockedExchange(&s.status, RUNNING);
		SetEvent(s.resume);
	}
	for (;;)
	{
		const LONG status = InterlockedCompareExchange(&s.status, 0, 0);
		if (status == RPC)
		{
			mainAcquire();
			++rpcDepth;
			bool render = false;
			try
			{
				if (continuous() && s.call->presentationBarrier)
					flushEngineBatch();
				s.call->execute();
				if (continuous())
				{
					if (s.call->presentationBarrier)
						refreshEngineView();
					render = presentInput();
				}
			}
			catch (const std::exception &e)
			{
				s.call->failed = true;
				strncpy(s.call->error, e.what(), sizeof(s.call->error) - 1);
				s.call->error[sizeof(s.call->error) - 1] = 0;
			}
			catch (...)
			{
				s.call->failed = true;
				strcpy(s.call->error, "Unknown main-thread engine exception");
			}
			--rpcDepth;
			if (render)
			{
				++s.yields;
				return false;
			}
			s.call = NULL;
			InterlockedExchange(&s.pause, 0);
			mainRelease();
			InterlockedExchange(&s.status, RUNNING);
			SetEvent(s.resume);
		}
		else if (status == DONE)
		{
			mainAcquire();
			s.task.wait();
			InterlockedExchange(&publishing, 1);
			InterlockedExchange(&worldPending, 0);
			s.status = IDLE;
			if (continuous())
			{
				if (!s.cancel && !s.error[0])
				{
					++rpcDepth;
					try
					{
						flushEngineBatch();
						executeCompletions(false);
					}
					catch (...)
					{
						discardCompletions();
						--rpcDepth;
						InterlockedExchange(&publishing, 0);
						s.view.end(false);
						throw;
					}
					--rpcDepth;
				}
				if (s.cancel || s.error[0])
					discardCompletions();
				for (unsigned i = 0; i < s.glows.size(); ++i)
					delete s.glows[i];
				s.glows.clear();
				s.glowIndex.clear();
				s.promotionIndex.clear();
				s.dirty.clear();
				s.plots.count = 0;
				s.finished = ticks();
			}
			if (s.error[0])
			{
				discardPopups();
				InterlockedExchange(&publishing, 0);
				if (continuous())
					s.view.end(false);
				record();
				throw std::runtime_error(s.error);
			}
			try
			{
				publishMessages();
				s.popupReady = true;
				publishPopups();
			}
			catch (...)
			{
				discardCompletions();
				discardPopups();
				InterlockedExchange(&publishing, 0);
				if (continuous())
					s.view.end(false);
				throw;
			}
			InterlockedExchange(&publishing, 0);
			if (continuous())
				s.view.end(!s.cancel);
			if (continuous())
			{
				if (!s.cancel)
				{
					++rpcDepth;
					try
					{
						// Named BUG saves own a copy of the path, never a Python object.
						for (unsigned i = 0; i < s.pythonSaves.size(); ++i)
							s.pythonSaves[i]->execute();
						executeCompletions(true);
					}
					catch (...)
					{
						discardCompletions();
						--rpcDepth;
						throw;
					}
					--rpcDepth;
				}
				discardCompletions();
			}
			if (!s.cancel)
				TurnPhaseTiming::finish(TurnBatch::enabled());
			else Diagnostics::cancel();
			record();
			if (s.endRequested && !s.popupAwaiting && s.popups.empty() && s.owner >= 0 &&
			    GET_PLAYER((PlayerTypes)s.owner).isTurnActive())
				GET_PLAYER((PlayerTypes)s.owner).setEndTurn(true);
			return true;
		}
		else if (status == PARKED)
		{
			mainAcquire();
			if (continuous())
			{
				if (presentInput())
				{
					++s.yields;
					return false;
				}
				InterlockedExchange(&s.pause, 0);
				mainRelease();
				InterlockedExchange(&s.status, RUNNING);
				SetEvent(s.resume);
			}
			else
			{
				++s.yields;
				return false;
			}
		}
		if (continuous())
		{
			const DWORD now = GetTickCount();
			if ((LONG)(now - nextInput) >= 0)
			{
				s.view.collect();
				if (s.view.hasPreviewInput())
					InterlockedExchange(&s.pause, 1);
				nextInput = now + 8;
			}
		}
		else if (ticks() >= until)
			InterlockedExchange(&s.pause, 1);
		WaitForSingleObject(s.signal, 1);
	}
}
bool deferEndTurn(int owner, bool end)
{
	if (active && !inSimulation() && (!rpcDepth || inputPresentation()) && owner == active->owner &&
	    (!active->popups.empty() || active->popupAwaiting))
	{
		active->endRequested = end;
		return true;
	}
	if (!active || !planningView(owner))
		return false;
	if (!end)
	{
		active->endRequested = false;
		return pending();
	}
	if (pending())
	{
		active->endRequested = true;
		return true;
	}
	return false;
}
bool deferMessage(CvMessageData *message)
{
	if (!active || !pending() || !planningView(active->owner))
		return false;
	State &s = *active;
	const GameMessageTypes type = message->getType();
	if (type == GAMEMESSAGE_TURN_COMPLETE)
	{
		if (!pending())
			return false;
		s.endRequested = true;
		delete message;
		return true;
	}
	Diagnostics::event("fluid.buffer",type,s.queued,s.executed);
	s.messages.push_back(message);
	++s.queued;
	if (inputPresentation())
		previewMessage(message);
	return true;
}
bool deferEngineMessage(CvMessageData *message)
{
	return deferMessage(message);
}
void shutdown()
{
	requestedDynamicTurns = false;
	endTurnQpc = 0;
	endTurnOwner = endTurnNumber = -1;
	endTurnSource = 0;
	if (!active)
	{
		return;
	}
	State &s = *active;
	if (pending())
	{
		InterlockedExchange(&s.cancel, 1);
		while (pending())
			pump();
	}
	s.task.shutdown();
	mainAcquire();
	discardCompletions();
	endTurnQpc = 0;
	endTurnOwner = endTurnNumber = -1;
	endTurnSource = 0;
	WorldTurnView::FrozenView::cancelPending();
	for (unsigned i = 0; i < s.messages.size(); ++i)
		delete s.messages[i];
	s.messages.clear();
	for (unsigned i = 0; i < s.publicationMessages.size(); ++i)
		delete s.publicationMessages[i];
	s.publicationMessages.clear();
	discardPopups();
	removePopupPython();
	removeEngineFacade();
	if (s.python)
	{
		PyThreadState_Clear(s.python);
		PyThreadState_Delete(s.python);
	}
	if (s.signal)
		CloseHandle(s.signal);
	if (s.resume)
		CloseHandle(s.resume);
	delete active;
	active = NULL;
	workerThread = 0;
	worldRuntimeInstalled = false;
}
} // namespace WorldTurn
#include "WorldTurnPopupPython.inl"
