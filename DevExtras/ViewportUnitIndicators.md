# Unit indicator layer and viewport transitions

## Return-to-unit circle refresh, 2026-11-29

After offscreen browsing, restoring only the saved cursor visibility is not
enough if a native return-to-unit action has already raised that flag while
the scene primitive was replaced. Force a false-to-true transition once when
restoring a previously visible cursor. Keep an intentionally hidden cursor
hidden and leave the exact logical selection, unit orders and movement alone.
The production-controller regression covers an already-true visibility flag
with a missing circle and verifies that idle frames do not repeat the refresh.
This changes Python presentation only; no DLL, XML or save layout changes.

## Reproduction

On Sunlight turn 3622, enable unit icons (native layer `UNITS`, option 2), then
jump to the opposite side of the map using the minimap. On `280ad1cb0`, the
native current layer becomes `-1` on the jump and stays off on return. A plain
turn 3622 -> 3623 without a viewport rebase retains `UNITS`: the transition,
rather than the turn number, triggers the reset. Grid, bare map, yield and score
preferences were unchanged in this reproduction.

`CvMap::beforeSwitch` and `afterSwitch` called `setResourceLayer(false)` even
when resource icons were off. That native operation also disables unit icons.
Skip the redundant resource operation when off, and keep the DLL resource flag
in sync when switching from resources to units. Explicitly disabling the unit
layer remains respected.

## Indicator positions

Unit indicators used only a unit entity pointer. Their fallback target was not
initialized from the plot, unlike resource indicators. When paging releases
the 3D model, the native position accessor has no model position to read and
retains that fallback. Supply the plot point while preserving the unit pointer,
enemy visibility policy, icon, tooltip and colors. Mark the layer dirty after
rolling slots change ownership and after a full viewport rebuild, so indicators
are enumerated for the new view.

This changes presentation only, with no XML, save fields, class layout or RNG
changes. Experimental progressive loading and scroll speed changes are excluded
from the independently built native candidate.

## Validation

- `Test/ViewportUnitIndicatorRegression.py`: executes the production builder
  with a unit that has no 3D model, then changes its render plot point. Checks
  the fallback target, original unit pointer, red enemy ring, tooltip, and
  fog/invisibility and unit category filtering.
- Native x86 Clang 23.1.6 Full LTO PGO/CS-PGO build, DLL SHA-256:
  `ba01f108b0b125c2537cd0c8d2fcc6d4041117c82f15757651c4b5f7baa5a7a9`.
- Sunlight, original C2C/performanceFinal save, 144x96 world, 48x27 viewport.
  Paging OFF: unit-on, resource-to-unit, unit-off and resource-on each survive
  a far minimap jump and return, preserving the layer option. Repeat with grid,
  bare map, yields and scores toggled; restore these preferences and perform
  native edge scrolling and one real turn. All layer/preference checks pass.
- Paging ON: the same five layer/preference scenarios pass, followed by native
  vertical edge scrolling, a physical far minimap click, and one real turn.
  All 1,630 active-player units' snapshot fields, turn and both RNG seeds match
  their initial values immediately before the deliberately requested turn.

## Offscreen selection circle

Preserving the logical unit selection exposed another native presentation
detail: the engine could still draw its white circle at an old render position.
`CyEngine.setSelectionCursorVisibility(False)` hides that graphics cursor
without changing the selected unit or its orders (verified on the runtime).
The viewport controller records its previous visibility, hides it while the
selected unit is outside the resident viewport, and restores it on return or
replacement selection. It defers during scene transitions and respects an
already-hidden native cursor.

Run this controller from the existing `CvEventManager.onGameUpdate` hook;
minimap repainting alone does not guarantee a call after offscreen selection
restoration. `Test/ViewportSelectionCursorRegression.py` executes both the
production controller and this actual callback, including startup, transition,
return, clear-selection and disabled viewport cases.

Final Sunlight cursor checks with the same DLL and byte-identical Python assets:
paging OFF and ON both retain original selected unit `3432523`, hide the native
cursor on a far minimap jump, and restore its white circle at the original
source on return. The active player's complete unit snapshot and both RNG seeds
stay unchanged. ON also completes the queued-jump return check. OFF was closed
after the required far/return checks, before that extra queued check completed.
The existing minimap fog raster and camera-outline regressions also pass on the
actual Python 2.4 interpreter after updating their imported API stubs.

Records: `Build/ViewportIndicators_2026-11-29`. `baseline-off` is an excluded
observer API error; `baseline-off2` is the valid reproduction. `fixed-on` is
excluded after editing its observer during load triggered native Python reload;
it is not evidence of a DLL crash. `fixed-off` and `fixed-on2` are the completed
layer cases. `cursor-off` found missing periodic integration; `cursor-off2`
verified the controller manually and is not an automatic integration pass.
`cursor-final-off` was stopped before testing because its overlay omitted the
event hook asset. `cursor-final-off2` and `cursor-final-on` are the final
automatic cursor cases; only ON has the optional queued-check completion file.
Input saves were not overwritten, and private runtime overlays are restored
after each session.
