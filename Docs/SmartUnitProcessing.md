# Smart Unit Processing

Enable **BUG Options → General → Misc → Smart Unit Processing** immediately after Adaptive AI Management. It defaults to off and is sampled at the next world turn. Install matching Assets and a rebuilt DLL.

## What changes

The game still advances timers on every normal pass, including extra passes from Minimize AI Turn Slices. Each player starts with one scan of their groups on first use each round. After that, the DLL visits candidates for combat, mission countdowns, delayed unit removal and empty-group cleanup. Busy checks use the same candidates and read the current group state. An opponent disappearing can end combat without a matching timer callback.

The index follows free-list slot order and holds complete group IDs. A callback can create, remove or move groups. A newly scheduled later slot is eligible this pass. A group in an already visited slot waits for the next pass. The AI's separate cleanup pass only handles delayed removals and never decrements timers. The existing extra cleanup for excess groups and the stuck-group watchdog remain active.

AI movement resumes at the interrupted group. Before reusing the order, the scheduler checks whether earlier groups can act again, have busy cargo, are asleep or require an explicit update, attack or split. A change of membership discards the saved order. The current pass keeps its own ID snapshot. A surviving group can retain its priority after combat, so AI move order can differ.

Multiplayer, simultaneous turns, advanced start, World Builder and secondary maps are excluded. A map switch clears state. Human and disabled-human movement keeps the existing scheduler. Timers for all owners participate because combat can involve an inactive player. Loading a save clears the transient state. There are no new serialized fields.

## Slow AI decisions

With option 5 enabled, the DLL writes the ten slowest groups to `UnitWork.log` when the next round begins. Enable game logging to collect the file. The key is the player and full group ID. The head, role and coordinates refer to the latest decision for that group. Times cover calls to the head unit's `AI_update` and exclude time charged to nested AI decisions. They do not measure a whole turn. The longest section is the slowest single invocation among the instrumented searches, measured inclusively.

* `paths` counts requests to the selection group, including cheap rejections. `iterations` counts iterations in the DLL pathfinder queue loop. `hits` counts reused failed probes and city approach results. `cutoffs` counts the pathfinder iteration ceiling.
* `stalls` counts exits to normal follow and skip handling after three identical idle observations on retries in one group update. Active contracts, queued missions, group attacks and nearby danger exclude this shortcut. A move, change in membership, damage, cargo, role or tactical generation restarts the check.
* `deferred` flags a group that reached a soft budget during a discretionary search. The initial thresholds are 256 path requests or 100,000 queue iterations per group per round. Checks occur between candidates in exploration, escort, transport, outpost, specialist, routine support and safe blockade searches. Exact movement, combat, retreat and urgent healing still run. The clock never controls AI choices.
* After deferral the next round restarts searches from live candidates with twice the allowance, then four times the allowance. A fourth consecutive attempt gets a full search to avoid permanently excluding distant targets. There is no hard bound on elapsed time.

## Interaction with other options

Option 6 advances a single enemy iterator during danger evaluation and keeps exploration candidates sorted until their scores change. Option 7 uses exact finalist paths for indexed outposts. Safe coastal explorers without a reachable frontier or a reachable city can request transport before patrolling. A passenger with an active request still runs the ordinary danger and assignment checks.

Option 8 stores failed probes for one actor within one decision in a 128-slot table. Keys include destination, flags and turn limit. Orders, stack changes, moves, promotions, local map changes, team policy changes and nested decisions invalidate it. A cutoff never records a failed probe. The attack planner shares up to 16 approach results across the 5, 8, 12 and unrestricted phases and checks transport access at the destination shore. Retreat uses nearby indexed cities and shares the steps of successful routes between passes with the same flags. The selected city and the order of equal-scoring targets can change.

## Reproduction

Use Python 3 and a C++14 compiler. Run from the repository root.

```sh
python Test/SmartUnitProcessing/test.py
python Test/SmartUnitProcessing/spikes.py
python Test/PerformanceIntegration/review.py . > matrix.csv
python Test/PerformanceIntegration/verify.py matrix.csv
```

The standalone test compiles the scheduler, timer methods and selected DLL entry points with fixture storage and simplified callbacks. It checks combat and mission order, delayed death while busy, empty groups, versioned ID reuse, reactivation of an earlier group, split invalidation and excluded modes.

The checked-in histogram contains owner ID, group size and group count. To regenerate it and run the optional timing cases, use the original local Sunlight88 save from post 28. The scripts verify its digest. They also accept the archive containing Test.CivBeyondSwordSave.

```sh
python Test/SmartUnitProcessing/layout.py Test.CivBeyondSwordSave groups.txt
python Test/PhasedTurns/sunlight.py Test.CivBeyondSwordSave sunlight.txt
python Test/PerformanceIntegration/review.py . sunlight.txt times.csv > matrix.csv
python Test/PerformanceIntegration/verify.py matrix.csv times.csv
```

The histogram groups units with nonnegative map coordinates by owner and group ID. It contains 14,630 units in 10,603 groups. There are 8,690 groups in slots 1–39. The benchmark generates fresh combat, mission and removal events every three sweeps. Only the group sizes and ownership distribution come from the save for this part. The benchmark does not reconstruct a recorded gameplay trace.

For an in-game check, keep the other five settings, renderer, Minimize AI Turn Slices and hardware fixed. Start from the same save in separate processes. Point C2C_TURN_TIMINGS at a different file per run. The mode column only tracks Smart Turn Processing. Compare 120 complete turns per mode after activation, including median and P95. Check combat completion, cargo, group splits, death and respawn, sleeping units, contract waits, interrupted missions, control returning to the human, and mid-turn reload. Use a Windows DLL build for this check.

## Synthetic results

Linux x86-64, g++ 14.2 with -O2, pinned to one logical CPU. The [integration driver](../Test/PerformanceIntegration/README.md) ran each case twice for 120 rounds, reversing mode order and discarding the first five samples per run. Each cell shows median / P95 wall time in milliseconds for the combined fixture. Values include the initial group scan and scripted checks. The last two columns compare medians using unrounded values.

| Timer sweeps and load | All off | First five | All six | Reduction from five | Reduction from off |
| --- | ---: | ---: | ---: | ---: | ---: |
| 42, sparse | 8.90 / 16.33 | 7.97 / 13.28 | 1.98 / 5.15 | 75.2% | 77.8% |
| 84, mixed | 31.45 / 64.78 | 27.09 / 82.93 | 5.04 / 25.73 | 81.4% | 84.0% |
| 168, heavy | 41.81 / 76.80 | 38.75 / 53.34 | 23.28 / 36.01 | 39.9% | 44.3% |

The two runs showed substantial wall-clock variation. The separate reductions from five to six options were 74.7% and 76.2% for sparse activity, 74.5% and 85.9% for mixed activity, and 37.2% and 42.7% for heavy activity. A denser queue costs more to maintain. The fixture deliberately exercises global timer sweeps and omits expensive game systems. These percentages cannot be applied to the duration of a full Sunlight turn.

All 192 combinations of switch mask and scenario passed. In the separate four-sweep mixed correctness test, group timer calls fell from 5,089,440 to 63,959 and priority calculations from 2,085,600 to 1,042,800 over 120 rounds. The driver checks the event digest, verifies completion and retains 40,800 city defense checks. The standalone unit test also passed under AddressSanitizer and UndefinedBehaviorSanitizer and separately with libstdc++ debug iterators.

## Mission coordination

For each player, specific ranged plot queries, unit targets and approaches to a city share a lazy index of mission type, plot and target unit. Each round starts with the ordinary scan. Building the index requires at least 32 selection groups, 32 eligible queries and a query count times current group count of at least 8,192. These are initial tuning thresholds. Exact counts for a specific mission keep a separate count cache. Cargo volumes and distances to the nearest group can change without a new assignment. Exact queries for these values use the target plot index when ready and read current group data. Wildcard searches with a positive radius still use the full scan.

The transport correction applies with all settings. Earlier versions could return zero when a count query followed a cargo query or vice versa. Removing a unit could also increase the recorded volume. Run `python3 Test/TurnIndexes/test.py` to test both query orders, movement, volume changes, removals, skipped groups and reassignment with the index on and off.

Assignments and deletions update the index. Each query resolves the complete group ID in free-list order, then checks current mission data, group size, cargo volume, movement and paths as needed. The index stores no path results. A failed path with a maximum integer turn count no longer overflows when the group has spent its movement.

## Threat processing

A shared occupancy bitmap identifies possible threat sources. A separate bitmap for each player tracks nonzero remembered danger. First use builds each bitmap from the map. The ordinary player activation still decays previous values once before adding current sources in plot order. Unit arrivals, departures and danger changes maintain membership. Visibility, team relations, wrapped coordinates, area boundaries and the phase preview use the same rules as before. Changing maps, turning the option off and loading a save drop the indexes.

## Extension tests

Run `python Test/TurnIndexes/test.py` from the repository root. The test compiles the new code with the mission query bodies and tactical update loops. It uses the Sunlight group histogram and synthetic mission assignments, map visibility and movements. The original timing table above predates these extensions.

- All 84,824 query results matched across the two modes, including closest distances, cargo, group exclusion, changing targets and reused slots. Candidate visits fell from 32,888,216 to 3,356,177. This count excludes index construction and maintenance.
- Across 12 rounds, 42 player slots and 13,824 plots, all 6,967,296 stored grid values matched. Source checks fell from 6,967,296 to 1,469,864. The test resets the bitmaps halfway through.
- These are operation counts. The fixture does not measure complete Windows game turns.

## Interrupted movement

At each interruption only the newly completed part of the order is checked once. Subsequent changes to movement, damage, immobility, activity, attacks, forced actions and cargo enqueue the affected checked groups by full ID, deduplicated by slot. Transports with cargo stay on the watch list. Membership changes and team movement bonuses discard the order. The first pass still checks the group cycle and contract waits. Further passes can reuse a negative result until the next relevant event. The standalone test covers multiple interruptions at the same cursor, no redundant prefix visits, and a duplicate wakeup.

The spike fixture runs the decision counters, approach table, coastal checks, threat iterator, exploration loop and idle guard against stand-ins. For a live comparison, rebuild the Windows DLL and repeat a turn from the same save with the same BUG settings. Compare the group IDs and path counts in the log, check land and sea exploration, and verify that an isolated passenger is rescued or resumes acting after a change in danger or access.

## Promotions and upgrades

Option 5 uses the existing promotion-line index for the three sources of passive city XP. A unit receives the original single award even if it has several qualifying effects. Conversions copy active promotions in descending XML order. Equipment and status checks use the appropriate line. The free amphibious promotion flag is computed once per unit type.

Promotion choices preserve XML order. Team research and domain restrict the initial list. A cache of 128 profiles checks the exact set of active combat classes and includes free promotion exceptions. Up to 1,024 unit entries hold at most 128 candidate IDs each. Larger selections fall back to the profile. A cached empty list can survive a turn. Changes in level, religion, unit identity, promotions, classes, technology and free grants refresh the relevant data. Every remaining candidate goes through the live checks for XP, retraining, location, buildings and other changing requirements. A level gained through promotion triggers the usual new selection.

The post-turn queues keep unit IDs in native order. Promotions run first. If any units were eligible for promotion, the queues are rebuilt after their callbacks. The three upgrade passes retain emergency, transport and general priorities. Own-city garrisons remain in all passes for upkeep and disband decisions. A failed attempt can be skipped in a later pass until a conversion or disband. The failure list expires at the end of this phase. Movement, gold, cargo and the round limit are checked again for later independent decisions. Travel planning still considers a destination when an immediate purchase is impossible.

Upgrade chains are shared by team, type and role until technology changes. The per-turn gold estimate distinguishes readiness, location, area, role, discount and Size Matters offset. Loaded transports are evaluated separately. This can change the AI budget in a mixed stack where the old estimate depended on the first unit of its type.

Option 8 searches the spatial city index for immediate upgrades, retaining the original area, port and tie rules. With option 6, up to 512 results including misses are shared by starting plot, team and coastal requirement. City, topology and team changes invalidate these results. The city must still be able to train the requested unit. With both options, comparable budget entries can share the nearest training city within the same area.

### Reproducing the synthetic comparison

Run `python3 -B Test/UnitProgress/test.py --before cc907f7` from the repository root. The harness extracts the original and current DLL decision loops and supplies controlled rules for eligibility, research, movement, prices and cities. It also exercises the current queue and cache code. The last column in each output row counts operations. The preceding column is a result or checksum.

| Counter | Baseline | Updated |
| --- | ---: | ---: |
| Ownership lookups for 1,000 passive XP checks with 512 definitions | 512,000 | 9,000 |
| Plot distances for 1,000 repeated nearest-city queries | 38,500 | 14 |
| Upgrade eligibility checks reaching the training test | 2,400 | 100 |
| Calls to canPromote for two successive choices | 1,024 | 2 |
| Unit visits inside the three priority passes | 3,000 | 333 |
| Unit valuations in blocked attempts followed by a successful retry | 102 | 2 |
| Promotion ownership lookups when converting a unit with four promotions | 516 | 8 |
| Full legality calls for 100 rounds with XP, retraining and no possible promotion | 102,400 | 0 |

The priority fixture has 1,000 units, 200 mobile. Queue preparation makes one additional traversal in this fixture. Both paths select the same 317 priority entries. The readiness case can still test XP and consult the cached shortlist. The city counter excludes sector iteration. With a cold promotion profile, 100 fresh units of the same class required 400 ownership checks plus 503 class checks in the fixture. These counters measure selected operations. They cannot establish the duration of a complete game turn.

## Reducing repeated unit scans

These extensions use the existing settings. The transient data stores full unit and group IDs and resets on a map change or load. No additional save fields are needed.

1. **Property effects (5).** The world solver and city and unit AI queries visit the unit type and held promotions in XML order. They ignore metadata-only entries and promotions with no sources, interactions or propagators. The solver still computes the actual property changes every round.
2. **Healing (5, 7).** Self-healing and self-repair use promotion lines. The first reset covers all groups. Subsequent AI turns reset the providers that spent support. Option 7 shares provider lists by tile. The patient still checks team, area, medical specialty, strength and remaining capacity in the original order.
3. **Status and buildup (5).** The DLL looks up quick march IDs, removal statuses and blocked domains once. It still evaluates the mission, movement, requirements and current status. Completed buildup lines skip repeated ownership checks until a promotion changes. The eleven-turn AI review still runs.
4. **Events (5, 9).** After an unsuccessful random event roll, option 9 skips unused ordinary weights for AI players. Mandatory triggers, countdowns and possible unit or plot callbacks remain live. With option 5 the weight and selection loops can restrict simple triggers to required unit types. Duplicate types are deduplicated in original slot order.
5. **Air defense (5, 6).** Spatial searches use the existing wrapped sectors. They include short-range ground units because commanders and stack support can grant interception. The radius includes personal, command, team and national range bonuses. Movement updates the affected IDs. Final range, visibility, enemy status, movement, interception and hit points stay live. Slot order matters for ties and integer rounding. Three air mission checks use the units on the target plot.
6. **Production and roles (4, 5, 7, 8).** A lazy per-player type and role index feeds carrier capacity, missionaries, executives, subdued animals and generals. Changes of type, ownership or role require a new census. Cargo capacity and area stay live. A general can use option 8 to check connectivity before an exact path. Unrestricted roles and Size Matters legend searches keep a full fallback.
7. **Groups (5).** One classification pass supplies the four domain phases. Changed slots join the remaining traversal in native order. Automatic missions also include empty groups and delayed removals. Newly scheduled work in a later slot can execute in the same pass. The original timer index handles initial cleanup.
8. **Task boards (7).** Group heads, role locations and ordinary stack demand survive between rounds. Changes update the affected providers, including both ends of a move. Cities, specialist effects, production and garrison urgency receive a fresh assessment each round. Unchanged garrison locations stay in the spatial index. Offers and retry limits retain their shorter lifetimes.

### Synthetic comparison with 1811256

Run `python3 -B Test/TurnReuse/test.py --before 1811256` from the repository root. The test compiles the selected source loops and board implementations on both revisions against the same mock objects. It checks results and order, provider exhaustion, range changes, wrapped movement, reused slots, callback exceptions and 64 switch combinations. The controls test separately covers all 512 UI configurations.

| Counted operation | 1811256 | Updated |
| --- | ---: | ---: |
| Property promotion lookups or sparse entries visited | 2,436,000 | 32,000 |
| Self-heal and self-repair promotion checks | 2,436,000 | 20,000 |
| Status ID reads including initial mapping | 150,000 | 15,120 |
| Unit trigger evaluations | 100,000 | 1,000 |
| Air defense eligibility calls | 400,000 | 4,760 |
| Missionary area checks | 200,000 | 2,000 |
| Group domain reads | 8,000 | 2,000 |
| Automatic mission calls | 16,000 | 320 |
| Army entries visited by assignment and support censuses | 40,000 | 2,000 |
| Support plot surveys | 20,000 | 1,003 |

The first fixture has 2,000 units and 1,218 promotion definitions. Each unit holds 15 promotions and has one additional metadata entry. It exercises 1,000 status mappings, 50 event weights, 100 pairs of interception queries, 100 missionary counts and eight mission passes. The second fixture has 1,000 units over 20 rounds, with movement, damage and a role change halfway through. Counts are specific to individual loops and exclude other work such as sector searches, index construction and sorting. They cannot be added to estimate the duration of a Windows game turn.

## Unit processing and contract follow-up

- Option 5 walks active promotion IDs in descending order during obsoletion and seeks the next ID after each callback. The free-grant index maps each combat class to its XML promotions in descending order. Live eligibility, equipment, afflictions and retraining still apply. Resetting unit progress drops the index.
- Option 5 keeps separate flags for the group cycle and unanswered requests. Composition changes invalidate both. Forced splits, removal and mismatched group counts require cycle inspection. A deferred split or outstanding wait remains eligible for the next pass. The original readiness walk still handles a potential stall.
- Option 7 keeps separate matching progress for local and unrestricted contracts. Existing request IDs only need newly appended advertisers. Unchanged passes still check pending join targets. Larger searches build temporary lists by current tile or role in advertiser order. The post-processing cursor follows erasures and defers additions to the next pass, including when optimizations are off.
- Option 7 retains a builder ID across turns and validates its current build capability on use. Training and absence results expire at the turn boundary.
- Option 8 skips a contract path when the adjusted score cannot win or the physical components are disconnected. Remaining remote candidates still need an exact path. The geographic check uses the existing land and water connectivity rules.

Run `python3 Test/UnitDispatch/test.py --before 976d16e` from the repository root. This builds the C++ methods from each revision with synthetic game objects and checks matching order, partial fills, target changes, removals, promotions, builder turnover and interrupted movement.

| Count in the synthetic fixture | 976d16e | Updated |
| --- | ---: | ---: |
| Promotion definition reads, 1,000 checks of each kind, 15 held promotions, 10 classes, 1,218 definitions | 13,398,000 | 20,218 |
| Advertiser visits in matching loops, 100 advertisers, 50 disconnected requests, four roles, 100 calls | 500,000 | 1,250 |
| Additional advertiser visits building the role index | 0 | 100 |
| Exact path requests in that disconnected case | 1,250 | 0 |
| Exact path requests for two reachable candidates with equal scores | 2 | 1 |
| Advertisers processed when each removes itself | 5 of 10 | 10 of 10 |
| Cycle and split checks, ten quiet passes for 8,690 Sunlight AI groups | 173,800 | 17,380 |
| Wait checks in the same passes | 86,900 | 8,690 |
| Builder capability checks, 500 units, ten builds, 100 turns | 500,000 | 5,990 |

The promotion count includes building the index with synthetic class grants. The contract fixture stubs connectivity and exact path results. The counts exclude unrelated turn work. The same mixed request stream returned the same assignment digest before and after, with both options enabled individually and together.

### Private reachable plot set profile

Run `python3 Test/SmartWorkerManagement/test.py`. The profile uses the production 16-entry cache and expansion on a frozen 32 × 32 grid with a simplified movement validator. Each of 1,024 activations makes two range-ten queries from the same tile. The test prints seven-run median times and counts expansions. Clearing at activation produced 1,024 expansions for each workload. Retaining entries produced 1, 8 and 1,024 expansions for round-robin workloads of 1, 8 and 64 groups respectively.

The original key included a group pointer, flags and a border limit. Moving the same group without clearing returned the old reachable area and a previous exploration marker. The private key now checks the origin as well. Production retains the clear on AI activation because attack, pillage and exploration data belong to the individual decision. The shared layer below survives this clear.

## Sharing reachable plots across AI decisions

Enable Smart Unit Processing (5), Smart Map Processing (6) and Smart Pathfinding (8) together. A fresh search for a single ordinary land or sea AI unit can use the shared cache within a radius of 1–12 steps. Existing filters exclude multiplayer, human and automated units, temporary units and cargo. Groups carrying units, spies, animals, exiles, units that cannot reveal terrain, active Zone of Control restrictions, danger-sensitive flags, unbounded searches and incremental extensions use the original expansion. A lone unit visiting a new origin skips recording on its first search. The small table of recent origins only controls admission.

The key checks owner, team, origin, domain, unit type, AI role, movement hash, movement abilities, attack state, flags, radius and border limit. After validation a hit uses the original plot map directly, preserving iteration order. Each group keeps private attack, exploration and pillage notes indexed by insertion order. The first write allocates the notes. Resetting the world releases both cache layers before plot addresses can be reused.

- **Geography and policy.** Compare the latest terrain revision across every intersecting 8 × 8 sector including partial sectors on wrapped maps. Changes to terrain, ownership, routes, tunnels, ports and cities follow the TravelCache hooks. Team policy, diplomacy and map resets also invalidate affected results. Valid entries can survive a turn boundary.
- **Tactical changes.** A change in the regional unit or team sight version triggers occupancy and reveal checks on previously ordinary tiles. Empty, revealed, passable home or neutral tiles can retain successful transitions. Foreign, occupied, impassable and city tiles, terminal steps and failed approaches always run the live movement checks. A changed result forces a fresh expansion before the caller receives any plots.
- **Limits.** The shared cache holds up to 48 entries and 4,096 plot records in total. It evicts the least recently used entries first. Each entry records at most 1,024 attempted edges. On overflow the search finishes normally and discards its partial recording. The synthetic 64-bit build used 596,608 bytes for the slot table, reserved edge storage and admission hints. The plot maps, private notes and allocator overhead are additional. There are no new save fields.

### Local reachable sets

The 16-entry group cache runs before shared trace lookup in every combination of options 5, 6 and 8. Local hits require unchanged movement and tactical versions, group composition checks (head and count), movement profile and option settings. Local invalidation is conservative across the map, including for unbounded searches. With the optional indexes disabled, changes still advance counters. Shared traces retain their regional checks.

Each live query keeps a reference to its backing set. An eviction, a nested AI cache clear or a version change can remove the cache reference while the caller continues to read its original result. A larger search detaches a shared frontier before extending it. A nested search also copies the notes when another caller still holds the local result. See the [regression tests](../Test/PerformanceIntegration/README.md#reachable-set-regression-tests).

### Checking a live game

Rebuild the Windows DLL and launch the game with the environment variable `C2C_REACH_VERIFY=1` to check every shared hit against a fresh search. In this mode the AI always receives the fresh result. The comparison includes membership, iteration order, step distance, distance outside borders and whether expansion can continue. With logging enabled a mismatch writes a message to `UnitWork.log`. Unset the variable and restart for performance measurements.

The existing slow-group log adds `reach_builds` for attempted recordings, `reach_hits` for successful shared lookups, `reach_live` for revalidated edges, `reach_saved` for reused edge checks on hits, `reach_verified` for comparisons and `reach_mismatch` for differences. Only the slowest groups appear in the regular summary.

### Synthetic comparison

Use `python3 Test/ReachReuse/test.py --before 0051c34` for the comparison with insertion replay. The harness checks note isolation, extension while another group reads the map, retention limits and a world reset with live callers.

With the same 1,024 activations per batch, the median across 12 paired Linux runs was 7.97 ms to 0.59 ms for a shared start, 7.14 ms to 2.93 ms for four groups per start and 9.00 ms to 8.95 ms for distinct starts. Each run measured seven batches. The last case showed no clear benefit. Both revisions produced digest `3287473304` and the same counts of edge checks and hits.

The following historical measurements compare the first shared implementation with `13ad9b2`. The harness compiles the production expansion from each revision with synthetic movement validators and runs the current code with verification enabled. Each timing is a median of seven batches of 1,024 activations in one Linux run.

| Workload | Edge checks before | Edge checks after | Shared hits | Before | After |
| --- | ---: | ---: | ---: | ---: | ---: |
| 64 groups rotating on a frozen start, range 10 | 225,280 | 220 | 1,023 | 11.97 ms | 8.42 ms |
| 256 starts, four groups each, local movement between decisions, range 6 | 172,032 | 67,257 | 768 | 9.21 ms | 7.52 ms |
| 1,024 different starts, range 6 | 172,032 | 172,032 | 0 | 9.78 ms | 9.31 ms |

The last workload has no reuse. Its small timing differences can go in either direction. The tests compared 1,087 queries against uncached searches, including 527 shared hits in the verification pass, with zero mismatches and matching cross-revision digests. Cases include changes across map seams, movement, sight, diplomacy, mountain leaders, profile collisions, border limits, all eight toggle combinations, capacity overflow and map resets. The fixture measures selected DLL code with simplified movement rules. It cannot establish the speedup of a full game turn.

## Unit valuation across cities

The siege fix applies to every setting. When estimating how much bombardment a candidate supplies, the AI uses its own bombard, breakdown and bomb rates. Other units affect the army totals through their actual counts.

- Option 4 tracks land bombardment, collateral attackers, target totals and collateral immunity per player. A change of count subtracts the previous stack contribution and adds the new one, preserving integer rounding. Loading a game or changing counts with the option off forces a fresh snapshot on demand.
- Option 5 builds sparse XML profiles in class order, including zero modifiers with targeting or defense flags. A reverse index counts unit and class counters separately. Production searches retain candidate order and fall back to all types when the contract permits an excluded role.
- Options 4 and 5 can share the role calculation for ten roles across cities. A 512-entry table checks the type, role, combat strength, combat rules and current weighted modifier. Eligibility, local AI needs, training and area checks run on each request.
- Options 5 and 7 share a separate 512-entry table of healing values by type and requested class. The property index stores source positions. Expressions still evaluate against the current player.
- Option 8 filters the existing upgrade chain in place when searching for a city requires a strict improvement. An excluded role scores zero. Upgrade decisions that accept equal scores retain their original candidates.

Run `python3 -B Test/UnitValuation/test.py --xml --bench` from a checkout with the baseline commits available. The test compiles the C++ methods before and after optimization against a synthetic game state. It compares all 16 settings against the siege-corrected baseline, including toggles within a run. The second fixture reads the base XML combat classes, modifiers, targets and defender lists. Each timing covers 24 synthetic rounds with cold caches at the start, including option changes and excluding fixture setup, independent validation and file output. The median covers seven processes per version. Full DLL and turn timings require the game.

### Reuse during combat, training and trade

The generic strength calculation applies each promotion class modifier in XML class order. Its signed adjustment is rounded to the nearest integer after scaling by the current strength and dividing by 20 times the number of combat classes. This preserves the original factor of five when the number of classes exceeds 500. The correction applies with every switch setting.

- Option 4 keeps separate land and air totals for bombardment queries. These round per unit. The siege candidate calculation still rounds per stack. Rival air power uses a list of air combat types and checks current team contacts, wars and rosters.
- Options 4 and 5 use ordered lists for direct building requirements, naval units and religious or corporate spread. Training, cost and city checks stay local. Only a direct AND requirement qualifies for the reverse building index. More general enabling conditions retain their complete evaluation.
- Option 5 uses the base modifier sum for attacker comparisons and still applies the individual unit, commander and commodore bonuses. Both promotion evaluators visit the nonzero classes of the promotion. Unit roles with mandatory XML flags filter production, transport and strict upgrade searches. Escorts and other ability-based roles retain their broader lists.
- Option 6 uses the existing resource-to-unit rows during trade. Production bonuses alone never satisfy the strategic resource prerequisite.
- Options 5 and 7 reuse the constant-source index in city and unit checks. Only literal amounts may skip a repeat evaluation. Random, Python and other expressions retain their game object and evaluation order. Option 7 also shares its ordered healing classes with promotion, support and assault decisions.
- Option 8 uses the narrower role lists during upgrade travel planning. Direct upgrade choices still allow ties.

Run `python3 -B Test/UnitValuation/test.py --before dd617db --xml --bench` to isolate this extension from the earlier caches. The fixture compares ordered results including attacker comparisons, healing ties, property checks, changing army totals and upgrade cities. The separate promotion test compares every base XML promotion with indexing on and off. Run `python3 -B Test/RuleIndex/test.py --before 493b7ab --xml` for catalogue checks.
