# Adaptive City Management

Enable **BUG Options → General → Misc → Adaptive AI Management** to enable both the city and empire schedules. It starts at the next round boundary and defaults to off. The option works independently of Smart Turn Processing and Persistent AI Plans. It can change AI decisions and random number consumption.

Only ordinary AI cities in single-player games participate. Human slots, including disabled humans, and NPCs use the original logic. The round switch excludes multiplayer, simultaneous turns, World Builder and advanced start. The three schedules live in memory. Loading a save, resetting a city, changing owner or toggling the option starts fresh.

## When a city gets a full review

Each task starts with a one-turn interval. Unchanged reviews on separate turns increase the interval to 2, 5, 10, 20 and finally 30 turns. A changed result resets that task. Skipping a review never pushes its deadline forward. These are upper bounds in game turns.

| City condition | Citizens and specialists | Requested production reviews | Worker demand |
|---|---:|---:|---:|
| Local danger or first three turns after capture | 1 | 1 | 2 |
| Founded less than ten turns ago or recently resized | 2 | 3 | 3 |
| Ordinary | 5 | 5 | 5 |
| Developed, age 20 or more | 10 | 10 | 15 |
| Mature interior, age 50 or more | 20 | 15 | 30 |

Worker analysis classifies development from estimated demand before subtracting workers in training, and from improvable worked tiles. The longest intervals also require no improvable idle tiles in the worker scan, ownership throughout the radius and no wars counted by `getAtWarCount(true)`. A population change keeps a city in the growing category for four turns unless danger or capture takes precedence.

- **Citizens** still get plot verification, food and population checks. A valid balanced city can keep its assignments. A population delta uses the usual best-citizen or worst-citizen routines. The third consecutive delta forces a full review. Hunger, loss of a worked tile, changed specialist slots, emphasis changes and invalid assignments override deferral. The assignment signature only measures stability.
- **Production** follows the existing request conditions. An empty queue always calls the chooser. An ongoing process or a repeated dirty request for the same non-unit order can wait. New dirty transitions and changed orders bypass the deadline. Reaching a deadline alone never interrupts a regular build. Legality checks, completion, overflow, unit contracts and panic choices keep their existing paths.
- **Worker demand** can reuse the previous estimate. A change in workers training in the area forces a review. Best-build updates, worker missions and plot sharing still run on their existing paths.

Changes in local danger, war count, financial distress, resource availability, civics, buildings, city radius and nearby improvements clear the schedules. These events permit immediate review at the next normal call site. They do not add a new production order request. Food, yields, culture, properties, defense and production progress remain on the normal turn path.

A discovery still marks each city's best plot builds stale. A change to the selected improvement or its score wakes worker estimates. A plot yield change wakes both worker and citizen reviews. Health, happiness, water work and commerce or building output changes wake citizen assignment. For deferred production the team uses shared lists of units, buildings, projects and processes requiring the technology. Each city checks local availability before bringing its review forward.

## Verification

Run `python Test/AdaptiveCityManagement/test.py` with Python 3 and g++. The test compiles the actual round switch, citizen assignment method, city AI turn and production gate against small stand-ins for the map, scoring functions, orders and player. The quiet fixture requests a process review every turn. In 120 turns, full citizen, process and worker reviews drop from 120 each to 10, 11 and 8 respectively. Plot verification and panic calls remain at 120. These are call counts for one synthetic city. A normal building usually has far fewer production requests.

For an in-game comparison, build the DLL once, start from the same Sunlight save and run 120 turns with the option off and on. Keep renderer, CPU clock, other BUG settings and autoplay consistent. Discard the partial round after load. Record mean and p95 end-turn times, profiler counts and time for AI_juggleCitizens, AI_chooseProduction and AI_updateWorkersNeededHere. Also compare idle queues, starvation, cities lost, worker shortages and responsiveness to threats. Repeat with the other two options enabled. Different AI decisions can change the amount of work in later turns.

## Building evaluation

Option 4 also skips bonus loops when the building has no corresponding resource effects. It uses the loaded building flags, so modded buildings with effects still run the original checks. During a single city and building evaluation, both focus passes can reuse the four commerce scores before caller-specific weights. The temporary result lives on the stack and expires before the next building.

For buildings that force trade routes, the first request measures exports with and without the effect and immediately restores the rules. The remaining channels apply their own commerce percentages to the same difference. If the restoration changed baseline exports, the evaluation falls back to separate simulations. Direct UI estimates have no shared evaluation.

Run `python3 -B Test/AdaptiveValuation/test.py` alongside the city scheduler tests. The fixture exercises 1,152 paired evaluations covering all 32 combinations of five bonus effects, both evaluation orders and changing exports. A full evaluation with stable routes took four raw commerce calculations and two route rebuilds, down from nine and eighteen. With 902 bonus types and none of the five effects, the three tested commerce loops skipped 24,354 iterations. These are operation counts from engine substitutes. Windows turn timing requires a rebuilt DLL and a game save.

## Shared rule indexes

The DLL builds the XML catalogue on first use. Lists contain IDs in the same order as the original loops, including reverse order at unit selection sites. No new save fields or BUG controls are required.

* **4 · Adaptive AI Management** shares tech prerequisites across research, production, diplomacy and tech changes. Separate lists cover changes to existing buildings and effects such as obsolescence. Each team that evaluates normal construction uses one bit per building for technology access and obsolescence (468 bytes for 3,743 buildings). Gaining or losing a technology refreshes only its prerequisite list. Changes in obsolescence refresh the affected building. Team reset, loading, modifier recalculation and option changes invalidate the mask.
* **5 · Smart Unit Processing** indexes default settlers and candidates by role. The latter retain the domain exception for ICBMs and allow roles inferred from abilities. Cities still check training, growth and selection criteria.
* **6 · Smart Map Processing** reuses the resource reveal lists and narrows resource valuation to associated units, projects and route builds. Bonus production modifiers also count as associations. Dense arrays are indexed per key on demand.

Normal construction checks population, employment and connected resources in the city. Required civic IDs and building counts are indexed, with current values checked by the original rules. The final construction checks still handle vicinity, raw vicinity, religion, limits and location. No additional era cutoff applies. Hypothetical construction bypasses the team mask. Property searches keep buildings with indirect effects from unlocking another building or granting a free area building.

The global building profile stores the generic yield flag and combat-class defense terms, with separate values for Heart of War. Two 256-entry tables (8 KiB total) cache specialist yields by building, yield and total population, and unscaled property scores by property, level and delta. Each hit requires an exact key match. City, area, player and team scaling remains live. Final production choices and scores are never retained by these tables.

### Reproduce the comparison

Run `python3 -B Test/RuleIndex/test.py --before 493b7ab --xml` from the repository root. The command compiles the production catalogue with test substitutes and extracts the previous prerequisite, civic, property and defense code. Without arguments it uses synthetic rules only. The XML mode reads the base files from Git and omits optional modules. It tests one lookup per technology, not an actual research turn.

| Query across 943 technologies | Full scan | Indexed candidates |
|---|---:|---:|
| Building prerequisites | 3,529,649 | 3,704 |
| Building valuation including changes to existing buildings | 3,529,649 | 4,758 |
| Unit prerequisites | 1,042,015 | 695 |
| Feature removal | 10,812,904 build probes | 81 feature matches after 11,476 setup probes |

The two building rows are separate queries. The synthetic three-team test changed technologies and obsolescence for 96 rounds. In rounds with filtering enabled it visited 165,103 of 344,356 building IDs before local checks, with identical ordered results. These counts do not measure DLL execution time or whole game turns.
