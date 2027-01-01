#pragma once

// Shared, synchronous game-to-bridge interface. All pointers refer to the
// caller's storage for the duration of the call. Only keys survive it.
namespace UnitMotion
{
    // Each KFM set reserves 1000 IDs. Index the game's DefaultTo links
    // by the category's BaseID, independent of the current animation set.
    struct Defaults {
        unsigned next[1000];
        unsigned unitPages;
    };
    typedef void (__cdecl *SetDefaults)(const Defaults*);
    // One marker per threatened plot, plus the head of the current selection.
    enum RingStyle { NoRing, FullMoves, PartialMoves, SpentMoves, EnemyRing };
    struct Ring {
        int x,y;
        float z;
        RingStyle style;
    };
    struct RingView {
        int width,height,wrap;
        float step;
        const Ring* rings;
        unsigned count;
    };
    typedef bool (__cdecl *ShowRings)(const RingView*);
    // The selected-unit widget uses the first mesh and its interface scale.
    enum PreviewView { LandView, AirView, SeaView };
    struct Preview {
        const char *nif,*kfm;
        float scale,r,g,b;
        PreviewView view;
        int x,y,width,height;
    };
    typedef bool (__cdecl *ShowPreview)(const Preview*);
    struct Tile {
        const void* key;
        int x,y;
        float z;
    };
    struct Spot {
        float x,y,turn;
    };
    // Extra style bits are used only after the projectile export accepts
    // the current XML. Existing bridges still see the original boolean.
    enum { Mechanical=1, Siege=2, PromotionReady=4 };
    struct Projectile {
        const char* tag;
        const char* path;
        float scale,speed,arc;
    };
    typedef bool (__cdecl *SetProjectiles)(const Projectile*,unsigned);
    struct Style {
        unsigned smooth,hover,belowWater;
        float pad;
        float maxSpeed;
        unsigned damage;
        unsigned mechanical;
        unsigned exempt;
        float exchange;
        float deathDelay;
        float range;
        const char* shadow;
        const char* trail;
        float resolution;
        float falloff;
        float delay;
        float taper;
        float length;
        float width;
        float shadowScale;
        float turnRate,heading,bank;
    };
    // Same ordering as AnimationOperatorTypes in CvEnums.h.
    enum Operator { Random=1001,Set,Branch,Add,Greater,Less,Load,Select,Skip,
                    Increment,Ranged,ClearDamage,Damage };
    struct Instruction { int code; float value; };
    struct Sequence {
        unsigned count,mission;
        Instruction entries[32];
    };
    struct Flyby {
        float height,before,after,dx,dy;
        unsigned action;
    };
    struct Actor {
        Flyby flyby;
        Sequence sequence;
        Style style[32];
        Spot spots[32];
        unsigned placed,selectedIndex;
        float selectedSpacing;
        unsigned regular;
        unsigned role[32];
        const void* key;
        unsigned count;
        const char* nif[32];
        const char* kfm[32];
        float scale[32];
        float params[8];
        unsigned ranged;
        unsigned wrap;
        float ground;
    };
    typedef bool (__cdecl *Place)(const void*,const Actor*,int,int,int,int,float);
    struct Request {
        int width,height;
        float step;
        unsigned milliseconds;
        unsigned count;
        const Tile* tiles;
        const Actor* actor;
    };
    struct Round {
        unsigned alive[2], wave, ranged;
    };
    struct Duel {
        int width,height;
        float step,slice;
        unsigned milliseconds,count;
        Tile tiles[2];
        Actor actors[2];
        const Round* rounds;
    };
    typedef bool (__cdecl *Fight)(const Duel*);
    struct Cue {
        unsigned side,milliseconds;
        float x,y,z,angle;
        char tag[96];
    };
    struct WorkSound { const void* actor; char tag[96]; };
    typedef unsigned (__cdecl *PollWork)(WorkSound*,unsigned);
    // A caller-owned buffer populated synchronously at motion or battle submission.
    // Keep the original 0/1 advance hint compatible with older bridges.
    enum { AdvanceAfterRetreat=2 };
    struct Events {
        unsigned advance,count,capacity;
        Cue* cues;
    };
    enum SpecialMode { Warm=0, Parachute, Missile, Intercepted };
    enum ActionResult { Unsupported, Loading, Started, NoClip };
    // A null tile list prefetches art. The owner key identifies a presentation,
    // not a live game unit. Loading never blocks the game thread.
    typedef ActionResult (__cdecl *Bombard)(const Request*, Events*, unsigned* start);
    typedef ActionResult (__cdecl *Action)(unsigned category, const Request*, Events*, unsigned* start, unsigned* duration);
    // The bridge returns the authored duration and the same clock used by
    // the GPU. Only a presentation key survives the lifetime of a missile.
    typedef bool (__cdecl *Special)(SpecialMode, const Request*, Events*, unsigned* start, unsigned* duration);
    typedef bool (__cdecl *FightWithEvents)(const Duel*,Events*);
    typedef bool (__cdecl *SubmitWithEvents)(const void*,const Request*,Events*,unsigned* start);
    typedef bool (__cdecl *Submit)(const void*, const Request*);
}
