# Smart Map Processing

The sixth checkbox also controls [plot processing](SmartPlotProcessing.md) and is under **BUG Options → General → Misc**, immediately below Smart Unit Processing. It defaults to off. It takes effect at the next round boundary in single-player games on Earth. Multiplayer, simultaneous turns, World Builder and advanced start are excluded. Install matching Assets and rebuild the DLL cleanly, since the in-memory plot cache layout changes. No new save fields are required.

## Selection and invalidation

The map option works with either setting of Smart Unit Processing. The two options share a single occupancy index and per-player threat histories. The iterator finds the next set bit in increasing plot order. Indexes are built on demand, updated through plot changes and discarded across map resets and mode transitions. Each consumer still applies its ordinary gameplay checks.

| Use | Candidate fields |
| --- | --- |
| Activation and AI unit composition | Occupied tiles intersected with current team visibility |
| Stolen sight | Visible tiles of the source team |
| Settlement scores and shortlist | Revealed tiles, with the full scan retained for initial placement |
| Resource guards and technology changes | Player or team territory intersected with resource tiles |
| Worker improvements | Owned tiles, including tiles with features and no resource |
| Stolen city radius | Another player's territory intersected with the evaluating player's city radius |

Current visibility includes normal and stolen sight. Discovery is tracked separately. Overlapping sources still update their original counters, and a visibility bit changes only when the combined state flips. Seeing a tile does not imply every unit on it can be detected. The original detector and intensity callbacks run in their existing order. For multiple detection channels and a ground sight radius of at most 16, one geometric result per offset is reused for that call. Larger radii retain the original calculation.

Changes in the active player invalidate tactical and path entries by generation. On the first path write, both stale slots are discarded. A safe radius is recorded only when the scanned neighborhood is empty of units and foreign territory. The yes/no query still checks remembered danger and border warnings. A defending unit can make numeric danger negative, so its presence disqualifies a safe radius. Unit movement, sight changes, ownership and war transitions invalidate tactical results. The legacy full invalidation remains available with this option off.

## Reproduction

Run from the checkout root with Python 3 and g++ or another C++14 compiler. The optional export uses the original local Sunlight88 save from post 28. It checks the save digest and never uploads it.

```sh
python Test/SmartMapProcessing/test.py
python Test/TurnIndexes/test.py
python Test/SmartMapProcessing/layout.py Test.CivBeyondSwordSave map-sun.bin
python Test/SmartMapProcessing/test.py map-sun.bin
```

The following measurements use Linux x86-64, g++ -O2 and 120 timed passes after index warm-up. Each pass selects visible occupied tiles for 42 teams from the saved visibility counters and unit coordinates on 13,824 tiles. The timing covers candidate iteration, filtering and an order-sensitive checksum. It excludes initial construction, updates during play, combat evaluation and the rest of the game turn.

| Unit option | Map option | Candidates | Median ms | P95 ms |
| --- | --- | ---: | ---: | ---: |
| Off | Off | 580,608 | 2.7099 | 4.2365 |
| On | Off | 121,842 | 0.9549 | 1.5053 |
| Off | On | 10,070 | 0.1156 | 0.2445 |
| On | On | 10,070 | 0.1162 | 0.2799 |

All four modes returned identical ordered results per team. The separate regression tests include 120,000 synthetic map changes, both path slots after invalidation, a six-channel sight update with 25 geometry checks instead of 150, and 6,967,296 tactical grid comparisons per optimized mode. The integration suite runs 128 masks over three synthetic scenarios. These tests use stand-ins for engine objects.

For a Windows comparison, hold the other six settings, renderer, CPU frequency and save fixed. Start separate runs with different C2C_TURN_TIMINGS files, since that log's mode column records only Smart Turn Processing. Check median and P95 over 120 complete rounds after activation. Check a save reload, a border transfer, loss of shared vision, hidden units, the first settler, combat and a switch back to the human.

## Local danger and additional consumers

An 8 by 8 sector records changes affecting queries centered there, with an extra layer per team for sight. Changes propagate across wrapped edges, including partial sectors. Queries up to radius four use this local generation. Larger numeric queries use the latest change anywhere. Global events still invalidate all sectors. Empty-area hints are limited to radius four.

Fort guards, irrigation and roads visit owned tiles. Resource connections visit owned bonuses and sea workers can also consider neutral resource plots, still checking discovery. Descending scans retain their order. An empty sea resource search skips redundant lower thresholds. A failed mission still permits retries. Local hostile-unit counts use the occupied and visible intersection. Tests compare both traversal directions, shared visibility and wrapped sector invalidation.
