# City dotmap viewport correction

The Strategy Layer/City Dotmap stores city markers in canonical map coordinates.
Its engine drawing calls take coordinates in the current render viewport. Passing
saved world positions directly to those calls moved the crosses and omitted their
center icons once the viewport origin was nonzero. With a viewport at (75,30),
a marker at (95,43) must draw at (20,13), not (95,43).

The EXE's cached mouse-over plot can also survive a camera/viewport jump. A
stationary mouse could therefore edit a previous world plot, including one
outside the new view. Polling that cached value alone does not correct it.

## Change

* Convert each cross tile and center icon at the rendering boundary, including
  world wrapping and clipping. Off-screen markers stay in the saved data.
* Redraw visible overlays when viewport origin, size, transform or map/player
  changes. Idle frames do not redraw. Re-reading saved markers invalidates the
  view cache, including when loading in the same game process.
* Add `CyMap.getPlotUnderMouse()`: pick the current scene at the cursor and
  return a canonical plot. Reject uninitialized/transitioning maps, globe mode,
  another foreground process, an outside cursor, absent or off-viewport hits.
* Sample preview picks in gameUpdate. Capture the actual input pixels in UI
  callbacks and resolve queued add/remove there too, preserving fast-click
  positions even if the preview or mouse subsequently changes. Cancel queued
  edits across viewport changes and on closing/reopening the editor.
* Refresh the editor point before handling clicks, clear invalid points, reset
  its interface mode and mouse state on entry, guard palette interactions and
  avoid duplicate resolution handlers.

The existing City class, persisted coordinate keys, colors and add/remove net
messages are unchanged. This fix adds no gameplay XML, save fields or RNG calls
and requires no modifier recalculation. Ship the updated DLL and all three
Python files together; older DLLs use the guarded legacy hover fallback.

## Validation

The real Python 2.4 host executes `Test/DotmapViewportUI24.py` against the actual
production modules. Coverage includes the center icon and 21-tile cross, clipping,
rolling viewport changes, idle redraw caching, world wrap, full-map mode, fresh
versus stale hover, add/delete, palette safety, persisted old coordinates,
same-process re-reading and editor lifecycle.

`Test/DotmapMousePickRegression.py` compiles the actual native picker with
verified Clang 23.1.6, checking client coordinates and every rejection boundary.
Both internal suites pass. The previous implementation was also observed in the
real engine sending world coordinates to the viewport renderer.

An initial game run with coordinate conversion restored the saved markers and
center icons, Ctrl+X, Alt+X, palette selection, adding and removing. Its viewport
jump exposed the stale EXE hover, prompting the fresh picker above. The final
native picker run and exact build/probe records are retained in the shared
workspace `Build/DotmapViewport_2026-11-28`.

Game input is a copied compatible original C2C/performanceFinal Sunlight save;
its provenance is retained there. No routeRev save compatibility is inferred.
Player originals and the live installation are not used as test output.


Final game acceptance: `fixed06` passed Ctrl+X/Alt+X, colors, exact fast-click
placement and deletion after a viewport jump, and restoration of saved crosses
and center icons. All 60 test marker keys are preserved after add/remove. The
clicked target (114,42) was used even though the preview still held (112,43);
its center was drawn at local (19,12). Original save/live DLL unchanged, private
files restored and game closed. Full evidence: shared workspace
`Build/DotmapViewport_2026-11-28/Report.md` and `results.json`.
