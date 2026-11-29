# performanceFinal: V5 background autosaves

Ported the routeRev V5 packed serialization and background autosave pipeline to performanceFinal. The main thread serializes an immutable snapshot and submits it; a separate, below-normal-priority process compresses and atomically publishes it. The port preserves performanceFinal gameplay and its additional road/rail plot fields. Separate modifier-recalculation versioning remains reverted.

## Sunlight result, 2026-11-29

| Version | Main-thread time | File ready time | File size |
|---|---:|---:|---:|
| Before: native V4, mean of 3 | 18.775 s | 18.775 s | 36.48 MiB |
| After: V5 + background compression, mean of 3 | 0.914 s | 6.220 s | 8.14 MiB |
| Before: subsequent saves, mean of 2 | 18.750 s | 18.750 s | 36.48 MiB |
| After: subsequent saves, mean of 2 | 0.629 s | 5.558 s | 8.14 MiB |

Three saves of the same Sunlight T3622 state, without advancing turns, recalculating modifiers, or issuing orders. Both timing arms loaded byte-identical copies of the established original C2C/performanceFinal save. This is the production initial-autosave path (`CyGame.saveGame('')` / `AutoSave(true)`, where the argument means initial), rather than a separately timed end-of-turn run. The original V4 control was already measured and was not repeated.

The full main-thread pause fell by 95.13% across all three calls; final save size fell by 77.68%. Subsequent main-thread calls took 0.609337 and 0.648155 seconds. The first V5 call took 1.485895 seconds, including 0.718563 seconds starting the worker. These are observations from three calls, not a general latency guarantee or P95 estimate.

Main-thread time covers the complete production call, including serialization, submission and first-call startup. File-ready time starts at the same point and ends when the UI observer sees the worker's successful atomic publication; it includes polling delay. The separate worker's own job duration is listed below. The observer's deep-state snapshots and retained file copies are outside the main-thread timer.

| V5 trial | Main thread (s) | File ready (s) | Worker job (s) | File size (bytes) |
|---|---:|---:|---:|---:|
| 1 | 1.485895 | 7.542566 | 5.742376 | 8,539,754 |
| 2 | 0.609337 | 5.389565 | 4.453279 | 8,539,751 |
| 3 | 0.648155 | 5.727047 | 4.837390 | 8,539,741 |

Snapshot serialization plus request creation took 721.704, 598.789 and 626.003 ms. The capture-begin calls took less than 0.1 ms; capture-end handoff took 44.611, 9.953 and 21.790 ms. Thus the handoff itself is below 100 ms, but the complete Sunlight save service on the main thread is not. The worker received 241,146,062 raw bytes per snapshot. Game main thread ID was 39096; compression/publication ran in separate process 80496, thread 67328. There were no pending jobs before each timed call.

## Correctness and safety checks

- The old V4 save loads with the new DLL. A newly published V5 autosave also loads through the normal game entry point.
- Deep snapshots matched between the old DLL and new DLL, before and after three saves, and after V5 reload: 51 players, 382 cities, 14,630 units and all 13,824 Earth plots. Compared city population, food/food kept, production progress, all resource counts, building presence/activity, yields and commerce; unit identities/types/AI/positions/groups/moves/damage/experience/level/promotions; team technologies; plot terrain/features/resources/improvements/routes, ownership, all-player culture and all-team revelation.
- Turn remained 3622, map RNG 435088877, Soren RNG 3013103082. This validates the recorded fields at this save boundary, not a future-turn simulation comparison or every serialized member.
- All 49 original user save files retained identical paths, sizes and SHA-256 hashes. Test inputs were copied, outputs retained under Build, and the private game overlays were restored with hash checks.
- Seven internal suites passed: background autosave routing, safe Fluid publication, omitted default player tables, actual x86 codec including an 80 MiB capture, archive corruption/selection, continuous worker, and background autosave FIFO/publication/failure/retention/drain behavior.
- Actual Python 2.4 controller checks passed, including combined autosave/continuous capture, option and interval handling, multiplayer/native fallback and eight-turn archive selection.
- x86/LAA check passed: all 1,315 baseline exports retained, no new game-DLL runtime imports.

## Behavior and installation

Install the new game DLL and changed Assets together with the runtime assembled by `Tools/SharedSave/BuildContinuousSave.ps1`. Its `engine` files belong beside Civ4BeyondSword.exe, and `mod/Assets` belongs in the performanceFinal mod. Players need no separately installed Python or Zstd. The bundled x86 codec/Python bridge sources match the routeRev production runtime; no routeRev game DLL or gameplay assets were used.

Ordinary/manual/quick/native-autosave writes now use packed V5; legacy V4 reads remain supported. Older V4-only DLLs cannot read newly written V5 saves. Save compatibility remains branch-specific: this does not make routeRev saves compatible with performanceFinal. The port uses InitCore packed-layout capability bit 0x200 for omitted default player tables and retains the performanceFinal road/rail fields.

The additional eight-turn Continuous Saves option is enabled by default in BUG General. Disabling it disables those archives; background native autosaves still follow the native autosave interval. With Fluid End Turns, capture is deferred until the world worker has joined and its state/messages have been published. A 256 MiB transport slot and bounded FIFO apply backpressure; an unhandled or failed background request falls back to native autosave. The worker drains accepted jobs after the owning game exits, and numeric autosave pruning runs only after successful publication, excluding initial and manual saves.

## Reproducibility

- Source base: `4dd5dfba352e0a927f5971559801f6adab45a9d2`; candidate source tree: `51c32e082bb0a9b248339f78352d48a6e186fb8a`; candidate Assets tree: `97eeec4eb36577ca09c72fde4c8f1043e743b5ac`.
- New DLL SHA-256: `0fb9daa3ba8a7e91ef77ddea552da9c253a65175d7c7b5bfe8823226d6016db4`.
- Baseline DLL SHA-256: `3ff89d260bf0c9887b9c8b2f6f889644b333d296093ff9f807ec597be32c142c`; baseline binary source was 59029409c, whose Sources/Assets equal the pre-port performanceFinal runtime.
- Input save SHA-256: `0e452d94b1bf191f47b3ab323a14bb06af84c37e46dbff68f540a366a57d9e1c`. Provenance: established user-provided original C2C/performanceFinal Sunlight T3622; tested only on performanceFinal. No routeRev gameplay save was launched.
- Clang 23.1.6, x86 legacy VC7.1 STL/CRT ABI, Full LTO + standard PGO and CS-PGO; normal saving enabled, no benchmark build hooks. Matching DLL/PDB, compiler commands and source hashes retained under `Build/PerformanceFinalV5Autosave_2026-11-29`.
- The initial candidate failed during XML/art initialization because its private compiler staging omitted the previously verified CvUnitInfo c_str() lifetime adaptation. Restored the exact proven performanceFinal compiler adaptations for unchanged source files, rebuilt affected units and relinked. That startup and a launch rejected by the restricted process environment are excluded from all timing results.
- Raw timing events: `writer-03/events.txt`; baseline timing: `Build/SunlightAutosave_2026-11-29/results.json`; correctness snapshots: `baseline-witness-01`, `writer-03`, `reload-01`; checks and hashes: `results.json`, `internal-tests.json`, `python24-results.txt`, `dll-check.json`, `verified-compat-restoration.json`.

Private harness scripts `PrepareGame.py`, `Observer.py`, `RunGame.ps1`, `AnalyzeGame.py` and `WriteReport.py` are retained with the raw results under Build. No user save is part of the source commit or runtime package.
