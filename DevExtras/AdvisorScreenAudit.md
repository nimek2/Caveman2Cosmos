# Advisor screen timing and memory audit (2026-11-29)

This records observations and proposed optimizations, not implemented fixes.
All proposed savings are estimates from code inspection and a separate Python
profile; they have not been validated with a before/after implementation.
Savings concern opening different UI screens and must not be summed as a turn-time gain.

## Workload and method

- performanceFinal `9563e3d591d724d88b16f5dacac15705f7b86a97`.
  Committed Sources and Assets match the published `59029409c` trees.
  Uncommitted recalculation work was excluded from the runtime.
- Published Clang 23.1.6 x86 Full LTO + PGO/CS-PGO DLL, SHA256
  `3ff89d260bf0c9887b9c8b2f6f889644b333d296093ff9f807ec597be32c142c`.
- Compatible original C2C/performanceFinal Sunlight save, turn 3622, map
  144 x 96, active player with 28 cities and 1630 units. Established provenance
  was recorded before launch; no RouteRev save or assets were used.
  Save SHA256: `0e452d94b1bf191f47b3ab323a14bb06af84c37e46dbff68f540a366a57d9e1c`.
- Intel Core i7-12700H; effective clock was not recorded or fixed for this audit.
  Window 1280 x 800, viewport 40 x 26, graphical paging ON.
- 12 available advisors plus 8 additional tabs, each opened four times normally
  and once separately with the profiler: 80 normal observations and 20 profiles.
  Revolution is disabled in this save and was not forced on.
- Standard game entry routines were used, including CONTROL_MILITARY_SCREEN.
  Closing also performed native closeAdvisor, restoring the normal map viewport.
  Extra tabs were selected when opening; these are not in-place tab-switch timings.
- Time is Windows QPC/time.clock from the open request to UI update readiness,
  including required scene preparation. This does not measure GPU frame presentation.
  Technology records visible-content readiness separately from the full work queue.
- Private Bytes and working set were sampled externally. Median sample interval
  was 48 ms. Baseline is the final pre-open samples; retained memory is measured
  after closing and settling for 1.5 s, after normal viewport restoration for Military.
  Peaks are observed, so short-lived allocations can be missed. VRAM was not measured.
- No turns, unit orders, saves or recalculations were performed. Recorded unit state,
  missions and both RNG seeds matched the baseline after all five circuits. Both
  save hashes were unchanged; private runtime files were restored and PythonErr was empty.

The first opening is the first in this audit session, not an independently cold
process per advisor. Shared resources can have been loaded by earlier screens.
Repeated openings are the median of the three later unprofiled openings, in the
same fixed order and turn. Profiler times are excluded from timing and memory medians.

## All measured screens and tabs

Private memory columns are deltas for the first opening: observed peak while
opening/open, then retained after close. Negative values reflect other process
allocations being released; zero does not mean no allocations occurred. A retained
delta can exceed the open peak because closing Military rebuilds the 3D map.

| Advisor / tab | First / repeat ready [ms] | Private peak / retained [MiB] |
| --- | ---: | ---: |
| Domestic / cities | 271 / 203 | +3.75 / +3.75 |
| Finance | 107 / 81 | +1.78 / +1.69 |
| Civics | 87 / 75 | +1.18 / +0.18 |
| Foreign / relations | 39 / 51 | +0.68 / -0.32 |
| Military | 1796 / 2182 | +5.82 / +63.91 |
| Technology | 818 / 1091 | +107.29 / +88.10 |
| Religion | 153 / 214 | +0.12 / -1.38 |
| Corporations | 95 / 115 | +0.00 / +0.00 |
| Espionage | 73 / 73 | +1.61 / +1.61 |
| Heritage | 150 / 134 | +2.24 / +2.33 |
| Victory | 489 / 593 | +0.00 / +0.00 |
| Information / demographics | 62 / 63 | +0.13 / -1.38 |
| Foreign / attitude matrix (Glance) | 548 / 561 | +1.50 / +0.00 |
| Foreign / active deals | 46 / 52 | +0.00 / +0.00 |
| Foreign / resources | 219 / 214 | +2.29 / +2.29 |
| Foreign / information | 265 / 256 | +0.00 / +0.00 |
| Foreign / technologies | 46 / 41 | +0.00 / -1.24 |
| Information / graphs (tab 1) | 397 / 404 | +0.89 / +1.08 |
| Information / top cities and wonders | 1734 / 1937 | +2.41 / -2.28 |
| Information / statistics | 1580 / 1596 | +8.36 / +4.80 |
| Revolution | Unavailable: disabled in save | N/A |

Technology's visible content was ready in 818 ms initially and 1091 ms on repeat.
Its full queue continued for 15.88 s initially and a median 18.59 s on repeat.
That tail is background work, not an additional blocking wait for the player.
The memory peak includes this later work.

## Memory across complete normal circuits

| State | Private Bytes [MiB] | Increase since previous [MiB] |
| --- | ---: | ---: |
| Before first open | 1254.41 | - |
| After circuit 1 | 1415.30 | +160.90 |
| After circuit 2 | 1438.76 | +23.45 |
| After circuit 3 | 1464.02 | +25.27 |
| After circuit 4 | 1483.21 | +19.18 |

Total growth over four normal circuits was **228.80 MiB**. There was no plateau
within the tested range: later circuits still added about 19-25 MiB each.
The largest repeated retained deltas were Military map return (about 12-17 MiB)
and Technology (about 8-10 MiB). These observations do not distinguish a permanent
leak from allocator or graphics-resource retention. Investigate resource lifetimes
with longer repetitions and allocation tracing before naming a leak or promising
an exact memory saving.

## Proposed changes and estimated savings

| Screen | Proposal | Estimated saved per opening |
| --- | --- | ---: |
| Top cities / wonders | Prefilter wonder IDs for the selected display mode; read current production once per city, outside the building/project loop. | **1000-1500 ms** |
| Statistics | Reuse table layout; create only needed rows or paginate/virtualize while retaining access to all entries. Use existing player improvement counters instead of a full map scan. | **800-1300 ms combined** |
| Military | Build only the two selected unit grouping indexes; construct the other six on demand. | **300-500 ms** |
| Victory | Compute historical power only when the Mastery condition using it is enabled; consider append-only player history when enabled. | **300-500 ms** |
| Technology | Bounded visible-column widget pool plus lookahead; create offscreen details, arrows and era backgrounds on demand. | **250-600 ms to visible readiness**; memory saving unquantified |
| Foreign / Glance | Return the sum of the same displayed attitude modifiers directly; format the full explanation only on hover. | **200-300 ms** |
| Graphs | Preserve raw history between opens and append new turns; reevaluate current visibility permissions. Point filtering/smoothing already exists. | **100-250 ms on repeat** |
| Domestic | Prefilter national wonders; avoid hiding thousands of never-created building icons; update changed cells. | 70-110 ms |
| Religion | Build effect descriptions for needed rows; invalidate short-lived city/religion results on relevant city, building or religion changes. | 30-70 ms |
| Corporations | Build static corporation-to-founding-building/unit indexes once rather than rescanning all definitions. | 35-55 ms |
| Heritage | Create visible icons with small lookahead and reuse unchanged trait text. | 30-60 ms |
| Finance | Bulk active-building enumeration or a correctly invalidated economic summary instead of all-building scans per city. | 20-35 ms |
| Civics | Reuse static layout/icons; refresh availability, selection and cost. No civic AI changes. | 15-30 ms |
| Espionage | Rebuild missions only when target, city or espionage state changes. | 5-15 ms |
| Demographics | Already fast in this workload; low priority. | Not estimated |
| Revolution | Requires a separate compatible save with the module enabled. | Not estimated |

### Evidence and correctness constraints

- **Top cities/wonders:** `Assets/Python/Screens/CvInfoScreen.py`,
  `drawTopCitiesTab` / wonder enumeration. Profile self time was about 1778 ms.
  The city/building loop repeatedly reads production inside the inner loop.
  Existing population filtering and top-five selection already operate; preserve
  ordering and fog/espionage visibility. Five plot previews may contribute too,
  but the profile does not isolate their individual native cost.
- **Statistics:** the separate profile recorded 20,599 `getWidgetHelp` calls.
  Most cost is table creation, so eliminating the map scan alone cannot yield
  the entire estimate. `CyPlayer.getImprovementCount(type)` already exists in
  `Sources/CvPythonPlayerLoader.cpp` / `Sources/CyPlayer.cpp`; no new multi-turn
  improvement cache is necessary. Optional nonzero filtering must retain a way
  to show all entries rather than silently remove information.
- **Military:** `UnitGrouper.calcGroupKeys` ran 1630 times (about 378 ms self);
  `_processUnit` ran 13,040 times, building eight grouping indexes though the
  default view selects `loc` and `type`. This is the first, smaller experiment.
  A separate architectural experiment could avoid SCALE scene switching by
  providing a 2D map, with a speculative further 1000-1400 ms opening saving.
  Measure map-return latency and retained memory separately; do not treat this
  larger change as already validated or guaranteed additive.
- **Technology:** 942 tech detail updates and thousands of buttons/arrow parts
  were processed. Static benefits metadata is already cached. Do not add a
  duplicate XML cache. Investigate screen/widget ownership and destruction on
  close before attributing the retained memory to one specific object.
- **Victory:** `CvVictoryScreen.py` computes player power history over all past
  turns before the Mastery branch, although the result is used inside that
  branch. Start with skipping unused work rather than a new long-lived cache.
- **Glance:** `CvForeignAdvisor.py` / `sumAttitude` ran 1225 times. It formats
  attitude text and parses numeric components back out. A replacement must
  preserve the sum of displayed modifiers and BUG hidden-information policy,
  not substitute the attitude enum or a raw hidden AI evaluation. Resource and
  trade tabs have separate measurements; the 200-300 ms estimate is for Glance.
- **Graphs:** profile recorded 130,428 `computeHistory` calls. The history cache
  is reset on opening the graph tab. Retain raw per-player history safely across
  opens, updating turn range and access permissions; existing line smoothing is
  not a missing feature to implement again.
- **Other screens:** relevant implementations are under
  `Assets/Python/Screens/Advisors/`. Existing initialization/metadata caches must
  be checked before adding new ones. A production building catalog is not the
  same as a list of buildings currently active in a city.

Suggested order: top cities/wonders, statistics, unused Mastery calculations,
then lazy military grouping. Investigate Technology and Military memory retention
separately. Validate each change with identical compatible save/assets and the same
open/close protocol; compare information displayed as well as time and memory.

## Retained evidence and exclusions

[Machine-readable measurements and profile excerpts](AdvisorScreenAudit-2026-11-29.json)
contain all 80 normal per-open records, leading functions from each separate
profile, provenance hashes, cycle memory and the proposed ranges. The legacy
internal key `information-demographics` means **graphs, tab 1**; the `information`
key means demographics. Labels in this document and JSON explicitly resolve this.

Raw local evidence and harness are in `Build/AdvisorAudit_2026-11-29/audit-07`;
`Report.html` in the parent directory is an expanded local report. These ignored
artifacts are not required to read the committed tables and evidence JSON.
Only complete audit-07 contributes to results. Diagnostic audits 01-06 are excluded:
missing Military close/viewport restoration (01); startup HUD failures (02,06);
attempting disabled Revolution (03); Python 2.4 helper incompatibility (04);
phase-file sharing conflict with the sampler (05). Final audit-07 completed with
clean Python error log and restored private files.
