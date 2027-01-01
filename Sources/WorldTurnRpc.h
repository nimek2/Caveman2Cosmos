#pragma once
#include <vector>
struct OrderData;
class CvDLLUtilityIFaceBase;
class CvMessageData;
class CvCity;
class CvPlot;
class CvUnit;
class CvSelectionGroup;
namespace WorldTurn {
struct Call {bool afterWorldPublication;bool presentationBarrier;bool failed;char error[384];Call():afterWorldPublication(false),presentationBarrier(true),failed(false){error[0]=0;}virtual ~Call(){}virtual void execute()=0;};
void requestAutoSave(bool initial=false);
bool enabled();bool onWorker();bool inSimulation();bool pending();bool planningView(int owner);bool awaitingEnd();
CvDLLUtilityIFaceBase* originalDll();void dispatch(Call&,const char*);
void checkpoint();bool begin(void (*run)(void*),void*);bool pump();void shutdown();
void initialize();void poll();void autoplayBoundary(int owner);bool deferEndTurn(int owner,bool end);void executeOrders(int owner);
void acceptedEndTurn(int owner, bool autoplay=false);
bool canPlanProduction(int owner);
bool beginProductionPlanning(int owner);
bool deferMessage(::CvMessageData* message);void noteTurnFinished(int turn);
bool continuous();void noteCached(const char*);bool batchDirty(int domain,int bit,bool value);bool pendingDirty(int domain,int bit,bool& value);
bool deferCompletion(Call*,const char*);int replayModifier(int key);
bool engineRpcActive();
bool playerControl();
bool publishingMission();
bool previewedMove(int owner,int id,int destination);
void presentPlanningSlice();
bool inputPresentation();bool previewPromotion(int owner,int unit,int promotion);int previewLevels(int owner,int unit);
int previewRetrains(int owner,int unit);
const std::vector<OrderData>* previewCityOrders(int owner,int city);
struct CitizenPreviewState;
const CitizenPreviewState* previewCitizens(int owner,int city);
CitizenPreviewState* editCitizenPreview(int owner,int city);
bool projectingCitizenInput();
bool unitInput(int owner);
int presentationTurn();
bool manualCommerce(int owner);
int pendingUpgrade(int owner,int unit);
__int64 upgradeBudget(int owner);
int upgradeCount(int owner);
bool cycleUnitInput(bool forward,bool workers,bool camera);
int previewUnitMoves(int owner,int unit,bool* attacked=NULL);
CvUnit* previewCombatUnit(const CvUnit* unit);
int registerGraphicalCopy(CvUnit* unit,int owner);
CvUnit* graphicalUnit(int owner,int id);
CvSelectionGroup* graphicalGroup(int owner,int id);
CvCity* previewWorkingCity(const CvPlot&,bool& found,bool overrideCity=false);
bool previewWorkingCityOverride(CvPlot&,const CvCity*);
}
