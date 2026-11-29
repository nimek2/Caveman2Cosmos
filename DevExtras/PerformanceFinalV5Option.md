# Opt-in V5 writes and legacy V4 compatibility

`BUG General / AutoSave / Use V5 format` is disabled by default. It is a writer preference, read afresh for each save:

| Use V5 format | New manual / quick saves | Native autosaves | Eight-turn Continuous Saves | Existing V5 loading |
|---|---|---|---|---|
| Off (default) | Legacy V4 | Native V4 save path | Inactive | Available |
| On | Packed V5 | Shared-memory submission and background compression | Controlled by its separate checkbox | Available |

The save/load bridge stays installed so turning the option off does not prevent reading an existing V5 save. The save worker is not started while V5 writing is disabled. A live V4 → V5 → V4 toggle takes effect in the same game session. The setting lives in `AutoSave.ini`, key `Use V5 Format`.

## Legacy writer requirements

Changing only the InitCore version and layout flags is insufficient. Two older-reader contracts must also be preserved:

- V4 writes use the dense seven unit-combat modifier fields, not sparse combat records under a V4 header.
- V4 plot records always contain the complete visibility array. The new representation may omit an allocated array when all counts are zero; the old DLL's visibility getter dereferences the array without a null check. The V4 writer therefore emits 51 zero entries instead of omitting it.

V5 retains its compact records and optional zero-visibility allocation. Its read path remains driven by the file's version/flags, independently of the checkbox. Separate recalculation versioning remains reverted.

## Validation, 2026-11-29

Clang 23.1.6 x86, VC7.1-compatible ABI, Full LTO + standard PGO/CS-PGO. Measured/tested DLL SHA-256: `cc901e8fe9f1a092e2e5a7ee598e56ae61ef6e5a039d7d601cb47f3079460163`.

The established original C2C/performanceFinal Sunlight T3622 input had SHA-256 `0e452d94b1bf191f47b3ab323a14bb06af84c37e46dbff68f540a366a57d9e1c`. Only private copies were used, only on performanceFinal; no routeRev save or DLL was launched. No turns, orders or modifier recalculation were performed.

- `toggle-03`: native V4 autosave with the option off, V5 background autosave after enabling it, and manual V4 save after disabling it again.
- `legacy-reload-02`: the resulting V4 file loaded successfully using the preceding V4 performanceFinal DLL, SHA-256 `3ff89d260bf0c9887b9c8b2f6f889644b333d296093ff9f807ec597be32c142c`.
- `v5-disabled-reload-01`: the new DLL loaded the resulting V5 autosave with Use V5 format disabled.
- Deep world snapshots matched the pre-port control before/after toggling and after both reloads: all players, 382 cities, 14,630 units, technologies and all 13,824 plots, including culture/revelation. Turn and both RNG states matched.
- The full V4 wire comparison also passed: all 431,419 InitCore bytes and all 5 Python-state bytes matched the old writer exactly. All 1,255,176,788 game-body bytes matched except the four-byte GUI turn-slice counter. This checks the complete saved payload, including members outside the visible-state witness.
- Nine native/worker regression suites passed, including actual writer-policy selection, live flags/table resets, the V4 visibility writer with the old mandatory-array getter, native codec, archive/worker/FIFO/publication/drain behavior, and safe Fluid publication ordering. Actual Python 2.4 controller checks passed with live option toggling, disabled-worker/native fallback behavior, and the retained V5 load bridge.
- All 1,315 baseline exports were retained, with no new game-DLL runtime imports. All 49 original user save files retained their paths, sizes and SHA-256 hashes. Private runtime files were restored after each game test.

The initial option candidate exposed and retained the two V4 compatibility failures described above; its failed/incomplete runs are excluded from successful validation. Raw evidence, fixtures, DLL/PDB and restored private runs are retained under `Build/PerformanceFinalV5Option_2026-11-29`, including `option-results.json`, `v4-wire-compatibility.json`, `internal-tests.json` and `python24-results.txt`.

## Snapshot-thread investigation

The inspected routeRev implementation also prepares/serializes snapshots on the engine thread. Only compression and publication run in the separate save process. Its `ContinuousSavesSixTurns.md` documents this explicitly. Fluid first joins the simulation task, applies pending commands/messages and publishes UI state, then captures the save. Merely finishing the simulation callback is earlier than the final safe boundary.

An additional private experiment under `Build/PerformanceFinalThreadedSnapshot_2026-11-29` investigates preparing the immutable body on an in-process worker while the main thread continues update callbacks. It is separate from this tested option change. During that copy, world writes must remain blocked; the separate compression process cannot safely traverse the live game's object graph. Main-thread request time alone must not be presented as the whole player-visible pause. Measure request time, the gap between game updates, world/input-lock duration, file-ready time and transient memory separately.

Completed measurement: the worker request returned in 2.0 ms, but game commands remained blocked for 1.455 s versus 0.584 s with the current V5 implementation, with about 230 MiB of extra private memory. The prototype is not promoted to production. See [PerformanceFinalSnapshotWorkerExperiment.md](PerformanceFinalSnapshotWorkerExperiment.md) for the English comparison table, full-body/reload validation and measurement limits.
