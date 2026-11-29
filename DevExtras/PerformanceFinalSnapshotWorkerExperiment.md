# In-process snapshot worker experiment, 2026-11-29

## Result

Moving world preparation to an in-process worker reduced the warm request call to about 2 ms, but did **not** shorten the interval during which game commands were blocked. The tested prototype increased that interval from 0.584 s to 1.455 s and required about 230 MiB of additional private memory. It is retained as a private experiment, not included in the production option DLL or player package.

The preceding V5 improvement remains useful: the published V4 control blocked the main thread for about 18.75 s on warm saves; current V5 performs compression/publication in a separate process after roughly 0.58 s of main-thread preparation in this new control. These are distinct changes. The old V4 measurements were recorded earlier, not rerun for this experiment.

## Direct comparison

Byte-identical original C2C/performanceFinal Sunlight T3622 input, SHA-256 `0e452d94b1bf191f47b3ab323a14bb06af84c37e46dbff68f540a366a57d9e1c`. Both arms used the same private Clang 23.1.6 x86 LTO/PGO DLL and assets, changing only `C2C_THREADED_SNAPSHOT=0/1`. DLL SHA-256 `da568d17902a480940d066ccbafebd83dae38fb426a3a7f741731d5218604a6b`. Window 1280x800, viewport 40x26, graphics paging on. No turns, orders or modifier recalculation. No routeRev execution.

Each arm invoked three real native initial autosaves on the loaded game. Warm means below use calls 2 and 3, excluding first process startup.

| Metric | Current V5 | Worker snapshot prototype |
|---|---:|---:|
| Main request call, warm mean | 583.9 ms | 2.0 ms |
| **Game command/input pause, warm mean** | **0.584 s** | **1.455 s** |
| Game command/input pause, warm samples | 0.579 / 0.588 s | 1.480 / 1.431 s |
| Game command/input pause, first call | 1.146 s | 2.194 s |
| Longest game-update callback gap, warm mean | 602.1 ms | 264.4 ms |
| File ready, warm mean | 3.936 s | 7.054 s |
| File size | 8.14 MiB | 8.14 MiB |
| Raw serialized payload | 241,146,062 B | 241,146,062 B |
| Transient private-memory increase, warm mean | 1.1 MiB | 229.6 MiB |

The input pause starts immediately before the native save request and ends when the input lease is released after final submission. It includes first-call compressor startup. The request-call metric alone excludes almost all subsequent work in the asynchronous arm and must not be described as the player-visible pause.

Callback gaps are intervals between `CvGame::update` entries, **not GPU frame/present times**. An attempted PresentMon capture was denied by OS ETW permissions; no privilege/security settings were changed. Both game windows were activated, but no GPU-frame conclusion is drawn. Idle game updates in the worker run arrived roughly every 250 ms, adding scheduling waits. The frozen input lease also blocks camera commands and normal paint messages.

This is a small sequential experiment without a pinned CPU frequency, not a calibrated compression-throughput benchmark. The compression-process time also varied (warm means 3.03 s versus 5.33 s). Consequently the file-ready difference must not be attributed entirely to the snapshot-thread change. The measured command-lock interval, extra buffer and remaining main-thread replay establish that a 2 ms request is not a 2 ms autosave interruption.

## Work performed and remaining limitations

On the main thread: finish value continuations, pre-save/Python callbacks, capture displayed popup values and the native InitCore header, acquire input ownership. On an in-process worker: serialize the game, maps, all 51 teams and all 51 players into a bounded privately owned byte buffer. On the main thread again: invoke the normal native save, replay the prepared root records into the existing shared-memory capture, submit to the separate compressor process, and release queued input after the update stack unwinds.

The worker copy averaged 811.2 ms; main-thread replay/submission averaged 160.6 ms. Update scheduling accounts for much of the remaining command wait. The body arena reserves 256 MiB and commits only the pages it uses. The separate compression process cannot directly traverse the game's C++ object graph. During snapshot preparation the live world must stay immutable; sharing RAM does not remove that requirement.

Fluid End Turns must finish its simulation worker, apply pending commands/messages and publish world/UI state before snapshot ownership transfers. Starting capture merely when the simulation callback reports completion is too early. This experiment tested an idle, finalized world; it does not certify the new snapshot worker for live Fluid transitions, multiplayer, overlapping requests, all failure/recovery paths or gameplay while copying.

Making the request faster is insufficient. A production solution would need a cheaper immutable snapshot boundary or a carefully isolated read-only preview while commands wait, together with a substantially smaller memory cost. The existing V5 main-thread capture plus background compression is the preferable current implementation.

## Validation and evidence

- All 241,146,062 serialized game-body bytes matched between control and worker except the four-byte GUI turn-slice field; the observed difference occupied one byte at offset 332. Native archive checksums passed.
- Deep before/after witnesses matched the established pre-port control: 382 cities, 14,630 units, all 13,824 plots, players, technologies, culture/revelation, turn and both RNG seeds.
- The worker-produced V5 file reloaded successfully with Use V5 format disabled; its deep world/RNG witness also matched.
- All 49 original user saves retained their paths, sizes and SHA-256 hashes. Only private copies were loaded. Private runtime overlays were restored after each test; the game was closed.
- The DLL retained all 1,315 baseline exports and added no runtime dependency. The x86 memory-stream fixture and Python 2.4 syntax checks passed.
- Earlier `threaded-01` (aborted during audit) and `threaded-02` (preparation callback lookup failure) are retained and excluded from successful measurements.

Raw evidence and private source/build inputs: `Build/PerformanceFinalThreadedSnapshot_2026-11-29`, particularly `measurements.json`, `full-body-comparison.json`, `prepared.json`, `build.json`, `control-01`, `threaded-03` and `threaded-reload-01`. This DLL contains benchmark hooks and must not be shipped. The separately validated production option DLL is documented in [PerformanceFinalV5Option.md](PerformanceFinalV5Option.md).
