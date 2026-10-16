# Fresh master vs performance comparison — 2026-10-16

Master source: `cdfe6d817a1aaa1ddd40a87130bd740dd7ee9312`
Performance/normal Release source: `d297a799df3c201553ade1cc05bc9671bf43f3ae`

| Round | Master (s) | Performance (s) | Saved (s) |
| --- | ---: | ---: | ---: |
| 744 | 49.876 | 26.560 | 23.315 |
| 745 | 75.061 | 28.299 | 46.762 |
| 746 | 50.328 | 26.767 | 23.562 |
| 747 | 70.433 | 24.791 | 45.641 |
| 748 | 83.524 | 30.328 | 53.195 |
| 749 | 65.175 | 36.663 | 28.511 |
| 750 | 65.340 | 33.055 | 32.285 |
| 751 | 85.382 | 41.744 | 43.638 |
| 752 | 82.556 | 37.704 | 44.852 |
| **Mean** | **69.742** | **31.768** | **37.974** |

Full-turn time reduction: **54.45%**; processing speed ratio: **2.195×**.

| Process memory (MiB) | Master average / peak | Performance average / peak |
| --- | ---: | ---: |
| Private bytes | 1387.27 / 1481.08 | 1388.96 / 1504.44 |
| Working set | 1428.94 / 1536.21 | 1433.21 / 1563.75 |

## Protocol and limits

- One fresh master run and one fresh performance run, serially, 12 rounds each. No compilation during gameplay.
- Full DLL recalculation verified before timing. Same save, starting seeds and XML/Python assets.
- Nine common complete intervals 744–752; partial/warmup/end intervals excluded.
- Whole turns measured externally at BeginGameTurn; no sum of nested sampled timers.
- Both diagnostic builds use the same lightweight, floating-point-state-preserving observer.
- The download is a separate uninstrumented normal Release build of the identical performance source revision. No no-save hooks, benchmark events or automatic play are included.
- AI trajectories can differ. These are full-game results on one save, not an isolated function benchmark or a guarantee for all hardware/saves.
- Input save SHA256: `0744E0047E5D7DB0493DBFAA3058F2EC78F9D32160B24C3AA1991E4AFE887226`.
- Original input save unchanged; installed mod/INI files restored; original save inventories and hashes verified unchanged.
- Playable DLL SHA256: `79e99ef76332a6b43b4f1760d8ed40561850b76f74882d04c15205e7da63ebfa`.

## Optimizations

- **Pathfinding:** reuse land heuristics and group movement limits within a search.
- **Reachable tiles:** faster membership checks and reusable search frontiers.
- **Workers:** reject poor or invalid jobs before expensive route searches.
- **City defenders:** prune hopeless reinforcement searches and check nearby forts first.
- **Crime/disease units:** narrow the cities needing help and reuse validated paths, including promotion and BuildUp effects.
- **AI contracts:** filter eligible units earlier and reuse hypothetical bid paths.
- **Danger checks:** stop boolean searches at the first threat; remove expensive diagnostic formatting from normal Release builds.
- **City resource effects:** faster disabled-building lookups and skip effects with no contribution.

## Correctness fixes

- Fixed a worker fallback checking the previous failed destination instead of the current candidate.
- Corrected the reversed safe-range cache update condition.
- Separated boolean safety answers from numeric danger scores; confined safety reuse to a single read-only search.
- Fixed an incomplete reachability cache key that omitted the border-distance limit.
- Property-control decisions now account for active promotions and BuildUp effects, including effects lost when moving.

## Test machine

12th Gen Intel(R) Core(TM) i7-12700H; Microsoft Windows 11 Home.
