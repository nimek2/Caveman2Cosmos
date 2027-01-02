# Adaptive Map Rendering and FastGPU renderers

This optional x86 Direct3D 9 bridge pages terrain vertex buffers and native landscape data for Beyond the Sword 3.19 when the entire map is active. It works independently of FPK RAM Cache and graphical paging.

## Build and enable

1. Build the mod DLL with the matching BUG files. Build the bridge with `python Tools/GeometryCache/Build.py --lab <Build-directory> --output <output-directory>`. The script uses the local clang-cl, MSVC and Windows SDK layout specified in Build.py.
2. With the game closed, place the generated `d3d9.dll` beside `Civ4BeyondSword.exe`. Leave any existing Direct3D wrapper and the Windows system DLL untouched. This bridge cannot share the local DLL name with another wrapper.
3. Launch `Civ4BeyondSword.exe "mod= mods\Caveman2Cosmos"`. In BUG, disable **Dynamic Viewport** for the full map, choose the options below and restart the game.

The three options are independent on the full map.

| BUG option | INI key | Default | Role |
| --- | --- | --- | --- |
| Adaptive Map Rendering | `GeometryCache` | On | Pages terrain data and limits the active model area. |
| FastGPU Terrain Renderer | `FastTerrainRedraw` | On | Draws terrain, water and scenery. With Dynamic Viewport it retains the previous material preloading behaviour. |
| FastGPU Unit Renderer | `FastGPUUnitRenderer` | On | Draws flags, supported unit formations and the selected unit portrait. Missing art stays native. |

The bridge reads `Mods\Caveman2Cosmos\UserSettings\BUG Main Interface.ini` before creating the device. The mod DLL confirms the options when BUG initializes. New profiles default to the full map with Dynamic Viewport off. Existing settings take precedence. Without the bridge the game uses native D3D9 buffers.

## AMR rivers, routes, forests and resources

To include the installed game art, run the build with Python 3.10+, PyFFI 2.2.3, NumPy and Pillow with DXT5 encoding, adding `--bts "<path to Beyond the Sword>"`. If the mod is installed elsewhere, also pass `--mod "<path to Caveman2Cosmos/Assets>"`. Place the resulting `C2CMapModels.bin` and `C2CMapObjects.bin` together alongside the matching `d3d9.dll` and executable. Regenerate the cache after changing route, river, feature or resource XML, NIF, DDS, KFM or KF files. This is a local cache of game assets. Keep it out of source control and distribution builds.

With a matching DLL and native landscape support, AMR sends the renderer one mask entry per plot. The renderer selects rotated models from revealed routes, river arms, flow and water neighbours. The vertex shader samples terrain heights and scrolls the original textures at the rates from the NIFs. The GPU model path needs Shader Model 3, stream offsets and R32F vertex texture fetch. Without a usable art cache or those capabilities the bridge uses the procedural surface shader.

AMR3 and newer packs already contain the bridge and dock meshes. Build both DLLs for native bank selection. The renderer build reads `Connections`, `ModelConnections` and rotations from `CIV4RouteModelInfos.xml`. The game supplies the neighbouring routes and river crossings of each revealed route to `C2CMapRouteExits1`. The resulting exits and `CvPlot::shouldDisplayBridge` determine the four bank codes in the existing surface mask.

The GPU selects an approach independently on each bank. Two facing approaches with bridge technology share one cardinal span. Otherwise each approach ends at its own dock. Dry junctions retain their usual diagonal and curved variants. Road decals draw first, followed by the animated river and then the crossings from `CIV4ArtDefines_Misc.xml`. Older AMR2 catalogues still draw roads and rivers.

AMR builds placement buffers on demand in 16 by 16 plot regions covering visible 4 by 4 patches. A placement change marks affected regions, including neighbours across a wrapped seam, for replacement before their next visible draw. The full globe texture uses temporary batches of at most 64 patches. These batches reuse one dynamic buffer and leave the camera buffers and native minimap dimensions intact. The renderer retains up to six offscreen regions for short reversals and reuses older buffers on jumps. A gradual address-space check drops the spare regions when total free space falls below 512 MiB or the largest free block falls below 384 MiB. Heights, fog and animation time are sampled separately. The CPU retains range descriptors and the source masks for updates and device resets.

On devices with full-float RGBA vertex texture fetch the bridge groups network meshes by material, scrolling rates, pass and size class. Each instance selects its own triangle range. Hardware clipping discards padding and short gaps between submitted ranges of the same model. Other devices use the original indexed meshes.

The second cache needs the matching road and river catalogue. It contains tree groups, resource meshes, three resource states, material settings, animation poses and road and river footprints. AMR passes a second 32-bit value per plot with the revealed art and state. The vertex shader applies wind and tests each trunk against the rotated footprints and a small opening for improvements, cities and resources. Footprints are rasterized at 64 samples per plot edge with a two-sample margin. The object pack contains idle and worked clips for compatible resources. Missing or incompatible clips leave a static pose.

For land animals, put `C2CMapWildlife.bin` next to `d3d9.dll`. The renderer uses the original plot scale and KFM events 1 (wild), 2 (improved, idle) and 3 (worked), preserving each herd's position relative to the improvement. Without this file the renderer uses the poses in `C2CMapObjects.bin`.

A full art build produces both files. To update only the animation data for an existing OBJ2 pack, run the following command from this directory. Use the same installed art and global defines as the game. Add `--mod "<path to Caveman2Cosmos/Assets>"` for a separate installation.

```
python MapWildlife.py --bts "<path to Beyond the Sword>" --objects "<path to C2CMapObjects.bin>" --output "<path to C2CMapWildlife.bin>"
```

Rebuild `C2CMapObjects.bin` and `C2CMapImprovements.bin` for NIF tree clearance. Older packs still use the XML and default clearings. The optional `TCUT` section stores local circles from TreeCut and CutTree helpers. Bare locators use the default 43-unit radius. AMR projects these circles onto the four corner groups and allows 23 units for tree crowns. Only the marker contribution is capped at half a plot. An explicit `bCutTrees=0` still keeps the trees.

The object pass uses four vertex samplers and half-float pose textures. The game retains native rendering for unavailable art or an unavailable object pass. The ice pack uses the same four adjoining plot quadrants as tree groups. Ice vertices follow sea level instead of individual tree roots. The catalogue contains all 50 IcePack meshes for 15 connection masks. A stable world coordinate selects among equivalent meshes on both sides of a wrap.

### Improvements and natural wonders

The bridge build reads the original improvement NIFs with PyFFI to recover the placement of static meshes authored entirely below their origin. A full checkout supplies `Assets` and `UnpackedArt`. For a sparse checkout or a separate installation, pass `--mod "<mod directory>/Assets"` to `Build.py`. This builds the DLL against the installed art and leaves the existing packs untouched. Use `--bts` only when you also intend to regenerate the packs.

Build and install `C2CMapImprovements.bin` with the other AMR packs. Regenerate it after changes to improvement art, plot L-system rules, era and style lists, particle effects or animation files. The pack contains original-scale models, idle and worked KFM poses, particle emitters and reusable layouts. It requires full-float RGBA vertex texture fetch for crop geometry in addition to the object pass.

The DLL sends revealed improvement and bonus state independently, including work status, irrigation, yield, river banks, era and style. The bridge resolves placement on plot changes. Farm crop instances address a sequence of leaves in GPU memory. The vertex shader applies rotation, edge exclusions, terrain height and animation. The native PlotBuilder remains available for missing or unsupported art and when AMR is disabled. A native builder is unnecessary only when the renderer owns every visible component on the plot.

Rebuild the same pack after changing feature XML or natural wonder assets. Up to 31 standalone wonder models share the existing buffers, atlas and animation palette. The DLL uses the high five bits of the revealed object mask for the model index. The DLL selects FEATURE_PLATY_ features, active and dormant volcanoes, and FEATURE_FALLOUT. Both volcano states use their own NIF and emitters. Fallout uses the camera-facing meshes from the irradiation NIF, including scrolling smoke and animated emissive colours. Changing the feature updates the mask, including removal on extinction or after workers scrub fallout. The GPU applies the NIF rotation and texture tracks and runs particle emitters. Unknown models and unsupported varieties retain their native feature entities.

## AMR terrain

The same local build with `--bts` also produces `C2CMapGround.bin`. Put it beside the executable and rebuild it when terrain art definitions or DDS files change. The matching DLL and bridge use this pass on the full map with native landscape support, Shader Model 3 and a device that can handle the 4096 x 2048 blend atlas. The installed blend sheets retain their tile sizes. The separate detail atlas uses 256 x 256 cells.

The native camera and depth buffer remain in use. The AMR shaders share directional relief lighting derived from adjacent samples of the GPU height grid. They no longer read a native terrain light texture. The engine still owns lighting for native units and other scene objects. In normal play the ground shader interpolates the four neighbouring visibility samples from the team mask. Special views and decaying fog keep engine shading. The native fog allocation remains available for other engine consumers. Before the first terrain draw the DLL resolves the four neighbouring plots, XML ordering, relief and texture variation for each corner. The engine receives a single shared base material. The AMR pixel shader blends up to six layers per corner in the same draw. A texture edit updates four corners and their wrapped duplicates. Changes share one upload before the next draw. The fast redraw option still controls the native fallback when the ground cache is missing or unsupported.

The AMR terrain pass requires R32F vertex texture fetch. On compatible BtS 3.19 scenes the bridge skips native terrain patch creation, scene registration and mesh generation. The landscape container, height samples and fog remain available to the engine for picking, overlays and other consumers. A missing ground pack or incompatible executable keeps the native path.

The bridge reads the world-to-clip matrix for each map or atlas camera, including translated cameras for wrapping. It rejects off-screen rectangles against six clip planes, subdivides intersecting rectangles and reuses the last visible batch while its matrix is unchanged. The same visible patch origins drive the model, water, border and city passes. One instanced draw per intersecting view covers the ground. Each instance uses a single immutable 33 by 33 vertex grid spanning four plots on each axis. Shaders clamp the outer edges and sample heights from the shared texture. Moving across a seam or editing heights requires no mesh rebuild.

## Native landscape data

With `ENABLE_NATIVE_EXE_PATCHES` enabled, the bridge checks the BtS 3.19 x86 image and the native calls for three landscape arrays and the terrain meshes. At BUG startup it validates every call and its surrounding instructions before redirecting the group in memory. An incompatible layout or disabled native patches leaves the geometry cache available. Older bridges and mod DLLs can still use the original geometry-only interface.

| Array | Storage for W Ă— H plots |
|---|---|
| Height samples | (16 Ă— (W + 1) + 1) Ă— (16 Ă— (H + 1) + 1) bytes |
| Material blends | 48 Ă— (W + 1) Ă— (H + 1) bytes |
| Fog of war | 256 Ă— W Ă— H bytes |

Each array uses its own writable, delete-on-close temporary file. The engine can read and write the same continuous address range at any time, including picking and fog changes outside a draw. Windows supplies the pages on demand. If storage or mapping fails at allocation, the engine allocates and frees that array normally.

The moving window follows AMR patch origins in the current and previous terrain frames. On the native path it uses the shader translations of grids bound to stream zero. Both paths include shared corners and wrapped edges when selecting 4 KiB pages. It removes cold pages from the working set at most once per 250 ms during rendering and revisits idle data every two seconds. A CPU access outside the window can fault a page back in immediately. GPU segment replacement does not set the window size.

The allocator first looks for a small fitting free range to preserve larger contiguous blocks. If the range becomes unavailable it lets Windows choose the address. These mappings still occupy their full 32-bit address ranges. The window limits the pages requested for retention in physical RAM. The engine keeps stable pointers for picking, terrain updates and fog outside rendering.

AMR uploads height samples one strip at a time with up to 128 KiB of texels per strip, excluding driver pitch and padding. The six terrain layers use 24 bytes per corner in a separate pagefile-backed section. The CPU view covers the full layer table during composition, a batch of edits or recovery from a device reset. A completed upload unmaps it. The backing section still consumes system commit.

## Native Gamebryo mesh arrays on the fallback path

For complete 4 × 4 landscape patches the bridge compares the normals, vertex colors, UV coordinates and triangle indices with one template per array type. Only byte-identical arrays share a template. The terrain overlay setters obtain private copies before writing colors or UVs. Positions vary with elevation and use a file-backed grid of 192 vertices per patch, with the same moving window as the other landscape arrays. If a position slot is occupied or mapping fails, its native allocation stays in use.

Partial patches and other mesh types keep their native storage. The original destructors retain ownership of all ordinary arrays. Texture data and live scene objects stay with the engine.

The grid button selects the terrain art definitions' Grid textures. Rebuild `C2CMapGround.bin` to include the optional GRD1 atlas. The renderer loads it on first use and reuses the normal terrain geometry, blend slots, rotations, visibility and lighting.

## AMR culture borders

The same build with `--bts` produces `C2CMapBorders.bin`. Place it beside the executable with the other caches. Rebuild the set together after changing river models, routes, their XML entries or the border DDS files. The atlas uses the network model IDs in `C2CMapModels.bin`.

AMR uses the active team's revealed owner and visibility in the existing surface mask. The shader reads the four neighbouring owners, chooses the mask for the displayed river variant and places it on the shared terrain grids before native units. Camera movement only submits patch offsets. Fog and ownership changes can update the mask without regenerating model placements. With both DLLs updated, `C2CMapBorders2` keeps the same palette and ownership mask in WorldBuilder and renders borders into the globe texture. Older DLLs retain native borders in those views. Without the required caches the game uses native borders. Minimap ownership still comes from the game.

## Plot highlights

With Fast Terrain active the bridge handles adding and clearing plot symbols and area borders from the game DLL, Python and the executable. These include recommended city sites and worker improvements, artillery targets, airlift destinations, city radii, command fields and blockade ranges. The game decides which tiles to mark and supplies coordinates, colours, styles and layers.

The bridge keeps symbols in layer order and joins adjacent corners by position and layer, including wrapped edges. A shared corner retains its first colour. The renderer reads the same Landscape Cache heights as the terrain grid. A 4×4 symbol patch needs 25 height samples shared across its three layers. Area quads use plot centres with the original height cap, corner masks and atlas inset. The bridge writes the scene buffers on updates so the engine can still schedule visible shapes. FastGPU projects and lights the vertices and blends the original textures. All call sites are verified together before redirection. Inactive terrain and unsupported draws keep the original path.

## World effects

The `--bts` build produces `C2CMapEffects.bin` from the local XML, NIF and texture files. Install it with the matching bridge. Regenerate it after changing effect art or controller data. With both renderers enabled the game submits supported world effects by XML type. The shader uses the effect clock and particle birth times. FX02 packs include local point and ambient light data. A light only shades meshes in its own NIF. Triggering a light alone on the map emits no geometry, and religion movies retain their own lighting. The bridge also reads FX01 packs. Projectile animation still uses the unit renderer. An unavailable bridge, missing pack or unrecognized effect keeps the original engine call.

## AMR city art

Build and install `C2CMapCities.bin` alongside the other packs. Regenerate it with `--bts` after changing building art, city L-system rules, textures, controllers or emitters. CTY2 adds embedded NIF animation tracks and particle schedules to the model catalogue and compressed atlas. CTY3 includes modular building art and the Great Wall segment and post definitions. The bridge also reads CTY1 and CTY2 packs. City smoke, flames, disease and fireworks use C2CMapEffects.bin when installed.

The game DLL publishes building selections for revealed cities at handover and on changes, independently of native billboard residency. Layout depends on city coordinates, era, style, selection and nearby water. It uses no simulation RNG. The bridge keeps the lot descriptions and packs instances in model order into a shared GPU buffer after edits. A full replacement uses D3DLOCK_DISCARD to avoid waiting for the preceding draw. Moving the camera only selects draw ranges. The vertex shaders apply terrain heights, pose tracks and wrap translations. A separate pass draws particles with depth testing and no depth writes.

World Builder, special wall overrides and unhandled buildings retain native support. A missing worker texture can use the NIF diffuse material. High walls replace the ordinary ring on the same lots. City bars and map signs use the separate overlay described below. Older bridges receive selections through the original per-entity callback.

### City bars, map signs and plot yields

Fast Terrain uses `C2CMapMarkers.bin` beside `d3d9.dll`, the matching game DLL and the Python sign handlers. The `--bts` build generates this local atlas from the installed CityBar art, GameFont and production buttons. To refresh only the marker pack, call `MapMarkers.compile_markers(bts, mod, output)` with paths to Beyond the Sword, the mod Assets directory and the destination file.

The game DLL supplies revealed city data and captions. AMR limits saved event signs to the same area as the original display. The overlay uses the current camera matrices, the globe surface and the live `CITYBILLBOARD_SCALE` and `CITYBILLBOARD_ANGLE_SCALE` faders. It also uses the projected bars for mouse selection. The native globe and its controls stay in place. If the bridge, atlas or required engine signatures are missing, native marker creation stays active.

With both DLLs updated, cities and signs use `C2CMapMarkerHeight1` to read the centre of the plot from Landscape Cache, clamped to sea level. Older bridges and unavailable terrain data use the game's height query.

Rebuild `C2CMapMarkers.bin` to include plot yields. The optional YLD1 trailer stores the layouts from `Symbols_1.nif` through `Symbols_3.nif` and the installed `Vertical_Symbols.dds` strip. The game DLL keeps the normal reveal, city workability, amount and worked-plot rules. With Fast Terrain active it submits changes through `C2CMapYields1`. The bridge samples the offset terrain triangle from Landscape Cache and batches the five-unit and remainder icons. A vertex shader faces each stack toward the active camera, including wrapped copies. An old pack or bridge leaves the native yield symbols in use.

Resource and unit filters, map notifications and the off-screen selection indicator use Landscape Cache at plot centres. These three sources share the same BtS indicator renderer. FastGPU draws the pointer and masked button with the original atlas coordinates and tint, including the flash colour supplied by each message. BtS retains indicator placement, overlap handling, mouse input and tooltips. Missing terrain samples fall back to the original height query. Incompatible code or shader state leaves the original draw in place.

## FastGPU Unit Renderer

Unit meshes, poses, motion paths and resolved battle rounds use persistent GPU buffers. The renderer can read an existing local `d3d9.units` (UNT1 or UNT2). The optional 64-bit helper can supply individual missing models and action tracks from loose files or FPK archives without rebuilding this catalogue.

The lower-left unit portrait uses the selected unit's first mesh, team colour and idle animation. Its perspective camera uses the widget dimensions and the art's `fScale` and `fInterfaceScale`. Map zoom, formation spacing and single-unit graphics scaling do not affect the portrait. The native widget still handles city production, missing art and configurations without the `C2CUnitPreview2` export.

Keep the helper up to date for existing map models. On first selection the renderer requests the original model origin in a `.pivot` file. The helper compares the first cached idle transform with the original animation and stores the three coordinates in a local `.origin` file. The portrait uses the map origin until matching data arrives. This leaves existing meshes, textures and pose files intact.

Run one helper before starting BtS with the same Python dependencies as the art tools. Keep it running to supply live requests, or use `--once` to process a previous queue.

```powershell
python Tools/GeometryCache/UnitCache.py --bts "C:\Games\Civ4\Beyond the Sword"
```

The helper creates `d3d9.unitcache` beside the executable. For a different writable location set `C2C_UNIT_CACHE` to the same absolute directory for both processes. Pass `--mod` with the mod's Assets directory if installed elsewhere. Use separate directories for different installations and a fresh directory after changing unit art. These are local game assets. Keep them out of source control and release packages.

The game requests normalized NIF and KFM names. With Fast Terrain and GPU units active, a background worker validates and prefetches requested unit files and decodes available KFM data. The render thread uploads the model and revisits the plots waiting for it. An action that starts immediately can still load its model synchronously. Unsupported units or missing data keep native rendering. An existing UNT1 model keeps its resident loops while waiting for extra actions. Stop the helper with Ctrl+C after exiting the game.

Restart the updated helper before playing with the updated game DLL and bridge. The helper generates `.fight` files for attack, hit, death and fade events. It also regenerates `effects.ufx` (UFX3) from the local effect definitions, NIFs and textures. Hoof dust and propeller bubbles use the emission intervals, origins and velocities from each NIF. Older UFX2 caches still load with a single particle per burst. The promotion effect follows the displayed formation. Its seven particle systems use the NIF sizes in world units, emitter origins, lifetimes, rotation, growth and emissive materials. The shader advances each emitter without calling the gameplay RNG. No unit mesh catalogue rebuild is needed.

Build with `--bts` and install `C2CMapFlags.bin` alongside `d3d9.dll`. Regenerate the pack after changing the era flag art, idle clips or civilization decals. It contains the three NIF meshes, 64 samples per KF cycle and a texture atlas. Decal alpha controls the second player colour.

The unit worker reads `ART_UNITGROUP_COIN` from the installed XML and writes `medallions.rng` in the unit cache. It contains the original `medallions.nif` geometry, the leader badge, movement UV tracks and both textures. Restart the updated worker to use existing FLG1 packs without rebuilding the map catalogue. The renderer skips the old generated dots. The flag beside the minimap shares the flag pack and excludes stack indicators.

The mod publishes the visible owner, colours and up to seven movement medallions for changed plots. Each era uses one instance stream. The vertex shader interpolates the two neighbouring poses, aligns the pole with the camera and samples the FastGPU terrain height field. With native terrain, the game supplies a height for each changed stack and the flag pass uses the world camera directly. The globe and bare map hide the pass. Without a compatible bridge or pack the game keeps native flags. A missing custom decal falls back for that plot alone.

## AMR water and shorelines

Rebuild `C2CMapCoast.bin` with `--bts` and install it beside the matching bridge. CST3 adds the installed CoastWave meshes, vertex opacity, UV transforms and variant counts to the water textures, animation keys and water plane settings. Rebuild after changing the NIF or DDS files in `Art/Terrain/waves` or `XML/Misc/CIV4WaterPlaneInfos.xml`. A missing or incompatible pack (including CST2) at scene creation leaves native water and waves in place.

On a supported BtS 3.19 landscape with water enabled, AMR skips the native water node at scene creation and full terrain rebuild. The engine already skips animation and shader updates when the node is absent. Gameplay water flags, sea height and picking stay unchanged.

In the main view, the water shader projects terrain patches onto the sea plane and animates two texture layers. Interpolated depth controls shoreline coverage. A second draw reuses the same visible patches for all wave meshes. The vertex shader reads the four water flags at each corner, chooses and rotates the mesh, then offsets the two scrolling textures using the BtS coordinate seed and a shared clock. Moving the camera does not restart the waves. The foam respects scene depth and team visibility.

The overhead globe atlas and early frames before the team mask arrives use the ground shader with native fog and the same water parameters.

Fast Terrain draws the globe surface and clouds from static grids. The bridge samples the full LandscapeCache height field once and checks the reconstructed positions and normals against the initial BtS meshes. A Shader Model 3 vertex shader bends the grids using one rotation per row and column. The bridge updates the matching CPU positions for picking, camera orientation and polar joins when the curvature changes. Roads, bridges, rivers and borders still come from the existing overview texture.

BtS drives the keys, wheel, globe button, camera transition, layer order and animated texture coordinates. FastGPU projects and shades the star dome and both polar caps. BtS fits the cap edges to the curved map. The cap shader reads the joined vertices directly and uses their second UV set for both the polar light mask and ice texture. The original Shader Model 2 material path remains available for unsupported draws. Building the bridge requires no new map pack.

## Geometry buffer and I/O on the fallback path

The cache accepts unshared, write-only managed buffers matching the terrain grid format. It keeps the original bytes in a temporary file that Windows deletes when the file closes. Stream zero uses up to four independent 1 MiB dynamic vertex buffers in `D3DPOOL_DEFAULT` per device. The bridge creates each buffer on first use. On a miss it reads at most 16 grids (36,288 bytes) into reusable scratch space and uploads them directly to the active buffer. Appends use `D3DLOCK_NOOVERWRITE`. A hit binds the existing buffer and offset without copying the data.

When the active buffer fills, the bridge checks D3D9 event queries without forcing a flush. It prefers the least recently bound buffer whose draws have finished. It excludes the active buffer and the one still bound to stream zero. Reuse starts with a normal lock on just the selected buffer. The CPU may stall if the GPU still needs that buffer. The other buffers retain their grids. The bridge never requests `D3DLOCK_DISCARD`.

The game still sees individual managed buffers and offsets relative to each one. The bridge releases all dynamic buffers and event queries before a device reset and rebuilds them on demand. Other streams, state blocks that retain a stream, private data and `ProcessVertices` destinations use separate managed buffers so that their contents survive segment reuse.

The 4 MiB limit covers the four shared vertex buffers. It excludes driver allocations, managed exceptions, bookkeeping, pending writes, the temporary file and the native landscape views. The driver controls the physical location of each buffer and how much x86 address space stays mapped after an upload. Actual savings depend on the map and the driver. A slow temporary drive can cause pauses during camera movement. New buffers use the native path if the device lacks stream offsets or the cache cannot allocate storage.
