# Multiple Improvements

Base: master `cdfe6d817a1aaa1ddd40a87130bd740dd7ee9312`.
Branch/worktree: `Multiple-Improvements`, `Build/MultipleImprovements`.

## Rules

- Enable **Map - Multiple Improvements** when starting a game.
- A plot has one primary improvement and at most one additional improvement.
- Routes are separate and do not consume an improvement slot.
- Improvements tagged `<bSecondaryLayer>1</bSecondaryLayer>` belong exclusively
  to the additional layer while the option is enabled. Untagged improvements
  belong exclusively to the primary layer.
- An additional improvement cannot occur twice. Members of the same upgrade
  family replace one another. Ordinary builds cannot downgrade that family.
- The full fortification chain stays in the primary layer: Abatis (Thorn Hedge),
  Wooden Palisade, Fortified Cave, Fortified Cave with Cache, Fort, Command
  Bunker and Command Center. A fort replaces an existing farm or mine.
- Watchtowers and their upgrades stay in the additional layer.
- When the option is disabled, the tag has no effect on ordinary placement.

The 23 tagged types cover windmills, watermills/dams, watchtowers,
radio towers, groundwater wells, solar panels, sea mills, tidal installations,
beacons/lighthouses, aquatic defenses, Archaeological Site and Fossil Dig Site.
Other proposed cultural or sacred-site improvements remain in the primary layer.

## Existing saves

A tagged save whose saved game-option mapping does not contain the new option
offers **Multiple Improvements Detected** on load in single-player games.
Choosing Yes enables the option and runs modifier recalculation. Choosing No
leaves it disabled. A save that already contains a deliberately disabled option
does not trigger this prompt.

Migration is idempotent during recalculation. It moves tagged primary
improvements to the additional layer and leaves the primary slot empty. It
preserves upgrade progress, plot defense damage, player/area counters and
remembered improvements under fog. It does not replay improvement-built events
or grant construction effects again. Existing beacon/lighthouse reef features
are also recognized and recorded in the secondary slot. Each recalculation
checks for old feature-only records so saves migrated by an earlier build can
be upgraded too; already migrated records are left intact. The historical
per-map completion flag remains serialized for save compatibility.

When loading a save from the earlier two-addition version, only the first
valid additional improvement in serialized order is retained; the other is
removed. Its upgrade progress and each team's remembered information are
converted to the one-slot limit. The disk format retains its original array
width for compatibility. Recalculate modifiers after loading such a save to
rebuild city yields and improvement counters. Keep a backup before upgrading
an experimental save.

## WorldBuilder

Use the existing improvement palette. Click a mine/farm and then one
tagged addition. Clicking an already present addition does not duplicate it;
a second distinct addition is refused. A member of an existing family replaces
that family member without consuming another slot.

Right-click removes the selected additional improvement. The plot editor marks
all present improvements. Choosing None clears the improvements. WorldBuilder
text saves include separate `AdditionalImprovementType=` entries.

## Hover and recommendations

For plots with known additional improvements, ordinary hover retains the normal
plot hint and its existing yield display. A comma-separated list of the known
improvements appears at the top, with **Hold Shift to see details** below the
normal hint. Holding Shift adds the existing improvement hints side by side.
There is no separate Total Output display. Unrevealed additions do not appear
in the UI.

Totals use the normal yield calculation, including each improvement's applicable
route, technology, civic, resource and irrigation modifiers. No yield rebalance
is included in this implementation.

The city screen uses this same aggregate plot yield. When a citizen works the
plot, both improvements contribute to city food, production and commerce.
Adding or removing an extra updates the city's totals by the yield difference;
unworked plots contribute no worked-plot yield. City AI compares the resulting
combined yields and retains resource connections supplied by the other layer.
Citizen assignment follows `AI_addBestCitizen` -> `AI_plotValue` -> `getYield`:
its existing food/production/commerce priorities score the combined output,
including the addition. Layer changes mark citizen assignment dirty.

Worker action highlighting evaluates an eligible additional build even when the
primary slot is occupied. Existing recommendation rules still decide whether to
highlight it; build legality prevents duplicates, over-capacity builds and
invalid family changes.

Resource access is checked across both layers. A deposit contributes one
connected resource even if both improvements provide access to it. Removing
one provider retains access through the other. Upgrade validation also checks
the retained layer before rejecting an upgrade for loss of resource access.

Workboats retain their XML build lists: an early Workboat builds Fishing
Boats, while Modern Workboats can build Sea Mills and Tidal Harnesses. Marine
additions use the same one-slot limit and preserve primary Fishing Boats.
Building improvement requirements check both layers. Improved-plot counts count
each tile once, while improvement-specific specialist bonuses count the matching
type on either layer. Sea-worker local build selection uses the city working
the plot, and safe automation allows an eligible complementary build above an
existing primary improvement.

Worker build tooltips identify complementary improvements and explicitly
state that the existing primary improvement is preserved. Upgrade tooltips
also name the additional improvement being replaced. The build yield preview
subtracts only the improvement replaced in the same layer. Civilopedia entries
for tagged improvements explain the complementary slot, its one-improvement
limit and upgrade rules, qualified by the Multiple Improvements game option.

## Implementation

`CvAdditionalImprovements` owns a 64-bit presence mask, one upgrade
progress counter, remembered types per team and optional transient graphics.
Saves contain remapped improvement types rather than raw bit positions, so XML
reordering does not reinterpret the mask. Upgrade and pillage links determine
families; no English improvement names are hardcoded into placement logic.

`CvPlotAdditionalImprovements.cpp` integrates mutations with counters, visibility,
trade networks, irrigation, yields, city happiness/health and AI invalidation.
Additional models use separate PlotBuilder entities backed by read-only visual
plot proxies. They reuse existing improvement art and are discarded with the
normal graphics paging lifecycle. Proxies are not registered as map plots and
are not saved.

Existing special effects are included in the layer: visibility range and sight
height, visibility/invisibility intensity modifiers, culture, fort ownership,
defense, bombardment/pillage targets, resource connections and well irrigation.
The existing visibility rule is retained: a watchtower's range bonus augments
units on its plot. It does not add a new independent observer.

## Offline verification

The scenario setup compatibility fix appends new data members in `CvInitCore`,
`CvMap`, `CvPlot` and `CvImprovementInfo`. Existing fields retain their original
positions for callers in the original executable. The compile-only layout
regression checks all 58 original `CvInitCore` members against master; placing
the migration flag in the middle reproduces the regression. The crash dumps
from the reported failed run show audio-thread exceptions. The user confirmed
that the revised package passes scenario setup and works in-game; this does
not establish which layout change was responsible for the original failure.

- `Test/PrepareMultipleImprovementsLayoutTests.py`: prepares the compile-only
  `MultipleImprovements-layout` FASTBuild target. Run the generator from the
  worktree root after creating `Build/validation.bff`, then run FASTBuild with
  the generated `Build/MultipleImprovementsLayoutTests/layout.bff` configuration.
  `--reproduce-before-fix` injects the original flag placement into a temporary
  test header only; compilation must fail, while the default case must pass.

- `Test/MultipleImprovementsReview.py`: XML selection/schema/option ordering,
  BUG/project registration, native hint and yield preservation, improvement
  names, Shift details, retirement of the separate total panel and fog.
- `Test/PrepareMultipleImprovementsTests.ps1`: prepares a standalone native test
  build using the actual layer implementation and production sight functions.
  Build/run its generated `tests.bff` with FASTBuild target `LayerTests-run`.
- Native tests cover capacity, duplicates, independent families, full-capacity
  upgrades, pillage downgrades, progress, bit 63, fog memory, legacy fields,
  XML-bit reordering, enum remapping, tower sight before/after moving layers,
  combined primary-improvement/tower sight, upgrades/removal, caps and the disabled option.
- Native yield tests exercise production secondary-layer summation and
  plot-to-city updates, including both improvements, removal, repeated updates,
  unworked plots and resource connections retained across the other layer.

The DLL is compiled in Release configuration. Civilization IV is not started by
these checks; in-game behavior and the final model placement remain for the
user's requested WorldBuilder inspection.

## In-game verification

A disposable copy of the Atomic-era reference save completed six turns, 742 to
748, with the one-addition limit. Two native modifier recalculations succeeded:
88 improvements migrated with their types, owners and routes retained; repeating
the recalculation left the complete map snapshot unchanged. Fortifications
remained in the primary layer.

Controlled tests confirmed additional yields reaching the worked plot and city,
restoration after removing the addition, duplicate/capacity rejection, a tower
upgrade at full capacity and a real Hydro Dam worker build above a Farm.
Natural gameplay produced 110 additional-improvement placement/upgrade events, 110 above occupied primary
slots. All seven map snapshots obeyed the layer and capacity rules. No crash
or Python error occurred in the completed run. The original save and installed
runtime files were restored. These observations do not establish balanced yields
or optimal AI choices.

## Shared resource verification

The standalone native suite extracts the production `isBonusExtracted` and
`updatePlotGroupBonus` functions as well as the layer resource predicates.
With two providers on one deposit, 100 cycles (600 mutations) retain a single
resource contribution. Removing either provider keeps access through the other;
removing the last removes the contribution. Missing trade technology, obsolete
resources, disconnected plots and unowned plots also pass. The isolated fixture
substitutes the surrounding engine objects and asserts that the plot-group
counter never doubles or becomes negative.

The complementary UI update and resource-aware upgrade validation compile in
Release. XML validation covers 407 files, and Civilopedia Python grammar checks
pass. The subsequent real-engine overlap run passed for Fort + Archaeological
Site / Ancient Relics and Fort + Fossil Dig Site / Fossil Beds: five cycles
per resource and 120 state changes in total. Every expected/actual resource
count matched, including both removal orders and removal of the final provider.
No crash or Python error occurred. Both native recalculations passed, and the
original save remained unchanged. The tested DLL includes the complementary
UI descriptions, yield preview fix and resource-aware upgrade validation.
The earlier completed six-turn Atomic run is described separately above.


## Marine additions, buildings and save reload

Sea-worker local selection uses the plot's working city, rather than asking
for a city physically occupying the water plot. Safe automation permits a
valid secondary addition over an occupied primary slot. AI comparisons retain
current city/terrain modifiers and use build predictions that include the
replacement reef feature's yields.

Feature-backed beacons/lighthouses occupy the mask slot while retaining their
native feature for navigation, yields, property sources and rendering. A
lighthouse pillage link defines its beacon family without creating a passive
upgrade. Worker upgrades follow the reverse pillage link. Removal restores the
base reef; external incompatible feature changes remove the recorded addition.
No duplicate feature model is drawn through an improvement proxy.

The rendering-only IMPROVEMENT_FISHING_BOATS_ABOVE_REEF is never assigned to
plot gameplay state. getVisibleImprovementState selects it for known nets plus
a known reef addition. It uses five era-specific NIF variants with net/buoy
vertices raised by 16 model units, leaving boats, waves, textures and animations
in their original positions. Tools/GenerateReefNets.py reproduces the models
using PyFFI and the original vanilla Nets.nif plus repository era variants.

Generic improved-plot counts include secondary-only plots once. Building
location requirements use hasImprovement across both layers, and type-specific
free specialists include their matching improvement in either slot. Changes
invalidate the city's assignment and best-build caches.

The inherited CvPlot reader interleaved commander and commodore maps although
the writer serialized them separately. It now consumes each map with its own
size, in writer order. Tagged field IDs are bounds-checked before dictionary
lookup, and incompatible-field diagnostics include the field name and type.
The previously rejected Resource-02 save and a subsequent two-turn save both
loaded successfully with the corrected reader.

Real-engine Atomic-SeaBuildings-04 passed actual Workboat/Modern Workboat
missions for Fishing Boats and Sea Mill in both orders, slot enforcement,
resource retention, additive sea yields, Marina specialists and the actual
High-Tech Cultural Enrichment bonus for a secondary Archaeological Site.
Two subsequent AI turns completed without a crash. Lighthouse-specific tests
are tracked separately in the final verification below.


## Final sea, save and pillage verification (2026-10-15)

- Actual workboat missions passed for Coral Reef, Reef and Great Barrier Reef
  lighthouses above existing Fishing Boats. Beacon-to-lighthouse upgrades use
  the occupied secondary slot; removal restores the base reef and retains nets.
  Native feature yields/effects remain present and are never counted twice.
- Atomic-Lighthouse-AI-10 ran turns 742 through 745. Four existing test boats
  retained UNITAI_WORKER_SEA; they received no scripted build mission. The city
  AI valued BUILD_LIGHTHOUSE_CORAL, and a boat chose and completed it at (17,17)
  above Fishing Boats, replacing the secondary beacon. Three turns completed
  without a crash. Secondary plot counts rose from 129 to 215 during autoplay.
  This is a construction regression test on prepared eligible reefs, not a
  claim that global AI priorities have been balanced for stacking.
- A sea worker already at its target now starts the selected native build
  mission directly. It does not generate a zero-distance travel/route mission.
  The city's best-build value and normal canBuild validation still apply.
- Atomic-Lighthouse-Final-Reload-11 used the final Release DLL and loaded the
  resulting native save successfully. All 2658 improved plot states matched
  exactly: primary, secondary, owner and road. All 215 secondary plots selected
  that layer as the pillage target. The protected source save was unchanged.
- Pillaging now selects the secondary layer before any primary, including a
  primary military fortification. Normal pillage downgrade links are retained;
  the primary becomes eligible once the complementary layer is empty, then
  roads follow native behavior. The action hint names the same selected target.
  Extracted production C++ tests exercised secondary downgrade, removal,
  primary removal, empty plots and the disabled-option fallback.
- The final runtime test deployed all five raised-net NIF variants. Modern-era
  nets/buoys were visually checked above the Coral Reef lighthouse in the game.
  Binary model checks cover all five eras: only net/buoy vertices and their
  bounds change; boats, waves, textures and animation data remain intact.
- Release compilation, offline production-function tests, XML/module review,
  whitespace checks and ZIP CRC/SHA-256 verification passed. Runtime ZIPs include
  all five models, XML/Python changes and the replacement DLL; temporary test
  hooks and test saves are excluded.

Final Release DLL SHA-256:
`BB8732DEA83583ECA3496941620397BFB21CD8AE8A29CDEBAFD301FF9D815A13`.
