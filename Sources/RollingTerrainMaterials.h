#pragma once
#include "CvArtFileMgr.h"

// Included only by CvViewport.cpp. The legacy renderer owns the mesh, the
// texture objects and the live corner table. A corner is shared by four plots.
namespace RollingTerrainMaterials
{
    struct Cell
    {
        unsigned char terrain, relief;
    };
    struct Key { Cell plots[4]; };
    struct Material
    {
        Key input;
        unsigned char count, terrain[6], mask[6];
    };
    struct Art
    {
        struct UV { unsigned char u; unsigned short v; };
        std::vector<UV> slots[CvArtInfoTerrain::NUM_TEXTURE_BLENDS];
        int order;
        bool alpha;
    };
    // BtS 3.19 x86 stores parallel arrays for six layers, terminated by
    // terrain 255 where fewer layers are used. Bytes after it are untouched.
    struct Corner
    {
        unsigned char terrain[6], mask[6], u[6], variant[6];
        unsigned short v[6];
        unsigned char order[6], alpha[6];
    };
    static_assert(sizeof(Corner) == 48, "Unexpected landscape layout");

    static bool accessible(const void* p, size_t bytes, bool write, bool mappedCorners = false)
    {
        MEMORY_BASIC_INFORMATION info;
        if (!p || !VirtualQuery(p, &info, sizeof(info)) || info.State != MEM_COMMIT
            || (info.Protect & (PAGE_GUARD | PAGE_NOACCESS))) return false;
        const size_t offset = size_t(p) - size_t(info.BaseAddress);
        return offset < info.RegionSize && bytes <= info.RegionSize - offset
            && (!write || (info.Protect == PAGE_READWRITE && (info.Type == MEM_PRIVATE
                || (mappedCorners && info.Type == MEM_MAPPED && p == info.AllocationBase))));
    }
    static bool imageRange(const BYTE* base, const void* p, size_t bytes, DWORD access)
    {
        MEMORY_BASIC_INFORMATION info;
        if (!VirtualQuery(p, &info, sizeof(info)) || info.AllocationBase != base || info.Type != MEM_IMAGE
            || info.State != MEM_COMMIT || (info.Protect & PAGE_GUARD) || !(info.Protect & access)) return false;
        return bytes <= info.RegionSize - (size_t(p) - size_t(info.BaseAddress));
    }
    static const DWORD codeAccess = PAGE_EXECUTE_READ | PAGE_EXECUTE_READWRITE | PAGE_EXECUTE_WRITECOPY;
    static const DWORD dataAccess = PAGE_READONLY | PAGE_READWRITE | PAGE_WRITECOPY;
    // This adapter never patches code. Reject unknown executable layouts and
    // validate our complete output against a native rebuild before first use.
    static bool supportedLayout()
    {
#if defined(_M_IX86)
        const BYTE* base = reinterpret_cast<const BYTE*>(GetModuleHandleA(NULL));
        if (size_t(base) != 0x400000) return false;
        return imageRange(base, base + 0x88733c, sizeof(void*), dataAccess)
            && imageRange(base, base + 0xd7740, 0x2c, codeAccess)
            && imageRange(base, base + 0x772d0, 22, codeAccess)
            && imageRange(base, base + 0x79210, 13, codeAccess)
            && !memcmp(base + 0xd7740, "\xa1\x3c\x73\xc8\x00\x8b\x80\x8c\x00\x00\x00\x85\xc0", 13)
            && !memcmp(base + 0xd7764, "\xe8\x67\xfb\xf9\xff\xc2\x10\x00", 8)
            && !memcmp(base + 0x79210, "\x83\xec\x48\x53\x55\x56\x57\xff\x15\x5c\x19\xbc\x00", 13)
            && !memcmp(base + 0x772d0, "\x51\x80\x7c\x24\x18\x00\x53\x55\x8b\x6c\x24\x10\x56\x57\x74\x06\x55\xe8\x2a\x1f\x00\x00", 22);
#else
        return false;
#endif
    }
    static bool supported()
    {
        // Check the original RebuildPlot call before AMR registers its material pass.
        static const bool match = supportedLayout();
        return match;
    }

    struct Surface
    {
        Corner* cells;
        BYTE* alpha;
        bool bind(CvDLLEngineIFaceBase* engine, int count, bool mappedCorners = false)
        {
            if (size_t((*reinterpret_cast<void***>(engine))[45]) != 0x4d7740) return false;
            BYTE* scene = *reinterpret_cast<BYTE**>(0xc8733c);
            if (!accessible(scene, 0x90, false)) return false;
            BYTE* landscape = *reinterpret_cast<BYTE**>(scene + 0x8c);
            if (!accessible(landscape, 0x47, true)) return false;
            cells = *reinterpret_cast<Corner**>(landscape + 0x40);
            alpha = landscape + 0x46;
            return accessible(cells, count * sizeof(Corner), true, mappedCorners);
        }
    };

    struct Cache
    {
        const CvViewport* owner;
        const CvMap* map;
        int width, height, mapWidth, mapHeight, turn, team, hill, peak;
        bool valid, hasAlpha;
        Surface verified;
        std::vector<Art> art;
        std::vector<Material> world;
        std::vector<Cell> local;
        std::vector<Corner> output;

        bool readCell(const CvPlot& p, Cell& c, bool fullMapGPU = false) const
        {
            // Only the full-map shader reads the world directly. Viewport slots
            // must still use the terrain exposed to the native renderer.
            const int type = fullMapGPU ? p.getTerrainType() : p.getTerrainTypeExternal();
            if (type < 0 || type >= int(art.size())) return false;
            c.terrain = type;
            c.relief = p.isHills() ? 1 : p.isPeak() ? 2 : 0;
            return true;
        }
        // NW, NE, SE and SW. Equal art orders share a mask. The lowest
        // layer always covers the entire corner, then hills and peaks overlay.
        void compose(const Key& key, Material& m) const
        {
            m.input = key;
            m.count = 0;
            unsigned char hills = 0, peaks = 0;
            for (int i = 0; i < 4; ++i)
            {
                const Cell c = key.plots[i];
                if (c.relief == 1) hills |= 1 << i;
                if (c.relief == 2) peaks |= 1 << i;
                const int order = art[c.terrain].order;
                int j = 0;
                while (j < m.count && art[m.terrain[j]].order < order) ++j;
                if (j == m.count || art[m.terrain[j]].order != order)
                {
                    for (int k = m.count++; k > j; --k)
                    {
                        m.terrain[k] = m.terrain[k-1];
                        m.mask[k] = m.mask[k-1];
                    }
                    m.terrain[j] = c.terrain;
                    m.mask[j] = 0;
                }
                m.mask[j] |= 1 << i;
            }
            m.mask[0] = 15;
            if (hills) { m.terrain[m.count] = hill; m.mask[m.count++] = hills; }
            if (peaks) { m.terrain[m.count] = peak; m.mask[m.count++] = peaks; }
        }

        bool loadArt()
        {
            const int n = GC.getNumTerrainInfos();
            if (!supported() || n <= 0 || n > 255) return false;
            hill = GC.getInfoTypeForString("TERRAIN_HILL");
            peak = GC.getInfoTypeForString("TERRAIN_PEAK");
            if (hill < 0 || hill >= n || peak < 0 || peak >= n) return false;
            art.resize(n);
            for (int i = 0; i < n; ++i)
            {
                Art& a = art[i];
                CvArtInfoTerrain* info = ARTFILEMGR.getTerrainArtInfo(GC.getTerrainInfo((TerrainTypes)i).getArtDefineTag());
                if (!info) return false;
                a.order = info->getLayerOrder();
                a.alpha = info->useAlphaShader();
                for (int mask = 1; mask < CvArtInfoTerrain::NUM_TEXTURE_BLENDS; ++mask)
                {
                    const CvTextureBlendSlotList& list = info->getBlendList(mask);
                    a.slots[mask].resize(list.size());
                    for (size_t j = 0; j < list.size(); ++j)
                    {
                        a.slots[mask][j].u = list[j].first;
                        a.slots[mask][j].v = list[j].second;
                    }
                }
            }
            return true;
        }

        bool warm(const CvMap& source)
        {
            if (source.numPlots() <= 0 || !loadArt()) return false;
            std::vector<Cell> cells(source.numPlots());
            for (int i = 0; i < source.numPlots(); ++i)
                if (!readCell(*source.plotByIndex(i), cells[i])) return false;
            world.resize(source.numPlots());
            const int w = source.getGridWidth(), h = source.getGridHeight();
            for (int y = 0; y < h; ++y)
            {
                const int north = y+1 < h ? y+1 : source.isWrapY() ? 0 : y;
                for (int x = 0; x < w; ++x)
                {
                    const int west = x ? x-1 : source.isWrapX() ? w-1 : 0;
                    const Key k = {{ cells[north*w+west], cells[north*w+x], cells[y*w+x], cells[y*w+west] }};
                    compose(k, world[y*w+x]);
                }
            }
            local.resize(width * height);
            output.resize((width+1) * (height+1));
            return true;
        }

        bool resolve(Corner& out, const Material& m, int x, int row)
        {
            // Blend variation depends on local renderer coordinates, including
            // its inverted Y axis and duplicate endpoints on wrapped rings.
            const unsigned seed = x * 7297u + row * 2909u;
            const unsigned variation = ((seed * 214013u + 2531011u) >> 16) & 32767;
            for (int i = 0; i < m.count; ++i)
            {
                const Art& a = art[m.terrain[i]];
                const std::vector<Art::UV>& list = a.slots[m.mask[i]];
                if (list.empty()) return false;
                const int pick = variation % list.size();
                out.terrain[i] = m.terrain[i];
                out.mask[i] = m.mask[i];
                out.variant[i] = pick;
                out.u[i] = list[pick].u;
                out.v[i] = list[pick].v;
                out.order[i] = a.order;
                out.alpha[i] = a.alpha;
                if (m.terrain[i] != hill && m.terrain[i] != peak && a.alpha) hasAlpha = true;
            }
            const int i = m.count;
            if (i < 6)
            {
                out.terrain[i] = out.u[i] = out.variant[i] = out.order[i] = 255;
                out.v[i] = 65535;
                out.mask[i] = out.alpha[i] = 0;
            }
            return true;
        }

        bool project(const CvViewport& view, const Surface& surface)
        {
            // Read live, visibility-filtered inputs. A changed corner or a
            // discontinuity at the viewport seam needs a local composition.
            bool changed = verified.cells != surface.cells || verified.alpha != surface.alpha;
            for (int i = 0; i < width * height; ++i)
            {
                Cell c;
                if (!readCell(*view.plotByIndex(i), c)) return false;
                changed |= memcmp(&local[i], &c, sizeof(Cell)) != 0;
                local[i] = c;
            }
            const size_t bytes = output.size() * sizeof(Corner);
            if (!changed && !memcmp(surface.cells, &output[0], bytes)) return true;
            memcpy(&output[0], surface.cells, bytes);
            hasAlpha = false;
            for (int row = 0; row <= height; ++row)
            {
                const int south = row == height ? height-1 : height-1-row;
                const int north = (south+1) % height;
                const int wy = view.getMapYFromViewportY(south);
                for (int x = 0; x <= width; ++x)
                {
                    const int east = x == width ? 0 : x;
                    const int west = east ? east-1 : width-1;
                    const int wx = view.getMapXFromViewportX(east);
                    const Key key = {{ local[north*width+west], local[north*width+east],
                        local[south*width+east], local[south*width+west] }};
                    const Material* m = &world[wy * map->getGridWidth() + wx];
                    Material seam;
                    if (memcmp(&m->input, &key, sizeof(key)))
                    {
                        compose(key, seam);
                        m = &seam;
                    }
                    if (!resolve(output[row*(width+1)+x], *m, east, row == height ? 0 : row)) return false;
                }
            }
            return true;
        }
    };

    static Cache cache;

    // Shared with the optional C2CMapGround1 bridge. For each XML terrain the
    // local atlas supplies its origin and tile size in 32-texel units and a
    // detail index. The low two bits of the high byte hold the rotation.
    struct GroundSlot { char tag[96]; DWORD location; };
    typedef bool (__cdecl *ComposeGround)(int, int, const GroundSlot*, unsigned, DWORD*, void*, int, int);
    typedef bool (__cdecl *GroundBridge)(ComposeGround, int, int);
    static GroundBridge ground = NULL;

    static bool composeGround(int w, int h, const GroundSlot* slots, unsigned count,
        DWORD* output, void* uniform, int changeX, int changeY)
    {
        const CvMap& map = GC.getMap();
        // Initial composition precedes the engine publishing the grid dimensions.
        if (!slots)
        {
            output[0] = map.getGridWidth();
            output[1] = map.getGridHeight();
            return !GC.viewportsEnabled();
        }
        if (GC.viewportsEnabled() || w != map.getGridWidth() || h != map.getGridHeight() || !w || !h)
            return false;
        static Cache data;
        static std::vector<DWORD> atlas;
        const bool all = changeX < 0;
        if (all)
        {
            if (!data.loadArt()) return false;
            atlas.assign(data.art.size(), 0);
            for (unsigned i = 0; i < atlas.size(); ++i)
            {
                const char* tag = GC.getTerrainInfo(TerrainTypes(i)).getArtDefineTag();
                for (unsigned j = 0; tag && j < count; ++j)
                    if (!strcmp(tag, slots[j].tag)) { atlas[i] = slots[j].location; break; }
            }
            data.local.resize(w*h);
            for (int i = 0; i < w*h; ++i)
                if (!data.readCell(*map.plotByIndex(i), data.local[i], true)) return false;
            // One opaque carrier for the native visible grids. Their world
            // transform, depth, lightmap and fog are still maintained by BtS.
            const int base = GC.getInfoTypeForString("TERRAIN_GRASSLAND");
            if (base < 0 || base >= int(atlas.size())) return false;
            Material single = {};
            single.count = 1;
            single.terrain[0] = base;
            single.mask[0] = 15;
            if (!data.resolve(*static_cast<Corner*>(uniform), single, 0, 0)) return false;
        }
        else
        {
            if (changeX >= w || unsigned(changeY) >= unsigned(h) || data.local.size() != w*h
                || !data.readCell(*map.plot(changeX, changeY), data.local[changeY*w+changeX], true)) return false;
        }
        // A changed plot touches four corners. At a wrap seam the duplicate
        // endpoints must select the same variation, including the relief.
        const bool wrapX = map.isWrapX(), wrapY = map.isWrapY();
        for (int j = 0; j < (all ? h+1 : 2); ++j)
        {
            const int row = all ? j : h-1-changeY+j;
            const int north = row ? h-row : wrapY ? 0 : h-1;
            const int south = row < h ? h-row-1 : wrapY ? h-1 : 0;
            for (int i = 0; i < (all ? w+1 : 2); ++i)
            {
                const int x = all ? i : changeX+i;
                const int west = x ? x-1 : wrapX ? w-1 : 0;
                const int east = x < w ? x : wrapX ? 0 : w-1;
                Key key = {{data.local[north*w+west], data.local[north*w+east],
                    data.local[south*w+east], data.local[south*w+west]}};
                // BtS extends the ground colour past a clipped edge, but
                // hills and peaks only cover quadrants that actually exist.
                if (!wrapY && !row) key.plots[0].relief = key.plots[1].relief = 0;
                if (!wrapY && row == h) key.plots[2].relief = key.plots[3].relief = 0;
                if (!wrapX && !x) key.plots[0].relief = key.plots[3].relief = 0;
                if (!wrapX && x == w) key.plots[1].relief = key.plots[2].relief = 0;
                Material m;
                data.compose(key, m);
                Corner c;
                if (!data.resolve(c, m, wrapX && x==w ? 0 : x, wrapY && row==h ? 0 : row)) return false;
                DWORD* p = output + 6*(row*(w+1)+x);
                for (int k = 0; k < m.count; ++k)
                {
                    const DWORD entry = atlas[c.terrain[k]];
                    const int tile = int(c.u[k])-1, side = (entry >> 16) & 255;
                    if (!entry || tile < 0 || tile >= 32 || c.v[k]%90) return false;
                    p[k] = entry + side*((tile%4) + 256*(tile/4)) + (DWORD((c.v[k]/90)%4)<<24);
                }
                if (m.count < 6) p[m.count] = 0;
                if (!all)
                {
                    const int otherX = wrapX && (x==w || !x) ? w-x : x;
                    const int otherY = wrapY && (row==h || !row) ? h-row : row;
                    if (otherX != x) memcpy(output+6*(row*(w+1)+otherX), p, 24);
                    if (otherY != row) memcpy(output+6*(otherY*(w+1)+x), p, 24);
                    if (otherX != x && otherY != row) memcpy(output+6*(otherY*(w+1)+otherX), p, 24);
                }
            }
        }
        // Preserve the last cosmetic variation sampled by the native pass.
        srand((wrapX ? 0u : w*7297u) + (wrapY ? 0u : h*2909u));
        rand();
        return true;
    }

    static void initialize(const CvViewport& view, const CvMap& map)
    {
        if (!GC.getGame().isFinalInitialized() || GC.getGame().getActiveTeam() == NO_TEAM) return;
        const int turn = GC.getGame().getGameTurn(), team = GC.getGame().getActiveTeam();
        if (cache.owner == &view && cache.map == &map && cache.turn == turn && cache.team == team
            && cache.mapWidth == map.getGridWidth() && cache.mapHeight == map.getGridHeight()
            && cache.width == view.getGridWidth() && cache.height == view.getGridHeight()) return;
        cache.owner = &view;
        cache.map = &map;
        cache.turn = turn;
        cache.team = team;
        cache.mapWidth = map.getGridWidth();
        cache.mapHeight = map.getGridHeight();
        cache.width = view.getGridWidth();
        cache.height = view.getGridHeight();
        cache.verified = Surface();
        cache.valid = view.isWrapX() && view.isWrapY() && cache.warm(map);
    }
    static void release(const CvViewport& view)
    {
        if (cache.owner == &view) { cache.owner = NULL; cache.valid = false; }
    }

    // With a fixed map the native table is already in world coordinates.
    // Remember just the two input bytes per plot. A deferred change elsewhere
    // requires the engine's full rebuild, as do clipped or duplicated edges.
    static bool rebuildFullMap(CvDLLEngineIFaceBase* engine, const CvMap& map,
        const CvViewport& view, int x, int y, bool heights)
    {
        const int w = map.getGridWidth(), h = map.getGridHeight();
        if (cache.owner != &view || cache.map != &map || cache.width != w || cache.height != h)
        {
            cache.owner = &view;
            cache.map = &map;
            cache.width = w;
            cache.height = h;
            cache.verified = Surface();
            cache.valid = cache.loadArt();
            if (cache.valid) cache.local.resize(map.numPlots());
        }
        Surface surface;
        if (!cache.valid || x <= 0 || x >= w-1 || y <= 0 || y >= h-1
            || view.getGridWidth() != w || view.getGridHeight() != h
            || !surface.bind(engine, (w+1)*(h+1), true))
        {
            cache.verified = Surface();
            return false;
        }
        bool verify = cache.verified.cells != surface.cells || cache.verified.alpha != surface.alpha;
        const int target = y*w+x;
        for (int i = 0; i < map.numPlots(); ++i)
        {
            Cell cell;
            if (!cache.readCell(*map.plotByIndex(i), cell))
            {
                cache.verified = Surface();
                return false;
            }
            if (i != target && memcmp(&cell, &cache.local[i], sizeof(Cell))) verify = true;
            cache.local[i] = cell;
        }
        Corner next[4];
        Corner* corners[4];
        cache.hasAlpha = false;
        for (int j = 0; j < 4; ++j)
        {
            const int east = x + (j & 1), south = y - (j >> 1), row = h-1-south;
            const Cell* p = &cache.local[south*w+east];
            const Key key = {{ p[w-1], p[w], p[0], p[-1] }};
            Material m;
            cache.compose(key, m);
            corners[j] = &surface.cells[row*(w+1)+east];
            next[j] = *corners[j];
            if (!cache.resolve(next[j], m, east, row))
            {
                cache.verified = Surface();
                return false;
            }
        }
        if (verify)
        {
            engine->RebuildPlot(x, y, heights, true);
            for (int j = 0; j < 4; ++j)
                if (memcmp(&next[j], corners[j], sizeof(Corner))) cache.valid = false;
            if (cache.valid) cache.verified = surface;
            return true;
        }
        for (int j = 0; j < 4; ++j) *corners[j] = next[j];
        if (cache.hasAlpha) *surface.alpha = 1;
        // Match the final texture variation in the native corner pass.
        srand((map.isWrapX() ? 0u : w * 7297u) + (map.isWrapY() ? 0u : h * 2909u));
        rand();
        if (heights || !LandscapeOverlays::ownsTerrain()) engine->RebuildPlot(x, y, heights, false);
        return true;
    }

    static void rebuild(CvDLLEngineIFaceBase* engine, const CvViewport& view, int x, int y, bool heights, bool textures)
    {
        Surface surface;
        if (!textures || !cache.valid || cache.owner != &view || cache.width != view.getGridWidth()
            || cache.mapWidth != cache.map->getGridWidth() || cache.mapHeight != cache.map->getGridHeight()
            || !view.isWrapX() || !view.isWrapY() || cache.height != view.getGridHeight() || cache.turn != GC.getGame().getGameTurn()
            || cache.team != GC.getGame().getActiveTeam() || !surface.bind(engine, cache.output.size())
            || !cache.project(view, surface))
        {
            if (textures && cache.owner == &view) cache.verified = Surface();
            engine->RebuildPlot(x, y, heights, textures);
            return;
        }
        const size_t bytes = cache.output.size() * sizeof(Corner);
        if (surface.cells != cache.verified.cells || surface.alpha != cache.verified.alpha)
        {
            const bool alpha = cache.hasAlpha || *surface.alpha;
            engine->RebuildPlot(x, y, heights, true);
            if (memcmp(&cache.output[0], surface.cells, bytes) || *surface.alpha != alpha)
                cache.valid = false;
            else cache.verified = surface;
            return;
        }
        memcpy(surface.cells, &cache.output[0], bytes);
        if (cache.hasAlpha) *surface.alpha = 1;
        // The last wrapped corner has seed zero. Preserve the state of the
        // renderer's CRT generator independently of the game's simulation RNG.
        srand(0);
        rand();
        engine->RebuildPlot(x, y, heights, false);
    }
}
