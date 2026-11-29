# performanceFinal: faster save loading without the automatic WB export

Ported the routeRev post-load WBQuickSave suppression and reader shortcuts to performanceFinal, after the separate V5-option commit `723527413`. The observed Sunlight load tail fell from **12.588 s to 1.795 s**, primarily by removing a roughly 10.56-second text WorldBuilder export. This change does not add XML/gameplay or change the save layout.

## Changes

- Loading arms a one-request suppression in `CvWBInterface`. Only the extensionless `Saves/WorldBuilder/WBQuickSave` request is skipped, returning the existing success code. Explicit exports, other names/directories and later implicit exports still call the original writer. New-game initialization resets the flag. Existing WB files are left in place.
- Only `CvMap`'s freshly constructed plot array skips the identical second `CvPlot::reset`. Ordinary/existing-object `read` callers retain their reset. The original public overload is preserved.
- Read the saved promotion IDs, remap/sort/deduplicate them, and use a bounded per-player XML eligibility plan. Preserve the old priority/removeAfterSet/equipment/status/affliction behavior, including its existing semantics. Direct unit reads obtain their own scope; nothing is cached across load sessions.
- The six zero-default player table groups were already ported with V5. Their writer/layout is unchanged. V4 loading and the opt-in V5 writer policy are retained.

The donor changes are routeRev `dd18cb280` and the relevant plot/promotion parts of `1b8aae0b4`. No routeRev gameplay, road/resource extensions or recalculation versioning were ported.

## Actual game measurements

The V4 comparison used two fresh processes per arm in order control/after/control/after, with byte-identical copies of the established original C2C/performanceFinal Sunlight T3622 save: SHA-256 `0e452d94b1bf191f47b3ab323a14bb06af84c37e46dbff68f540a366a57d9e1c`. Matching performanceFinal assets, 1280x800 window, 40x26 viewport, paging on. No turns, orders or modifier recalculation. Both game windows were activated for each V4 pair. No routeRev game was launched.

| Metric | Before | After | Reduction |
|---|---:|---:|---:|
| Automatic WB callback, V4 input mean | 10.55695 s | 0.00056 s | 10.55638 s |
| HUD creation to first game update, V4 mean | 12.58824 s | 1.79470 s | 10.79354 s (85.7%) |
| Process start to first game update, V4 mean | 85.53504 s | 74.16073 s | 11.37430 s |
| HUD creation to first game update, V5 pair | 12.82185 s | 2.19257 s | 10.62928 s |
| Process start to first game update, V5 pair | 35.92976 s | 22.75462 s | 13.17514 s |

V4 raw tail samples: before 12.56862 / 12.60786 s, after 1.79042 / 1.79899 s. WB before 10.53102 / 10.58287 s, after 0.000542 / 0.000587 s. Each candidate logged exactly one skipped request and preserved the preceding private WB file's bytes, hash and write timestamp.

The V5 pair used byte-identical copies of `PerformanceFinalV5Option_2026-11-29/toggle-03/V5-autosave.CivBeyondSwordSave`, SHA-256 `ec89fe47065218d0f35961a9b709d545b802f05f7386417d76aeff5e15e4aba4`. Its provenance is a no-turn, no-recalculation conversion of the same original Sunlight with the preceding production V5 DLL, with previously verified world/RNG equality. The V5 pair is separate from the V4 means: the different input formats must not be mixed to estimate this patch's gain. The V5 test windows were allowed to run normally; foreground capture found that the short candidate run had already completed.

These are small samples without a locked CPU clock. Most clearly demonstrated savings come from the omitted WB callback. Plot/promotion restoration is included in the combined candidate, but its individual contribution was not isolated. Process-start timings include XML/startup and are not an in-session Load Game click benchmark. HUD-to-update means completion of interface creation to the first ordinary game-update event; it is not a timestamped visible-frame or click-response test.

QPC-based Python `time.clock` deltas are used for lifecycle intervals. The legacy engine changes FPU precision after graphics initialization, quantizing epoch-sized Python 2.4 `time.time` values; those later epoch values are not used. Process-start totals are anchored to the newly created app-init log's NTFS birth time plus QPC deltas, with small file-creation/startup uncertainty.

## Correctness and regression checks

- All six game runs produced byte-identical deep witnesses matching the pre-port control: 382 cities, 14,630 units, 13,824 plots, players, technologies, resources, building presence/activity, food, production, yields/commerce, promotions, culture/revelation, turn and both RNG states. Witness SHA-256 `0d2ffe14abba239f7fde2f0a8be1ca1c0dcd82745f75029e15701109ba7350e6`.
- After loading the same V5 input, both production DLLs wrote a private normal save. All **241,148,016 game-body bytes** matched except the four-byte GUI turn-slice counter at offset 332 (5956775 versus 5956776). InitCore and Python-state bytes matched exactly. Both native files were 21,229,777 bytes. This compares like-for-like reload/re-save behavior; a direct comparison with the untouched input also includes the game's ordinary newly appended replay entry.
- `Test/SaveDefaultsRegression.py` executes the actual old/new promotion readers and player table blocks with the shared Clang native runner: zero/negative/mixed tables, XML remaps, invalid masks, 900 unit cases in each affliction configuration, priorities/removal rules and nested/per-player cache lifetime. The fresh-plot shortcut retains one explicit owner and ordinary-object reset.
- `Test/WBQuickSaveLoadRegression24.py` runs the actual entrypoint and lifecycle bodies on Python 2.4: one-shot behavior, path normalization, new/load transitions, manual exports and original success/error/exception behavior.
- The DLL retained all 1,315 baseline exports, x86/LAA and existing runtime imports. All 49 original user save paths, sizes and SHA-256 hashes matched after every run. Private runtime overlays were restored and all test game processes closed. Test outputs were retained.

## Build and retained evidence

Before DLL `cc901e8fe9f1a092e2e5a7ee598e56ae61ef6e5a039d7d601cb47f3079460163`; after DLL `1dbcd3e2ba75df970d77e4843801ea1217ff92e0d2d3a1086f0d45b77df46f4f`. Clang 23.1.6 x86 legacy VC7.1 ABI, existing Full LTO/PGO profiles and compiler adaptations. Rebuilt the four affected unity units and relinked all LTO inputs. Normal saving enabled; no private DLL benchmark hooks. Matching PDB and exact compiler source hashes retained.

Source tree `49e6bac3b6d94a98305682ff1ae7b2fda2033670`; Assets tree `da41bce9b06cb9a3e1522f58d14a492e3d7b0771`. Raw evidence, source delta, build inputs and restore manifests are in `Build/PerformanceFinalLoad_2026-11-29`, including all six run folders, `results.json`, `roundtrip-comparison.json`, `python24-results.txt`, `dll-check.json`, `prepared.json` and the production DLL/PDB. The compiled fixtures are retained under the worktree's `Build/NativeAIRegression`. Summary data is committed in [PerformanceFinalLoadOptimization.json](PerformanceFinalLoadOptimization.json).
