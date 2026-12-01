# Main HUD minimap ownership

With viewports enabled, the full-map overlay owns the HUD minimap: its raster,
camera outline, visibility and click/navigation controls. The HUD no longer
initializes the EXE minimap behind it, refreshes that minimap's visibility, or
hides/shows `_FXS_Screen_Bogus_Minimap_Name`. City, globe and hidden-interface
modes hide the overlay without activating a second map. The no-viewport
configuration retains the stock map; advisor screens are unchanged.

The change follows a one-off `RuntimeError: unidentifiable C++ exception` at
`ViewportMinimap.update -> screen.show` during a normal AI turn, before Fluid.
That original exception did not reproduce deterministically in repeated runs
or the initial GUI lifecycle probe. Removing the duplicate native path is the
requested ownership change, rather than proof of that exception's exact cause.

Validation, 2026-12-01:

- `Test/ViewportMinimapOwnerUI24.py` executes the real HUD entry points on
  Python 2.4. It rejects every native initialization/visibility/widget call in
  viewport mode, including city/globe/hidden states and repeated initialization,
  and checks the no-viewport path. Both old branches fail this contract; both
  updated branches pass.
- The existing `MinimapCameraUI24.py` and `MinimapWaterFogUI24.py` pass on both
  branches, using Clang 23.1.6 to host the actual Python 2.4 interpreter.
- In the original BtS engine with the compatible performanceFinal Sunlight
  save, 16 HUD rebuilds after invalidating individual overlay roots, hide/show,
  12 repeated init callbacks, and an actual minimap click all pass. The viewport
  moves from (75,30) to (122,70), showing target (142,94). Instrumentation rejects
  native minimap APIs throughout the test and records zero such calls.
- The in-game fixture uses performanceFinal assets/save. RouteRev validation
  uses its own Python source in the same Python 2.4 tests; no original-branch
  save was loaded with routeRev gameplay.

Raw probes, controller, interpreter tests and restoration hashes are retained
under `Build/MinimapRebuild_2026-12-01`. The private test overlays (16 files),
DLL and settings were restored; the original save and live DLL are unchanged.
This is a Python-only change and needs no DLL rebuild.
