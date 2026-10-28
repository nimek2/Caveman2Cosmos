# C2C performance DLL: 54% shorter turns — 38.0 seconds saved per turn

Same Atomic-era save. Same XML. Much less waiting for the next turn.

| Version | Average full turn |
| --- | ---: |
| Master | 69.74 s |
| Performance | **31.77 s** |

That's **37.97 seconds less waiting per turn (54.4%)**, or about **2.20× the turn-processing speed** on this test save: 73 cities and 3,863 units across the map.

**What was optimized**

- **Pathfinding:** reuse land heuristics and group movement limits within a search.
- **Reachable tiles:** faster membership checks and reusable search frontiers.
- **Workers:** reject poor or invalid jobs before expensive route searches.
- **City defenders:** prune hopeless reinforcement searches and check nearby forts first.
- **Crime/disease units:** narrow the cities needing help and reuse validated paths, including promotion and BuildUp effects.
- **AI contracts:** filter eligible units earlier and reuse hypothetical bid paths.
- **Danger checks:** stop boolean searches at the first threat; remove expensive diagnostic formatting from normal Release builds.
- **City resource effects:** faster disabled-building lookups and skip effects with no contribution.

**What was fixed**

- Fixed a worker fallback checking the previous failed destination instead of the current candidate.
- Corrected the reversed safe-range cache update condition.
- Separated boolean safety answers from numeric danger scores; confined safety reuse to a single read-only search.
- Fixed an incomplete reachability cache key that omitted the border-distance limit.
- Property-control decisions now account for active promotions and BuildUp effects, including effects lost when moving.

**How it was measured:** two fresh 12-round in-game benchmark runs, full DLL recalculation before play, identical light logging and compiler settings. Startup, warmup and shutdown-boundary intervals were excluded; the table covers the same nine complete turn intervals (744–752). Same save, starting random seeds, PC and game assets. AI decisions can diverge, so this is an end-to-end gameplay comparison, not a promise of identical moves or the same gain on every save.

The attached ZIP contains a normal playable Release DLL, installation instructions, detailed results and a source patch. Saves and autosaves are enabled. It targets C2C master `cdfe6d817`; XML and the economy rules are unchanged. Back up your existing DLL and accept the DLL recalculation prompt when loading a save.
