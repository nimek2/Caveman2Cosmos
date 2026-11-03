Combat profile cache experiments, routeRev,2026-11-01

Decision: retain the refined mode3 cache.

Recommendation: retain refined mode3. The final observed whole-turn gain is modest on Snofru (1.27%;110.5ms/turn), while the largest-save gain (0.28%;40.8ms/turn) is within timing variation and is not a demonstrated material improvement. This is not a multi-second turn-time fix. The choice trades less than1MiB/2.42MiB of measured cache payload on the two saves, plus small allocator/registry overhead, for exact reusable values and a promising small Snofru improvement. Both final comparisons match all20 recorded summary/RNG states and all17 measured AI-scope call-count signatures. The four/sixteen-slot-only variants did not demonstrate a whole-turn benefit. No steady measured interval exceeded20s; no110s episode appeared in this limited sample.

Source base: 49663af4e0de854c4b7c73737110c49ac022d39b. Military DoctrinesON (routeRev always enabled); Stack PromotionsON; no fixture seeding. One shared export and build tree. No player saves were overwritten.

Each accepted run completed exactly20 native intervals. The initial partial interval and two warmups are excluded:17 steady intervals/run.4200MHz is a verified requested cap, not a fixed hardware clock. Raw measured sustained-load clocks are listed below. Times are actual elapsed game turn intervals, not extrapolated microbenchmark savings.

Initial experiments used one runtime-selectable DLL: mode0 original calculation through fallback; mode1 four bounded matchup slots; mode2 sixteen; mode3 sixteen plus membership bitmap and neutral strength. A profile is the full opponent subcombat set, not just the primary combat class. All candidate units retain the full original AI evaluation.

The refinement bypasses the class-builder helper on ready bitmap reads and decodes the diagnostic environment mode once per process. The intermediate largest-save pair showed only a small wall-time difference, so the final comparison compiles mode0/mode3 as constants and removes cache per-query counters/reference probes, allowing the same hot-path constant folding as an ordinary build. Allocation telemetry and the shared AI/turn diagnostics remain. The normal production default is mode3; fixed-mode overrides only apply to diagnostic builds.

Final comparison (production cache hot path; no per-query cache probes)

| Save | Cache | Mean s | Median s | Max s | Loaded median MHz | Cache payload MiB | Private peak MiB |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
|snofru|OFF|8.718666|8.626686|11.013535|4146.5|0.000|1540.1|
|snofru|ON|8.608131|8.464767|10.662491|4107.9|0.934|1570.7|
|biggest|OFF|14.827289|13.969940|18.358047|4141.1|0.000|1595.3|
|biggest|ON|14.786478|14.728622|18.481628|4103.8|2.419|1638.8|

snofru: observed saving +110.535ms/turn (+1.268%). Matching summary/RNG snapshots20/20; first mismatchNone. Matching summary+AI-scope-call-count turns17; their mean paired saving110.53535294117619 ms.

biggest: observed saving +40.811ms/turn (+0.275%). Matching summary/RNG snapshots20/20; first mismatchNone. Matching summary+AI-scope-call-count turns17; their mean paired saving40.811294117646966 ms.

Payload telemetry includes the per-unit cache object and vector capacities. It excludes allocator overhead, the bounded shared signature registry and the small new CvUnit pointer/guard fields. Private peak includes the entire process and is not an isolated cache-memory estimate. Final timing runs verify cache allocation and compiled mode instead of claiming probe counts/hit rates that were compiled out.

Earlier diagnostic variants

| Revision | Save | Mode | Mean s | Max s | Payload MiB | Profile hit% | Reference comparisons |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
|refined|biggest|0|14.803261|18.609253|0.000|0.00|0|
|refined|biggest|3|14.764928|18.655670|2.419|85.78|5510719|
|initial|biggest|0|14.948078|18.748245|0.000|0.00|0|
|initial|snofru|0|8.869455|11.637299|0.000|0.00|0|
|initial|biggest|1|15.117092|18.859360|0.709|75.51|5175|
|initial|snofru|1|8.953878|11.039932|0.290|82.16|5245|
|initial|biggest|2|15.259765|19.015076|1.305|86.78|5106|
|initial|snofru|2|8.881443|10.833710|0.543|90.01|5245|
|initial|biggest|3|15.065598|18.910187|2.419|85.78|5510718|
|initial|snofru|3|8.915794|11.287018|0.934|92.05|1339902|

Interpret each revision against its own control. The initial/intermediate instrumentation differs from final timing; differences across revisions cannot all be attributed to cache. Clock variation and a single17-steady-turn run per configuration limit confidence in small differences. A matching summary/census does not prove every unit position or AI decision identical. Divergent trajectories reduce causal attribution; sampled scalar checks and native reference fixtures establish a separate correctness result.

State comparison and spikes

| Run | Matching summaries | First summary mismatch | Census equal | Relative spikes (>1.5x median) | Turns >20s |
| --- | ---: | ---: | --- | --- | --- |
|profile-fast-m0-biggest-20-01|20/20|None|True|{}|{}|
|profile-fast-m3-biggest-20-01|20/20|None|False|{}|{}|
|profile-fixed-m0-biggest-20-01|20/20|None|True|{}|{}|
|profile-fixed-m0-snofru-20-01|20/20|None|True|{}|{}|
|profile-fixed-m3-biggest-20-01|20/20|None|True|{}|{}|
|profile-fixed-m3-snofru-20-01|20/20|None|True|{}|{}|
|profile-m0-biggest-20-03|20/20|None|True|{}|{}|
|profile-m0-snofru-20-03|20/20|None|True|{}|{}|
|profile-m1-biggest-20-03|20/20|None|True|{}|{}|
|profile-m1-snofru-20-03|20/20|None|True|{}|{}|
|profile-m2-biggest-20-03|16/20|2029|False|{}|{}|
|profile-m2-snofru-20-03|20/20|None|True|{}|{}|
|profile-m3-biggest-20-03|20/20|None|True|{}|{}|
|profile-m3-snofru-20-03|20/20|None|True|{}|{}|

Correctness: the final VC71 fixture compiles the actual cached methods, original unitCombatModifier/getExtraUnitCombatModifier and actual sparse-map lookup/UnitCombatKeyedInfo.450000 matchup/membership cases and100000 neutral-cache cases passed: modifier/class mutations, all subcombats, commanders/commodores, dynamic Stack Promotions, noncombat transitions/leaders, signature collisions/cap fallback, suspension and destruction/recreation. Actual invalidation hooks, load cleanup before possible kill(false), and absence from serialization are source-checked. The synthetic repeated-hot-profile microbench is screening evidence only.

Steady in-game cache/reference comparisons: 12382110, mismatches0. Final timing probes are compiled out; their absence is explicitly validated. Existing independent strength/modifier/stock/duplicate-phase audits still pass in every accepted run. Cache data is transient, lazily allocated, bounded and cleared on reset/copy assignment/load/destruction; mutations invalidate only affected state. No new per-turn unit scan. Stack bonuses/leader selection remain live; terrain, city/fort effects, HP and combat context retain their original calculations. The legacy strength LRU is checked first, preserving its existing behavior.

Two early harness runs are excluded in excluded-runs.json: one polling overrun and one correctly stopped native run with an old launcher awaiting another Python boundary. The corrected native barrier flushes all logs, records PROFILE_STOP after interval20, and sleeps until the launcher ends its own process. No extra gameplay interval can complete. The original final-ledger-at-next-boundary requirement is replaced by the native stop marker; the initial ledger and stock audits remain. The intermediate runtime-mode suite was intentionally stopped after the largest-save pair before switching to final fixed-mode timing.

Safety and reproducibility: every accepted run validated input-save hashes, player-save inventory, installation/INI restoration, power restoration and4200MHz cap readback. Normal shared Release DLL/PDB hashes remained unchanged. Shared source/asset manifests, exact diagnostic overlays/deltas, DLL/PDB pairs, flags, raw logs and clock/memory samples are retained under Build/CombatProfileCache_4200MHz_2026-11-01. Exact archive reconstruction is recorded in overlay-chain.json.

AI scope timings (inclusive/nested; do not add them together)

| Save | Scope | OFF ms/turn | ON ms/turn | Observed saved ms |
| --- | --- | ---: | ---: | ---: |
|snofru|GROUP_UPDATE|3096.299|3080.963|+15.336|
|snofru|ATTACK_CHOICE|75.664|69.369|+6.295|
|snofru|PATH|1888.598|1909.117|-20.519|
|snofru|CITY_PRODUCTION|469.524|469.948|-0.424|
|snofru|CITY_CITIZENS|499.723|551.582|-51.859|
|biggest|GROUP_UPDATE|6228.769|6142.913|+85.856|
|biggest|ATTACK_CHOICE|66.473|62.486|+3.987|
|biggest|PATH|1962.106|1983.357|-21.250|
|biggest|CITY_PRODUCTION|858.916|866.431|-7.516|
|biggest|CITY_CITIZENS|424.043|452.065|-28.022|
