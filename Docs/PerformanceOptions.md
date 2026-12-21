# Performance options

Rebuild the Windows DLL and install the matching Assets, including the BUG Python module, entry points, configuration and game text. Open **BUG → General → Misc**. **Enable All Performance Optimizations** checks all ten boxes and saves the changes once. Each box can still be changed afterwards. The button leaves Minimize AI Turn Slices, logging and profiling alone.

| # | Control | INI keys |
|---|---|---|
| 1 | [Limit Scene Redraw](LimitSceneRedraw.md) | `LimitSceneRedraw` |
| 2 | [Smart Turn Processing](PhasedTurns.md) | `SmartTurnProcessing` |
| 3 | [Persistent AI Plans](PersistentAIPlans.md) | `PersistentAIPlans` |
| 4 | Adaptive AI Management | [AdaptiveCityManagement](AdaptiveCityManagement.md), [AdaptiveEmpireManagement](AdaptiveEmpireManagement.md) |
| 5 | [Smart Unit Processing](SmartUnitProcessing.md) | `SmartUnitProcessing` |
| 6 | Smart Map Processing | [SmartMapProcessing](SmartMapProcessing.md), [SmartPlotProcessing](SmartPlotProcessing.md) |
| 7 | [Smart Task Management](SmartAI.md#property-control-and-healers) | [SmartWorkerManagement](SmartWorkerManagement.md), [SmartGarrisonManagement](SmartAI.md), [SmartTransportManagement](SmartAI.md) |
| 8 | [Smart Pathfinding](SmartAI.md) | `SmartPathfinding` |
| 9 | [Smart Python Processing](SmartPythonProcessing.md) | `SmartPythonProcessing` |
| 10 | [Fluid End Turn](FluidEndTurn.md) | `FluidEndTurn` |

[PerformanceFinal integration](OptimizationContext.md#integracja-pf1pf5-na-x86) uses the existing controls. Save format selection is independent of these ten controls.

| Stage | Active controls | Reused work |
|---|---|---|
| PF1 | 1 and 10 | The x86 worker batches plot redraws until a presentation barrier or symbol read. |
| PF2 | 2 and 4 independently | 2 indexes active deals by partner. The empire component of 4 filters technologies and reuses trade evaluations during one diplomacy pass. |
| PF3 | 8 | One AI path search reuses defense, stack and movement validity checks. |
| PF4 | 5 and 8 | One attack decision shares eligibility checks between the initial scan and target selection. |
| PF5 | All three keys of 7 and option 8 | The broker reuses hypothetical travel lengths between production orders and skips searches for bids that cannot win. |
| PF6 | 9 and 10 independently | 9 reuses scoreboard diplomacy on flash-only redraws and checks war trade denials in one DLL call. 10 holds the last scoreboard during settlement and publication. A cold contact tooltip stays empty until publication. |
| PF7 | 5 | Four results per participating unit reuse modifiers against exact opponent class profiles. Command assignments and stack effects stay live. Combat previews and pending Fluid turns use the original calculation. |
| PF8 | 5 | One bounded walk checks combat and pending removals. Temporary units alone no longer trigger a group snapshot. |
| PF9 | 8 | Both path searches discard the entire heap without comparisons and retain vector capacity for the next search. |
| PF10 | Always | Both path generators discard the tree, group edge costs and plot validity when live validation rejects a cached route. |
| PF11 | Always | An unhandled movement domain starts with a zero cost bound on reused nodes. |
| PF12 | 5 | Promotion scoring skips missing terrain and feature modifier arrays and still evaluates terrain damage immunity. |
| PF13 | 6 | Spawn rules reuse vector storage within one player pass. Each rule starts with an empty candidate list. |
| PF14 | 7 | Routine city support uses a shortlist and travel deadlines. Immediate threats and minimum defense have separate search budgets. |
| PF15 | 7 | A healthy single guard at an accepted, safe city post reviews its full plan every third turn. |
| PF16 | 7 | Military happiness requests need actual or imminent unrest. The threshold of ten controls extra support requests and allows emergencies. |
| PF17 | 7 | Property control accounts for travel, near completion of local training, secondary effects and the price of leaving a donor city. |
| PF18 | 7 | Friendly units can reduce local danger to zero without cancelling a city's other strategic threat factors. |
| PF19 | 3 and 7 | Recheck an existing guard destination before searching for another city or fort. |
| PF20 | 8 and 7 independently | 8 passes the requested deadline to path probes. 7 limits otherwise unlimited idle general, city defender and naval escort rendezvous to six turns. |
| PF21 | 7 | Protect boarding orders from competing contracts, complete loading at the port and unload only the workers the destination needs. |
| PF22 | 5 | Reuse combat danger during one status selection. |
| PF23 | 5 | Stop the owner-only best city defender check once the candidate loses, keeping the original tie order. |
| PF24 | 4 | Skip growth checks for a cached non-food unit that still meets the criteria and can be trained. |
| PF25 | 5 | Share eligible interceptors within one AI strike or bombing decision. Refresh the list on a revision change. |

[Stage B](OptimizationContext.md#etap-b-i-pf18pf25-na-x86) protects map and path lifetimes, rechecks actors and groups after orders and keeps cautious movement for healers and property responders. These safeguards apply with all ten options off as well.

[Stage A and PF14–PF17](OptimizationContext.md#etap-a-i-pf14pf17-na-x86) include seven unconditional corrections to worker speed storage, guard orders, departure counts and unit status selection. The save layout is unchanged.

Install the matching `Assets/Python/Screens/CvMainInterface.py` and DLL together. [PF6 and PF7 checks](OptimizationContext.md#dowódcy-pf6-i-pf7-na-x86) include the separate commander and commodore fix, which applies with every setting.

All ten controls default to on. Limit Scene Redraw is sampled when entering an eligible redraw interval. The turn features apply at the next full round in single player. Smart Python Processing is sampled before the world events. The player options are sampled after map processing. Map-specific optimizations require Earth. Multiplayer, simultaneous turns, World Builder and Advanced Start retain their exclusions. AI choices and random draws can change.

Fluid End Turn is experimental. It samples ID 14 when the human ends a turn. After AI movement, Limit Scene Redraw releases the scene and one in-process x86 worker handles world settlement, including Smart Turn Processing if active. Planning input is buffered until publication. The player must move first in an ordinary single-player Earth game with no other initialized maps. The existing synchronous path remains available. Set `C2C_FLUID_TIMINGS` to a writable TSV path before starting the game to compare planning readiness, first preview and per-phase elapsed time with Fluid off and on.

## Dynamic Viewport

Open **BUG → General → View options**. The x86 DLL reads the following settings once at startup. Restart the game after editing them. These keys replace the old static viewport and border settings. Existing values under the old keys are ignored. The ten performance controls and graphical paging remain independent.

| BUG key | Default | Meaning |
|---|---|---|
| `EnableDynamicViewport` | On | Render a moving window. Turn off for the full map. |
| `DynamicViewportWidth` | 40 | Resident columns, 24–128 |
| `DynamicViewportHeight` | 26 | Resident rows, 18–128 |
| `DynamicViewportAheadX` | 4 | Extra columns to preload in the direction of travel, 0–16 |
| `DynamicViewportAheadY` | 4 | Extra rows to preload in the direction of travel, 0–16 |

Dimensions are capped by the map. W visits ready groups in the current view first. If the chosen group is fewer than three tiles from a viewport edge, W recenters the window to keep the group clear of the HUD. It skips the reload when the map boundary prevents gaining any space. The regular preview refreshes after scrolling and jumps. The optional native adapter for a selected source outside the window, indicator workarounds and camera limits depend on a compatible executable and the separate `ENABLE_NATIVE_EXE_PATCHES` opt-in in `GlobalDefinesAlt.xml`. Its default remains 0.

Run `python3 -B Test/DynamicViewport/test.py` with a C++17 compiler. The tests use stand-ins for the native game UI. In BtS check the following on a large map with graphical paging both on and off.

1. Hold the pointer still while panning horizontally, vertically and diagonally, then jump across the minimap. Check the route after W, automatic selection and the next human turn. Test W at distances of two and three tiles from each movable edge. Only the two-tile case should reload.
2. Scroll a commander, commodore, aircraft or bombard unit just outside the view. Check the visible part of each field, the target under the cursor and the order destination. Test both a wrapping seam and a non-wrapping pole.
3. Place a tactical dot and a sign, pan away and return. Check city plots, blockade borders, the military advisor, resource icons and World Builder brushes. A recycled slot must lose its old overlay.
4. Save, load and cycle a turn with Fluid End Turn and Limit Scene Redraw enabled. Check that selection, terrain, fog, rivers and the path preview recover. Restart with Dynamic Viewport disabled and verify full-map controls.

## Saving and loading

**BUG → General → AutoSave → Use background autosaves** is a separate setting. It defaults to on. The performance button leaves it alone.

| Mode | New manual and quick saves | New autosaves |
|---|---|---|
| Single player, on | V5, synchronous | V5, background compression and publication when available |
| Single player, off | V4 | V4, native |
| Multiplayer | V4 | V4, native |

A failed worker setup falls back to native saving without changing the selected format. Loading follows the file header. **A V4-only DLL cannot open V5.** Keep the original file when upgrading. To make a V4 copy, load in this build, uncheck the setting and save under another name. Compatibility also depends on game rules and XML. See [background autosaves](../DevExtras/BackgroundAutoSave.md) for implementation details.

## Diagnostic Saves

[Diagnostic Saves](DiagnosticSaves.md) defaults to on in BUG → General → AutoSave. It requires single-player V5 background saves. It also captures turns outside the normal autosave interval. Install the matching x86 `C2CDiagnostics.exe` beside the DLL for external ZIP creation, memory sampling and dumps. Reports stay in the profile's `Saves\single\Diagnostics` directory. Extended Diagnostics defaults to off.

## Existing profiles and diagnostics

The original 13 booleans in the Main section of `BUG Main Interface.ini` keep their positions. Every missing key, including `FluidEndTurn`, defaults to on. Loading an old profile or opening the tab preserves every switch. A partially enabled group has an unchecked box. Hover over it to see which parts are active. Click once to enable all its parts or twice to turn them all off. To isolate one mechanism, close the game and edit its individual INI key. The existing `C2C_PHASED_TURNS` environment override still takes precedence.

The city and empire schedules remain independent. Worker, garrison and transport searches share Dispatch and retain their own eligibility rules. Enabling all three activates Property Control, healers and the [additional assignments](SmartAI.md#additional-assignments) under option 7. These include investigators, detection, escorts, regular transport, aircraft and civilian missions. The map indexes and active plot mask share ownership, terrain and feature change notifications. A map reset clears the transient indexes and assignments together.

The DLL uses one call to `performancePlayerMask` for the ten player settings with original IDs 3–12. Missing or invalid results fall back to the individual BUG getters. Redraw, phased turns and world events retain their special sampling rules.

## Building evaluation

Option 4 restricts both building evaluators to units with a matching required building or resource supplied by that building. The bulk evaluator also keeps all units with a train condition. Both lists retain unit ID order. Technology, resource availability and condition evaluation still use current city state. Run `python3 Test/RuleIndex/test.py --before 493b7ab --xml` to check the ordered lists against full scans.

## Property propagation and city spread

The property correction fix applies with all settings. It replaces each context's prediction buffer before correction. Games using the previous solver may see different property values.

* **4 Adaptive AI Management** indexes corporate rivals, headquarters technology prerequisites, team technology counts, city resource contributions, positive religion influences and religion or corporation definitions with property effects. Changes to resources, minting and technologies expire cached inputs. Population, political rules, active competitors and headquarters stay live.
* **5 Smart Unit Processing** filters global property rule groups before iterating units. A group containing a relation stays eligible because the effect may act on another object.
* **6 Smart Map Processing** shares radius-one plot geometry across direct propagators. Each channel keeps its own activation, target conditions, strengths and rounding. Only nonnegative diffusion edges that cannot transfer even one point are dropped. Each round checks current local values again so negative targets and new incoming influences remain eligible. The solver preserves prediction and correction for propagation, interactions and sources in that order.

Either 4 or 6 enables a temporary list of connected sources per owner for each target city. Corporation and religion phases build separate lists because the network can change between them. Religion spread takes the strongest contribution per eligible religion in one traversal. Corporation trials reuse distances and stop at the first successful change. The existing player order, running threshold in corporation decay and draw order are preserved.

Option 6 reuses the prediction map nodes and keeps two 256-slot lookup tables for recent objects. Each hit requires the same object pointer. The tables expire at the phase boundaries. Propagator contexts build their target and amount vectors in place.

Run `python3 Test/PropertySpread/test.py --only properties --optimized-before --before 0051c34 --repeat 9` to compare with the previous optimized solver. See [the comparison tests and measurements](../Test/PropertySpread/README.md).

## Verification

See [the integration suite](../Test/PerformanceIntegration/README.md). On Windows open an old mixed profile, inspect the tooltip, click the button and reopen the screen after restarting. Check all ten boxes, turn one group off and verify its INI keys. Compare a full round with Fluid disabled against the previous DLL at the same 13 settings. Then repeat with Fluid enabled on the new build.
