# Full viewport teardown: stale improvement and resource models

Full viewport switches called `CvPlot::destroyGraphics()` with its default
`allowLayoutCreation=true`. `hideGraphics(ALL, true)` destroys the plot builder,
then calls `setLayoutDirty(true)` while the plot still belongs to the old
viewport. With graphical paging disabled, `isGraphicsVisible(FEATURE)` does not
require the cleared graphics mask, so a farm, pasture, mine or bonus builder can
be created again. The subsequent remap leaves this old builder alive on its old
world plot. Skipping the new plot's graphics setup does not remove that model.

`CvMap::beforeSwitch()` now uses `destroyGraphics(false)`, matching rolling-strip
teardown. This removes old models without allocating a replacement during
cleanup. It leaves deferred/hidden terrain rebuilding, gameplay, fog, save data
and XML unchanged.

`Test/ViewportPagingLifecycleRegression.py` executes the production graphics
visibility, destruction, layout and plot-builder functions. It reproduces the
old re-creation with paging OFF, verifies that the actual full-switch call
retains no builder with paging ON or OFF, and checks existing unit/layer teardown
behavior. The fixture passes with Clang 23.1.6.

Native build and game evidence are retained under shared
`Build/ViewportModelCleanup_2026-11-28` and
`Build/ViewportMemoryAudit_2026-11-28`. This change is separate from the committed
minimap-frame styling update.

## 48x27 viewport and Sunlight validation (2026-11-28)

The configured viewport and native rolling dimensions are now 48x27 (1,296
slots). Both sides must change together: a different XML size alone bypasses
the rolling path. All 66 native compilation units were rebuilt with Clang
23.1.6, legacy x86 ABI and the retained Full LTO/PGO/CS-PGO configuration because
the fixed viewport arrays change the internal class layout. The existing
minimap-frame fix is already committed separately as `94ce1f3f5`.

Four native suites pass: teardown lifecycle, unpaged strip priorities, path
preview and world boundaries. The boundary fixture now derives its dimensions
from the production header and exercises the odd-height ring across repeated
X/Y shifts, both poles and world wrapping.

Sunlight T3622, original C2C/performanceFinal provenance, 144x96 world, 12644
revealed plots, windowed 1280x800, graphic paging explicitly OFF in the actual
BUG option with native options refreshed. The isolated game completed 77 camera
stops in 316.913 seconds: horizontal and vertical rolling, minimap jumps, forced
full reloads and three map sweeps. Each sweep covered all 13824 world plots.
Rolling traces recorded 24 batches, releasing 61 outgoing city models and 759
outgoing unit models. These counts do not include full-switch destruction or
individually count farm/resource builders; the latter re-creation is covered
by the actual-function native regression.

| Settled position | Private MiB | Working set MiB |
| --- | ---: | ---: |
| Initial view | 1309.44 | 1355.09 |
| Return after sweep 1 | 1376.32 | 1469.70 |
| Return after sweep 2 | 1387.68 | 1482.49 |
| Return after sweep 3 | 1391.90 | 1486.75 |

Values are medians of the final two sampled seconds at each stop. Peak sampled
private memory was 1402.05 MiB; the minimum sampled largest free x86 address
region was 983.38 MiB. Sampling requested 250 ms for process counters and 2 s
for read-only address-space scans. No allocation failure was observed. Memory
does not return to its initial OS commitment: later sweeps added 11.35 and
4.23 MiB at the same return position, much less than the initial warmup. This
is not proof of zero leaks or of complete engine/GPU cache eviction. The native
trace likewise shows no immediate private-commit drop after strip destruction.

The game remained at T3622. Both RNG seeds changed once at observer time
163.664 s during the second sweep; the cause was not established, so this is
not a gameplay-determinism validation. Foreground state also changed later:
the game owned the foreground for 64.36% of camera-phase process samples.
No FPS or responsiveness benchmark is claimed from these observations.

Evidence: shared `Build/Viewport48x27_2026-11-28/results.json`, phase-summary.csv,
four internal suite logs, production build identity and
`sunlight-01-paging-off` raw camera/process/rolling logs. DLL SHA-256:
`7fcad2edf396bc0aadbf9ee41cbbd3e08fa77285f5001f4bf4647b6d2afd010a`.
Input save SHA-256:
`0e452d94b1bf191f47b3ab323a14bb06af84c37e46dbff68f540a366a57d9e1c`.
The game is closed, private runtime files are restored, and the input save is
unchanged. No original C2C/performanceFinal save was run on routeRev.
