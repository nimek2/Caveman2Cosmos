# Turn option integration tests

Run from the repository root with Python 3 and a C++14 compiler.

```sh
python Test/PerformanceIntegration/review.py . > matrix.csv
python Test/PerformanceIntegration/verify.py matrix.csv
```

The driver combines the five existing C++ fixtures and extracts DLL methods using their test scripts. Run only in a trusted checkout. It uses the Sunlight player and city counts, synthetic events, and stand-ins for the engine, map, AI scoring, and movement. The five bits are Limit Scene Redraw (1), Smart Turn Processing (2), Persistent AI Plans (4), Adaptive City Management (8), and Adaptive Empire Management (16).

Each mask runs 120 rounds per scenario. There are 42 active slots and 340 ordinary AI cities in the test. Scenario 0 is quiet. Scenario 1 adds war, economic trouble, periodic research and worker interruptions. Scenario 2 delivers a technology with no new local options every round. The separate city tests cover available and unavailable unlocks. All masks must retain 40,800 legality and defense checks.

With all five options enabled, these are the full review counts before and after the fixes relative to commit 89284114.

| Scenario | Citizen assignment | Production process | Worker demand |
| --- | ---: | ---: | ---: |
| Quiet | 3,720 → 3,720 | 4,040 → 4,040 | 3,080 → 3,080 |
| Mixed | 24,982 → 4,598 | 25,018 → 5,106 | 24,932 → 4,030 |
| Neutral discovery every round | 40,800 → 3,720 | 40,800 → 4,040 | 40,800 → 3,080 |

Additional checks exercise a single threat at round 41 for the second player and the manual and autoplay redraw gates. The threat must appear at round 41 with or without batching. All 5,040 batched economy entries retain the redraw limit with both options enabled. The gate releases when manual control returns.

For optional bookkeeping timings, pass the text export from `Test/PhasedTurns/sunlight.py` and a second output path.

```sh
python Test/PerformanceIntegration/review.py . sunlight.txt times.csv > matrix.csv
python Test/PerformanceIntegration/verify.py matrix.csv times.csv
```

The timing cases run the mixed fixture with no added bookkeeping, recurring network updates, or a wide resource change. They check the resulting bookkeeping digest against the baseline. These microbenchmarks exclude most engine and AI costs. Measure complete turn times in the Windows game separately.
