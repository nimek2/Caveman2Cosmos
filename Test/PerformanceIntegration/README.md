# Turn option integration tests

Run from the repository root with Python 3 and a C++14 compiler. Switch numbers in this suite are the original diagnostic bit positions. See [Performance options](../../Docs/PerformanceOptions.md) for the nine player controls.

`controls.py` runs the General tab and entry points against a mock tab control. It checks the 512 player combinations, 8192 legacy profiles, mixed settings, button refresh and writes. The extended C++ test exercises the player and world switches for all 8192 input masks, three fallback paths and blocked modes. This checks configuration routing. Full synthetic rounds use the smaller matrices below.

```sh
python3 -B Test/PerformanceIntegration/controls.py
python3 -B Test/PerformanceIntegration/review.py . > matrix.csv
python Test/PerformanceIntegration/verify.py matrix.csv
```

## All thirteen options

After generating the seven-option baseline above, run the extended checks from the same checkout.

```sh
python3 -B Test/PerformanceIntegration/review.py . --all > full.csv
python3 -B Test/PerformanceIntegration/verify.py matrix.csv --all full.csv
```

The extended driver uses 17 settings in each of three scenarios. It runs with all switches off, the original seven, all thirteen (mask 8191), each switch omitted individually, and option 13 alone. Two more runs with all thirteen check a transient threat and autoplay. Each run lasts 120 rounds. The CSV contains the 51 regular runs. The two extra checks report to stderr. Leave C++ and Python assertions enabled.

* The verifier compares each original counter against the seven-option baseline with the same lower bits. C++ assertions also compare per-round plot states, RNG draws, unit event digests, research output and estimated turns.
* Options 8–11 share one small map, a dispatch roster and the production connectivity filters. The test changes ownership, war, a port and a tunnel across rounds. It checks worker candidates and nominations, defender assignments and ship pickups. With a filter disabled the fixture can forward more candidates to the simulated pathfinder.
* The plot fixture couples the map switches to option 12 and the woodland rules from option 13. A burnt forest is updated before plot turns. The reference replays the original growth rule with the same seed.
* The Python fixture checks the shared rule flags for options 2, 4, 5, 8 and 13, city callbacks, trade connection changes, message delivery in autoplay and the fallback after a handler change.

These are synthetic models linked in one executable. They use separate maps for the scheduler, orders and plot simulation, simplified path and mission results, and stand-ins for Python and the EXE. See the individual suites for callback comparisons with the Python source and detailed finder tests. In-game timing, AI outcomes, save compatibility and the Windows DLL still need a live game.

## Seven-option baseline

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

## Nine player controls

The grouped run reads the mapping in `Assets/Python/BUG/PerformanceOptions.py`. Each of the three scenarios starts with the all-off reference and exercises all 512 profiles for 120 rounds each. Run the following after creating `matrix.csv` as described above.

```sh
python3 -B Test/PerformanceIntegration/review.py . --groups > groups.csv
python3 -B Test/PerformanceIntegration/verify.py matrix.csv --groups groups.csv
```

The three scenario processes run concurrently. The verifier checks that each profile occurs exactly once per scenario and compares the original counters with the corresponding seven-switch reference. Assertions in the combined driver also check orders, map changes, research, messages and RNG traces. The separate `--all` run now includes 120 rounds of changing settings on the same synthetic world, with seven map cache resets. This exercises the transition between the world and player sampling points. It does not load a Civilization IV save.

The combined simulation uses test doubles for some subsystems, including support and staging. Run their dedicated suites separately. The property and reachability tests exercise code outside the combined driver.

## Reachable set lifetime diagnostics

```sh
python3 -B Test/ReachReuse/test.py --before 13ad9b2
python3 -B Test/ReachReuse/lifetime.py --before 13ad9b2
```

The first suite clears the local cache at the start of each comparison, preserving shared expansion traces. The second deliberately keeps local entries alive. Bits 0, 1 and 2 in its output select Smart Unit Processing, Smart Map Processing and Smart Pathfinding. Pass `--strict` to fail if the current revision exhibits either condition below.

Both `13ad9b2` and `77b5fb9` exhibit two issues across all eight masks in this fixture.

* After a tile is blocked and the geography and tactical versions advance, the original group still finds the tile. A different group on the same tile, a cold search and a search after an explicit clear all exclude it. The local cache lookup in `CvReachablePlotSet::Populate` can satisfy the request before shared trace validation runs.
* Holding a result while querying 16 other groups invokes the destructor of the first result's backing set. The test observes the destructor without reading the freed object. A later lookup through the original proxy could access invalid memory.

`CvUnitAI::AI_update` normally clears this cache before planning. The probes exercise changes or nested searches within a cache lifetime. They do not establish how often these sequences occur in a live game.
