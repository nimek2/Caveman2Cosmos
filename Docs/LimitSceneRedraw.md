# Limit Scene Redraw

**BUG Options → General → Misc → Limit Scene Redraw** appears immediately before Smart Turn Processing. The default is on. The setting is independent of Minimize AI Turn Slices, Smart Turn Processing, Persistent AI Plans and Adaptive City Management.

## What the switch does

The PerformanceFinal prototype reused checks of render-window readiness. This branch lacks that helper, the dynamic viewport minimap module and the Fluid world worker. Here the DLL supplies a shared decision for the equivalent presentation work. The game window stays visible. This option does not change focus, the EXE message loop, Present, movement, animation queues, combat or simulation timers.

- While a living single-player human is between turns, or during autoplay or autorun, the DLL defers ordinary viewport recentering and skips camera sampling, plot sorting and graphics page-ins. The paging code still checks memory pressure and can evict graphics. The view may remain still or incomplete while waiting.
- The DLL coalesces ordinary flag refreshes, unselected plot overlays, blockade overlays, Python minimap refreshes and already delayed landscape rebuilds. Forced rebuilds, save/load transitions and completion of an in-progress viewport switch remain available. No unit or plot pointer is retained by the limiter.
- The Python screen uses the same decision for updateScreen and redraw after minimap initialization. The separate updateWaitingForPlayer path remains available. Some interface elements, including the clock or research display, may lag. With an older DLL the Python guards fall back to the original behavior.
- The DLL checks for player control, pause, diplomacy, popups and city screens. With Smart Turn Processing enabled, a human first in the rotation keeps the limit through the synchronous batch. Returning control after the batch restores drawing. Pause, diplomacy and interactive screens still take precedence. On release it handles pending requests once and the next regular update resumes paging and screen refresh. There is no unconditional full terrain rebuild. Multiplayer and World Builder are excluded. No changes to save data are required.

The option is sampled on entry to an eligible interval. For comparative runs, set it before ending the turn or starting autoplay. Install the matching DLL and Assets together.

## Verification

Run `python Test/LimitSceneRedraw/test.py` from the repository root with Python 3 and g++. This checks the BUG setting, six localizations and both screen guards. It compiles the real scheduling and paging code and selected method bodies against test doubles. The fixture has 13,824 plots, matching the plot count in Sunlight88. The synthetic grid, camera and engine calls are test data. Over 120 AI update calls it performs 120 sorts with the option off and zero when on. It also checks eviction, player 49, turn transitions, autoplay, UI exceptions, the disabled setting and coalescing. These are update calls, not complete game turns.

For in-game timing, use the same build and save for visible/off, visible/on and hidden/off runs. Keep CPU speed, graphical paging, camera, renderer, presentation interval and the other turn options fixed. Compare average and p95 time over repeated runs and verify the first human frame, flag placement, minimap, map switching and paused autoplay. The EXE and GPU can still draw frames while DLL work is deferred.
