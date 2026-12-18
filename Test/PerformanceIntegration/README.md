# Turn option integration tests

Run from the repository root with Python 3 and a C++14 compiler.

```sh
python Test/PerformanceIntegration/review.py . > matrix.csv
python Test/PerformanceIntegration/verify.py matrix.csv
```

The driver combines the seven C++ fixtures and extracts DLL methods using their test scripts. Run only in a trusted checkout. It uses the Sunlight player and city counts, synthetic events, and stand-ins for the engine, map, AI scoring, and movement. The seven bits are Limit Scene Redraw (1), Smart Turn Processing (2), Persistent AI Plans (4), Adaptive City Management (8), Adaptive Empire Management (16), Smart Unit Processing (32), and Smart Map Processing (64).

Each of 128 masks runs 120 rounds per scenario. There are 42 active slots and 340 ordinary AI cities in the test. Scenario 0 is quiet. Scenario 1 adds war, economic trouble, periodic research and worker interruptions. Scenario 2 delivers a technology with no new local options every round. The separate city tests cover available and unavailable unlocks. All masks must retain 40,800 legality and defense checks.

With the first five options enabled, these are the full review counts before and after the fixes relative to commit 89284114.

| Scenario | Citizen assignment | Production process | Worker demand |
| --- | ---: | ---: | ---: |
| Quiet | 3,720 → 3,720 | 4,040 → 4,040 | 3,080 → 3,080 |
| Mixed | 24,982 → 4,598 | 25,018 → 5,106 | 24,932 → 4,030 |
| Neutral discovery every round | 40,800 → 3,720 | 40,800 → 4,040 | 40,800 → 3,080 |

Additional checks exercise a single threat at round 41 for the second player and the manual and autoplay redraw gates. The threat must appear at round 41 with or without batching. All 5,040 batched economy entries retain the redraw limit with both options enabled. The gate releases when manual control returns.

The matrix uses four timer sweeps per round with a simulated interruption for each ordinary AI owner. It checks event digests and compares each mask against its counterpart with bit 32 flipped. Each round also changes units, sight, ownership and resources on a synthetic map, then checks the selected plot IDs against the all-off run. Flipping bit 64 must preserve the other control counts and reduce map candidates. For the extracted Sunlight visibility benchmark see [Smart Map Processing](../../Docs/SmartMapProcessing.md). The timer visit count excludes the initial group index scan. The timing runs include the cost of indexing.

For optional combined timings, pass the text export from `Test/PhasedTurns/sunlight.py` and a second output path.

```sh
python Test/PerformanceIntegration/review.py . sunlight.txt times.csv > matrix.csv
python Test/PerformanceIntegration/verify.py matrix.csv times.csv
```

All three timing cases use the mixed city fixture. Each case runs masks 0, 31, 63 and 127 in forward and reverse order, with five warm-up rounds removed from each 120-round run. Each mode has 230 measured rounds per case.

| Case | Timer sweeps | Event stride in groups | AI movement interruptions per owner | Added bookkeeping |
| --- | ---: | ---: | ---: | --- |
| 0 | 42 | 251 | 0 | None |
| 1 | 84 | 47 | 1 | Recurring network updates |
| 2 | 168 | 11 | 1 | Wide resource change |

The driver checks the bookkeeping and unit event digests against the baseline. The workloads use synthetic movement, simplified mission and combat outcomes and scripted event rates. They exclude most engine, pathfinding, combat and AI costs. Results describe this harness only. See [Smart Unit Processing](../../Docs/SmartUnitProcessing.md) for the histogram source and full-game checks.
