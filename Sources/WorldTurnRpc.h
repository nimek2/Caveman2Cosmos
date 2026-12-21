#pragma once
#include <vector>
struct OrderData;
class CvDLLUtilityIFaceBase;
class CvMessageData;
class CvCity;
class CvPlot;
namespace WorldTurn
{
struct Call
{
	bool afterWorldPublication;
	bool presentationBarrier;
	bool failed;
	char error[384];
	Call() : afterWorldPublication(false), presentationBarrier(true), failed(false)
	{
		error[0] = 0;
	}
	virtual ~Call()
	{
	}
	virtual void execute() = 0;
};
bool requestedFor(int owner, int turn);
void setFluidEndTurn(bool enabled);
void requestAutoSave(bool initial = false);
void submitPythonAutoSave(Call* request);
bool enabled();
bool onWorker();
bool inSimulation();
bool pending();
bool planningView(int owner);
bool awaitingEnd();
CvDLLUtilityIFaceBase *originalDll();
void dispatch(Call &, const char *);
void checkpoint();
bool begin(void (*run)(void *), void *, bool limitRedraw = false);
bool pump();
void shutdown();
void initialize();
void poll();
bool deferEndTurn(int owner, bool end);
void acceptedEndTurn(int owner, bool autoplay = false);
bool deferMessage(::CvMessageData *message);
void noteTurnFinished(int turn);
bool continuous();
void noteCached(const char *);
bool batchDirty(int domain, int bit, bool value);
bool pendingDirty(int domain, int bit, bool &value);
bool deferCompletion(Call *, const char *);
int replayModifier(int key);
bool engineRpcActive();
bool inputPresentation();
bool previewPromotion(int owner, int unit, int promotion);
int previewLevels(int owner, int unit);
int previewRetrains(int owner, int unit);
const std::vector<OrderData> *previewCityOrders(int owner, int city);
struct CitizenPreviewState;
const CitizenPreviewState *previewCitizens(int owner, int city);
CitizenPreviewState *editCitizenPreview(int owner, int city);
bool projectingCitizenInput();
CvCity *previewWorkingCity(const CvPlot &, bool &found, bool overrideCity = false);
bool previewWorkingCityOverride(CvPlot &, const CvCity *);
} // namespace WorldTurn
