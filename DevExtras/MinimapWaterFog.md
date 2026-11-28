# Uniform blue water under minimap fog

performanceFinal's viewport minimap used COLOR_PLAYER_DARK_INDIGO for fogged
ocean and COLOR_DARKSLATEBLUE for fogged coast. These shift blue water toward
purple. Master and performanceFinal have identical terrain/color XML; this was
a viewport raster palette choice, not a world-state or save problem.

Keep the current viewport raster, last-known map cache and uniform fog. Water
retains its visible blue hue, with opaque DDS strips at 50% of its RGB brightness
on every fogged water run. This approximates
the darker perceived tone of the stock minimap without its alternating black
rows. Visible water, land ownership, cities and unexplored black remain unchanged.

The packed native raster reserves bit 0x8000 for fogged water; Python removes
that flag before passing a palette ID to the engine and adds the opaque blue
strip over the same run. Lines and strips participate in row cleanup/caching;
the strips are children of the map control and do not intercept input.
The native method rejects a palette too large for that reserved bit. No XML,
saved fields, gameplay/RNG changes or modifier recalculation are needed.
Ship the DLL, updated ViewportMinimap.py and both WaterFog DDS files together.

The real Sunlight game test rejected a first implementation using half-alpha
black lines: addLineGFC ignores palette alpha in this EXE and produced black
water. Dedicated opaque textures avoid that engine limitation without changing
global palette entries or adding XML definitions.

Expected RGB over the opaque minimap background:

| Water | Visible | Fog (50%) |
| --- | --- | --- |
| Coast | (0.21, 0.39, 0.55) | (0.105, 0.195, 0.275) |
| Ocean | (0.07, 0.46, 0.80) | (0.035, 0.23, 0.40) |

Test/MinimapWaterFogRegression.py compiles the actual native raster with Clang
23 and checks real palette definitions, all rows, visibility/cache transitions,
unrevealed plots and unchanged ownership/cities. Test/MinimapWaterFogUI24.py
executes the actual renderer on Python 2.4, including overlay ordering, cleanup,
valid engine IDs, city markers and idle caching. Release validation records and
the real-engine comparison are retained in the shared Build directory.

Sunlight acceptance (T3622): 1998 fogged coast and 1884 fogged ocean plots kept
their blue hue. The real engine rendered the opaque strips uniformly and the
minimap was visually confirmed without purple water or alternating black rows.
No turn or save was requested. Private files were restored and the input save
hash was unchanged. Evidence: Build/PerformanceFinalWaterForum_2026-11-28,
visual-sunlight-02 and the requested cropped minimap comparison images.
