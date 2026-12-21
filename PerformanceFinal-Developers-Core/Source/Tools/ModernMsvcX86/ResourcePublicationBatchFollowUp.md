# Resource publication batch: return to this work

Status: **OPEN**. User decision, 2026-12-10: commit the corrected batch to
`performanceFinal` and return to its performance investigation later.

The batch covers only the already-deferred phase of one city's turn. Pending
resource effects are published before production; publication after production
and between cities keeps its original order. Deferred bonus reads reuse the
existing published cache instead of attempting a refresh that cannot execute.
Do not restore the batch around the entire player city-turn loop: that version
changed production (232 instead of 229 at T3632).

## Evidence collected before this port

The comparison base was `performanceFinal` at `174f3b90f`, with the corrected
implementation from `e873333d2`. These measurements do not benchmark subsequent
merges into `performanceFinal`.

- Clang 23 Full LTO + CS-PGO, the same Sunlight checkpoint and assets,
  Hide and Seek OFF; 24 turns, 2 warmup and 22 measured; background only.
- Fresh production-DLL comparison: 9.123 -> 9.145 seconds/turn. No demonstrated
  whole-turn speedup. All 25 state/RNG/city/unit boundaries matched.
- Diagnostic counter comparison also matched all 25 boundaries. Per turn:
  blocked refresh returns 72,840 -> 14.4 (-99.98%); cache validation reads
  45.12M -> 42.68M (-5.42%).
- Actual full observer publications: 735.14 -> 735.23; bonus slots compared:
  6,217,589 -> 6,217,835; cold resource payload rebuilds: 532.77 -> 532.77;
  corporation rebuilds: 39.23 -> 39.23. Full economy recomputation work was
  essentially unchanged. Connectivity node visits fell by about 0.62%.
- Instrumented publication time was 1.301 -> 0.819 seconds/turn, but the busiest
  core ran at approximately 3560 -> 3887 MHz. Counter overhead and changed code
  generation prevent treating this as a demonstrated production-DLL speedup.

## Follow-up

1. Investigate reducing actual publications, city/resource scans and cold
   payload rebuilds; extend existing caches before introducing another cache.
2. Keep counters in both diagnostic variants: getter calls, failed refresh
   attempts, full publications, city/resource visits, payload and connectivity
   rebuilds. Report counts per measured turn separately from elapsed time.
3. Report measured CPU time and clocks, including the busiest allowed core;
   distinguish instrumented results from production-DLL timing.
4. Preserve the production publication boundary and compare state, both RNG
   streams, cities and units at every turn boundary. Use a matching prefix if
   state diverges. Run game measurements in the background, without Computer Use.

Local evidence (generated files under `Build`, not included in Git):

- `Build/PerformanceFinalFixedBatchFreshAB_2026-12-10/comparison.json`
- `Build/PerformanceFinalEconomyCounters_2026-12-10/comparison.json`
- `Build/PerformanceFinalEconomyCounters_2026-12-10/counter-names.json`
- `Build/PerformanceFinalResourceBatchFixed_2026-12-10/internal-tests.json`
