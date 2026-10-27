# Multiple Improvements for Caveman2Cosmos

A complete modmod overlay with the replacement DLL, XML and Python files.
Includes the scenario setup, save reload, workboat, building-bonus and reef-net
rendering fixes, together with the latest hover UI. No earlier
Multiple Improvements download or separate UI patch is required.

## Installation

1. Close Civilization IV.
2. Extract this ZIP into your existing `Mods/Caveman2Cosmos` folder and allow
   files to be overwritten. The ZIP already contains an `Assets` folder:
   do not extract it inside the mod's `Assets` folder.
3. Start the mod again. For a new game, enable **Map - Multiple Improvements**.

Requires an existing Caveman2Cosmos installation. Built from C2C master commit
`cdfe6d817a1aaa1ddd40a87130bd740dd7ee9312`. It includes a replacement
`Assets/CvGameCoreDLL.dll`; combining it with another DLL modmod requires a
merged DLL build.

## What it does

- One primary improvement plus one additional improvement
  on the same tile. Roads remain separate.
- For example: Farm + Windmill, or Fort + Watchtower.
- The entire fortification chain remains in the primary layer: Abatis,
  Wooden Palisade, Fortified Cave, Fortified Cave with Cache, Fort,
  Command Bunker and Command Center. A fort replaces a farm or mine.
- Windmills, watermills/dams, watchtowers/radio towers,
  groundwater wells, solar panels, sea mills, tidal installations,
  beacons/lighthouses, aquatic defenses, Archaeological Site and Fossil Dig
  Site use the additional layer while the option is enabled.
- Upgrades replace the older member of the same family without consuming
  another slot. Watchtowers can coexist with primary fortifications. Duplicate
  improvements and a second additional improvement are refused.
- Tile yields include all improvements. Worked-tile output contributes to
  city totals, and city AI uses the combined yields when choosing worked tiles.
- Pillaging targets the additional improvement first, including its normal
  downgrade chain, then the primary improvement, then the road.
- WorldBuilder can place and remove improvements on both layers.

With the option disabled, improvements keep their normal placement rules.
This version retains the existing improvement yields; it does not rebalance
them for stacking.

## Hover help

The normal tile hint keeps its existing yield display and other information.
Improvement names appear at the top, separated by commas. **Hold Shift** to
show the existing details for additional improvements beside the normal hint.
There is no separate Total Output panel.

Resource access is checked across both layers. A deposit contributes one
connected resource even if both improvements provide access to it. Removing
one provider retains access through the other. Upgrade validation also checks
the retained layer before rejecting an upgrade for loss of resource access.

Workboats retain their XML build lists: an early Workboat builds Fishing
Boats, while Modern Workboats can build Sea Mills and Tidal Harnesses. Marine
additions use the same one-slot limit and preserve primary Fishing Boats.
Beacons and lighthouses retain the original reef feature, its yields,
navigation effects and art. Their identity also occupies the secondary slot,
so they cannot be stacked with a Sea Mill or another unrelated addition.
A lighthouse replaces its beacon; removing it restores the ordinary reef
without removing Fishing Boats. The AI evaluates the resulting reef yields.
Fishing Boats keep their primary gameplay identity and building bonuses.
Only their rendered net/buoy meshes use a raised variant over a reef addition;
boat geometry and ordinary Fishing Boats are unchanged.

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

## Existing saves

For a tagged save made before the new option existed, single-player loading
offers **Multiple Improvements Detected**. Choose Yes to enable the option and
recalculate modifiers, or No to leave it disabled.

During recalculation, tagged improvements move from the primary slot to the
additional layer, leaving the primary slot free. Existing reef features with a
beacon or lighthouse gain their corresponding secondary identity. Repeating
recalculation leaves migrated improvements unchanged. Upgrade progress
and remembered improvements are preserved. Saves that already contain the
option with it deliberately disabled do not prompt again.

When loading a save from the earlier two-addition version, only the first
valid additional improvement in serialized order is retained; the other is
removed. Its upgrade progress and each team's remembered information are
converted to the one-slot limit. The disk format retains its original array
width for compatibility. Recalculate modifiers after loading such a save to
rebuild city yields and improvement counters. Keep a backup before upgrading
an experimental save.

The DLL also fixes an inherited save-reader ordering error for separate land
commander and naval commodore maps, which could otherwise make a later save
unreadable during tagged plot loading.

## Package contents

`Assets/` contains all runtime files for this modmod. `SHA256SUMS.txt` lists
checksums. Technical details and offline verification notes are in
`docs/MultipleImprovements_Implementation.md`.


## Verification in this release

Tested in the Atomic save with real workboat construction, reef lighthouse
upgrades above nets, city building bonuses, shared resource access and AI sea
construction. The AI completed a lighthouse above existing Fishing Boats during
three turns of autoplay. The resulting save reloaded with all 2658 improved plot
states unchanged. Pillaging selects the secondary layer first on all 215 plots
with an additional improvement in that save. Modern-era nets were checked
visually above the reef lighthouse; all five era variants are included.
