# Multiple Improvements performance verification - 2026-10-15

Compared the shared production implementation with commit `9f506eb3b`, using
the existing isolated engine/XML substitutes and VC71 `/O2 /Ob0`. Seven
alternating before/after samples were collected with no game or full DLL build
running. These are function microbenchmarks, not whole-turn speed percentages.

| Workload, current 23 tagged types | Before median, ms | After median, ms | Change |
| --- | ---: | ---: | ---: |
| 10 million empty-layer reads | 438 | 10 | -97.72% |
| 10 million highest registered bit reads | 516 | 97 | -81.20% |
| 10 million same-family replacement queries | 1772 | 872 | -50.79% |
| 200 thousand upgrade graph queries | 360 | 9 | -97.50% |

The 64-type/bit-63 stress variant also preserved every result; medians were
1183 to 10, 1259 to 88, 3325 to 931 and 767 to 9 ms respectively. Small values
are subject to millisecond timer granularity. Full samples and checksums are in
`MultipleImprovementsPerf_2026-10-15.json`.

Changes: empty-mask fast exit, bounded bit decoding, one decoded read per
replacement query, and lazy per-source upgrade-reachability masks. The upgrade
cache preserves reverse pillage edges, alternate upgrades, cycles and paths
through untagged improvements. XML registration invalidates it. It uses at most
64 global 64-bit rows plus bookkeeping and adds no per-plot fields, serialized
data or persistent gameplay state. The one-slot limit and 64-bit mask remain.

Reproduce with:

```
python Test/MultipleImprovementsPerf.py --baseline-ref 9f506eb3b --type-count 23
python Test/MultipleImprovementsPerf.py --baseline-ref 9f506eb3b --type-count 64
```

For a worktree using shared dependencies, add `--dependency-root` pointing to
the parent repository's `Build/deps`. Production-function tests also cover
cache invalidation on registration, untagged intermediates, cyclic XML, bit 63,
fog memory, the legacy save width and enum remapping. The same optimized source
and cache tests are present on both branches.
