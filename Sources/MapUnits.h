#pragma once

class CvUnit;
class CvPlot;
class CvMap;
class NiPoint3;
class CvSelectionGroup;

namespace WorldTurn { struct UnitMotionPreview; struct StableBattle; }
namespace MapUnits
{
    // A mission can consume its unit or finish a nested order before the
    // caller checks its timer. Record acceptance on the issuing stack only.
    struct Order
    {
        explicit Order(const CvSelectionGroup& group);
        ~Order();
        const CvSelectionGroup* group;
        Order* parent;
        // A group can mix GPU actors with native fallbacks.
        bool submitted, native;
        void complete();
        bool needsTimer() const;
    };
    bool holdsBattleCamera();
    bool fluidGraphics();
    bool unitGraphics(const char* operation);
    bool terrainGraphics(const char* operation);
    bool redirectTileArt(int x,int y);
    void nativeGraphics(const char* operation);
    void reportGraphics(int turn);
    bool publishingMovement();
    void previewActivity(CvUnit& unit);
    bool previewWorker(CvUnit& unit,const void* key);
    void clearWorker(const void* key);
    bool previewBombard(CvUnit& unit,CvPlot& target,const void* key);
    void clearBombard(const void* key);
    bool previewLeg(CvUnit& unit,const void* key,int from,int to,unsigned milliseconds);
    bool previewRoute(CvUnit& unit,WorldTurn::UnitMotionPreview& preview,unsigned milliseconds);
    bool previewBattle(CvUnit& unit,CvUnit& defender,WorldTurn::UnitMotionPreview& preview,WorldTurn::StableBattle* stable);
    void clearPreview(WorldTurn::UnitMotionPreview& preview);
    void commission(CvUnit& unit,MissionTypes mission);
    bool sabotage(CvUnit* spy,const CvPlot& target,bool nuclear);
    void triggerEffect(int effect,NiPoint3 position,float angle=0);
    bool deferEffect(int effect,NiPoint3 position,float angle);
    bool deferSound(const char* sound,NiPoint3 position);
    bool deferSound(int id,int type,NiPoint3 position);
    bool deferResult(PlayerTypes player,bool force,int length,const CvWString& text,const char* sound,
                     InterfaceMessageTypes type,const char* icon,ColorTypes color,int x,int y,bool off,bool on);
    bool preview(int x,int y,int width,int height);
    void configure(bool enable);
    void reset();
    void update(const CvMap& map, bool enabled, bool globe);
    bool retainsPlots();
    bool retained(const CvUnit& unit);
    void mark(const CvPlot* plot);
    void wake(CvUnit& unit);
    bool execute(CvUnit& unit,float seconds,bool combat);
    void forget(const CvUnit& unit);
}
