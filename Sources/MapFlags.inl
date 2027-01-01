#include "FlagColorScope.h"

// Only the current map owns flag instances. The simulation
// can mark bits, but the render thread alone touches the bridge.
namespace MapFlags
{
    struct Style
    {
        const wchar_t* decal;
        DWORD primary, secondary;
        int era, count, white;
        float height;
    };
    struct View
    {
        int width, height;
        float scale;
        unsigned wrap;
        bool nativeGround;
    };
    typedef bool (__cdecl *Apply)(int, int, const Style*, const Style*, View*);
    static Apply apply;
    static const CvMap* owner;
    static PlayerTypes viewer = NO_PLAYER;
    static std::vector<LONG> dirty;
    static volatile LONG pending;
    static std::vector<unsigned> live;
    static bool displayed, nativeGround;

    bool active() { return owner != NULL; }
    bool needsHeight() { return nativeGround; }

    void reset()
    {
        if (apply) apply(-1, -1, NULL, NULL, NULL);
        apply = NULL;
        owner = NULL;
        viewer = NO_PLAYER;
        dirty.clear();
        live.clear();
        pending = 0;
    }

    void sync(const CvMap& map, bool enabled, bool show)
    {
        const PlayerTypes active = GC.getGame().getActivePlayer();
        enabled = enabled && active != NO_PLAYER;
        if (owner != &map || viewer != active || !enabled)
        {
            const bool restore = owner == &map;
            if (owner) reset();
            if (enabled)
            {
                HMODULE module = GetModuleHandleA("d3d9.dll");
                Apply fn = module ? reinterpret_cast<Apply>(GetProcAddress(module, "C2CMapFlags1")) : NULL;
                View view = { map.getGridWidth(), map.getGridHeight(), GC.getPLOT_SIZE(),
                    unsigned(map.isWrapX() | (map.isWrapY() << 1)), false };
                if (fn && fn(-1, 0, NULL, NULL, &view))
                {
                    nativeGround = view.nativeGround;
                    owner = &map;
                    viewer = active;
                    apply = fn;
                    dirty.assign((map.numPlots()+31)/32, 0);
                    live.assign(dirty.size(), 0);
                    displayed = !show;
                }
            }
            if (restore || apply)
                for (int i = 0; i < map.numPlots(); ++i)
                {
                    CvPlot* p = map.plotByIndex(i);
                    if (p->getNumUnits() || p->isFlagDirty()) p->setFlagDirty(true);
                }
        }
        if (apply && displayed != show)
        {
            displayed = show;
            apply(-1, show ? 2 : 1, NULL, NULL, NULL);
        }
    }

    void mark(const CvPlot& plot)
    {
        if (!owner) return;
        const int i = owner->plotIndexIfOwned(&plot);
        if (i < 0) return;
        _InterlockedOr(&dirty[i/32], 1u << (i%32));
        if (!pending) InterlockedExchange(&pending, 1);
    }

    bool flush(CvMap& map)
    {
        if (owner != &map || WorldTurn::inSimulation()) return false;
        // Keep actual flag edits pending while the layer is globally hidden.
        if (CvPlotPaging::landmarksOnly() && MapUnits::retainsPlots()) return true;
        if (!pending || !InterlockedExchange(&pending, 0)) return true;
        for (size_t b = 0; b < dirty.size(); ++b)
        {
            if (!dirty[b]) continue;
            unsigned bits = InterlockedExchange(&dirty[b], 0);
            for (int i = 0; bits; ++i, bits >>= 1)
            {
                if (!(bits & 1)) continue;
                CvPlot* p = map.plotByIndex(int(32*b+i));
                if (p && p->isFlagDirty())
                {
                    p->setFlagDirty(false);
                    p->updateFlagSymbol();
                }
            }
        }
        return true;
    }

    static DWORD rgb(const NiColorA& c)
    {
        return (DWORD(c.r*255+.5f)<<16) | (DWORD(c.g*255+.5f)<<8) | DWORD(c.b*255+.5f) | 0xff000000;
    }

    static bool describe(PlayerTypes id, Style& s, CvWString& name)
    {
        const CvPlayer& player = GET_PLAYER(id);
        // Like createUnitFlag and drawLocalFlag, keep the active player's
        // assigned colours even when the temporary decal is barbarian.
        const FlagColorScope flagColor;
        const PlayerColorTypes colors = player.getPlayerColor();
        if (colors == NO_PLAYERCOLOR) return false;
        const CvPlayerColorInfo& info = GC.getPlayerColorInfo(colors);
        const ColorTypes a = (ColorTypes)info.getColorTypePrimary();
        const ColorTypes b = (ColorTypes)info.getColorTypeSecondary();
        if (a == NO_COLOR || b == NO_COLOR) return false;
        name = player.getFlagDecal();
        s.decal = name.c_str();
        s.primary = rgb(GC.getColorInfo(a).getColor());
        s.secondary = rgb(GC.getColorInfo(b).getColor());
        // BtS selects both flag models by fractions of the loaded eras.
        const int era = player.getCurrentEra(), eras = GC.getNumEraInfos();
        s.era = era > eras/2 ? 2 : era > eras/4 ? 1 : 0;
        s.white = player.isWhiteFlag();
        s.count = 0;
        return true;
    }

    bool hud(int x,int y,int width,int height)
    {
        typedef bool (__cdecl *Show)(const Style*,int,int,int,int);
        static Show show=reinterpret_cast<Show>(GetProcAddress(GetModuleHandleA("d3d9.dll"),"C2CHudFlag1"));
        if (!show) return false;
        const PlayerTypes id=GC.getGame().getActivePlayer();
        Style style={};
        CvWString decal;
        if (width<=0 || height<=0 || id==NO_PLAYER || !describe(id,style,decal))
            return show(NULL,0,0,0,0);
        return show(&style,x,y,width,height);
    }

    void remove(const CvPlot& p)
    {
        if (!owner || WorldTurn::inSimulation()) return;
        const int i = owner->plotIndexIfOwned(&p);
        if (i < 0 || !(live[i/32] & (1u << (i%32)))) return;
        apply(p.getX(), p.getY(), NULL, NULL, NULL);
        live[i/32] &= ~(1u << (i%32));
    }

    bool supply(const CvPlot& p, PlayerTypes main, PlayerTypes offset)
    {
        if (!owner || WorldTurn::inSimulation()) return false;
        const int i = owner->plotIndexIfOwned(&p);
        if (i < 0) return false;
        if (main == NO_PLAYER || !p.isActiveVisible(true))
        {
            remove(p);
            return true;
        }
        Style a, b;
        CvWString first, second;
        if (!describe(main, a, first) || (offset != NO_PLAYER && !describe(offset, b, second)))
        {
            remove(p);
            return false;
        }
        // BtS uses the plot-list order, including cargo after its transport.
        // Bits 0..2 count coins, 3 selects the leader badge, 4..5 are
        // white/offset, then two bits per movement state, selected or not.
        const CvGame& game = GC.getGame();
        const TeamTypes team = game.getActiveTeam();
        static std::vector<CvUnit*> units;
        game.getPlotUnits(&p, units);
        int count = 0;
        foreach_(const CvUnit* u, units)
        {
            if (u->getLeaderUnitType() != NO_UNIT) a.count |= 8;
            if (count < 7)
            {
                if (u->getTeam() == team && !u->isWaiting())
                {
                    const int state = !u->canMove() ? 3 : u->hasMoved() ? 2 : 1;
                    a.count |= state << (6 + count*2);
                }
                ++count;
            }
            if (count == 7 && (a.count & 8)) break;
        }
        a.count |= count;
        // Native terrain has no GPU height atlas. Sample once per changed stack.
        a.height = b.height = nativeGround ? p.getPoint().z : 0.f;
        const bool ok = apply(p.getX(), p.getY(), &a, offset != NO_PLAYER ? &b : NULL, NULL);
        if (ok) live[i/32] |= 1u << (i%32);
        else live[i/32] &= ~(1u << (i%32));
        return ok;
    }
}
