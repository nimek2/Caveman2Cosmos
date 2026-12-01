# Native Tech Diffusion

Tech Diffusion keeps the existing research and welfare rules. Only the normal
`CvGameUtils.calculateScore(False, False)` calculation used by welfare is native.
The general Python scoring callback, including final/victory scoring, is retained.

`Sources/TechDiffusion.h` reproduces Python 2.4's x86 float operators, including
x87 precision and per-operation double stores, and truncates the total once.
`CvGameUtils.__init__` registers its exact cached free fraction, score factors,
and arithmetic context once through `initializeTechDiffusionScore`. This avoids
recomputing Python's already-rounded settings with SSE arithmetic. Native score
evaluation restores the caller's x87 control word, including on a Fluid worker.
Older Python assets retain the original scoring callback as a safe fallback.
It preserves the integer divisions used to share
population and land with vassals, the original float score-ratio calculation,
contact weighting, rarity thresholds, welfare rounding, human exemption, and the
shared +100% cap with Win for Losing.

The shared score table compares all live input values before reuse: player
components/alive/team, team membership/alive/vassal relationships, score maxima,
factors, cached free fraction, x87 control word, and estimated end turn. Per-player/per-tech modifier
entries compare their complete numeric dependencies. Keys compare actual values,
not hashes or turn numbers, so mutations within a turn and loading another save
cannot silently retain stale results. Validation still reads current inputs;
expensive score computation and modifier math run only on a miss. Cache entries
are process-local and never enter saved games. Simulation/UI ownership follows
the existing single-writer and Fluid barriers.

Trade connectivity is collected in one player pass rather than scanning all
player slots separately for every contributing team. Repeated unconditional
`C2C.log` diffusion/welfare messages are removed from this hot read-only query.

Run `Test/TechDiffusionTest.py` with Python 3 and the retained Clang 23/Python 2.4
dependencies. The test compiles the production helpers and compares them with
the original modifier in `Test/TechDiffusionReference.inl`, the actual population
and land accessors, and the original Python scoring method in an embedded Python
2.4 interpreter in PC24, PC53, and PC64 modes. It exercises score rounding, cache reuse, every score-key field,
22 classes of same-turn mutations, NPCs, vassals, options, and overflow-related
modifier queries. The fixture enables undefined-behavior traps.

Local DLL, original/native shadow verification, compatible Sunlight save
provenance, raw state/RNG/event snapshots, timings and restoration evidence live
under `Build/TechDiffusionNative_2026-12-01` in the shared main workspace.

## Validation and measurement, 2026-12-01

The internal fixture passed 300,000 numeric score cases across PC24/PC53/PC64
and 240,000 original/native modifier comparisons, including cache-key mutation,
caller control-word restoration and the older-assets fallback. An initial
SSE-only translation failed the reduced-precision fixture and was rejected.
The final in-game shadow run passed 12,801 score comparisons and 3,423 modifier
comparisons over six turns; verification is disabled in timed runs.

The compatible original C2C/performanceFinal Sunlight T3622 save has SHA-256
`0e452d94b1bf191f47b3ab323a14bb06af84c37e46dbff68f540a366a57d9e1c`.
The comparison uses one Clang 23.1.6 x86 legacy-ABI Full LTO/PGO diagnostic DLL,
selecting the original or native path at startup. Both arms use ordinary Fluid,
the existing text/score batching optimizations, identical assets and settings,
12 turns with two warmups, and full modifier recalculation before timing.

| Ordinary Fluid, mean per measured turn | Original | Native/cache |
| --- | ---: | ---: |
| Tech Diffusion wall time | 230.47 ms | 54.49 ms |
| Python score callbacks within diffusion | 23,343.6 | 0 |
| End Turn to full control | 22.002 s | 19.302 s |

Tech Diffusion took 76.36% less wall time (4.23x). Score-table hits were 93.34%;
modifier hits were 88.22%. All 13 state/RNG boundaries, 39 detailed
city/unit/world/decision/diplomacy snapshots, and complete city/combat event
streams matched byte-for-byte. The source save and installation were restored.

The whole-turn difference is observational: the control contains an early
37.46-second outlier, and load-weighted effective CPU frequency was 3.336 GHz
versus 3.607 GHz. Do not attribute the whole 12.27% difference to this change.
The directly measured diffusion saving is approximately 0.176 seconds per turn.
Raw clocks, per-turn values, hashes and comparison results are in `summary.json`
and the `fluid-*-fp-01` directories under the experiment root.

With Fluid and the world worker both disabled, six turns per arm (two warmups)
matched at all seven boundaries, 21 detailed snapshots, and all events. Whole
turn time was 19.316 s original versus 20.866 s native (+8.02%); this short
serial measurement does not demonstrate an overall turn-time improvement.
Effective sampled CPU frequencies were 3.542 versus 3.619 GHz. No separate
diffusion timer was published on the synchronous path. Retain this result
alongside the Fluid module improvement rather than claiming a universal gain.
