# Smart Pathfinding, Smart Garrison Management and Smart Transport Management

Rebuild the Windows game DLL and install the matching BUG and game text assets. Under BUG → General → Misc, Smart Task Management controls workers, garrisons, transport, specialists, escorts, air defense and civilian missions. Smart Pathfinding has its own checkbox. Both default to on. The game reads them at the next round on Earth in single player. Multiplayer, simultaneous turns, World Builder and Advanced Start are excluded. The policies apply to ordinary AI civilizations. Human players including disabled humans, NPCs, automated groups and cargo retain the usual selection logic. These policies can change AI decisions.

The tables are transient. Loading or changing maps clears them. A ship with a saved pickup mission can lose its reservation and the group may have to request pickup again.

## Local searches and two-way assignment

The task boards index jobs in 8 × 8 sectors by owner and category. The search checks radii of 2, 4, 8, 16 and 32 plots, then doubles the radius until it covers the map. Wrapping is resolved before sector lookup, including on partial sectors. A search orders only its current ring by step distance and then stable ID. Ordinary searches stop expanding after a ring provides a viable target. The role's scoring rules can still favor a more valuable job in that ring. Emergency garrison checks continue across all rings.

The first reverse lookup indexes group heads for the player. The index survives round changes. Movement, role changes and group replacements update the affected IDs, and each query checks availability again. Each job can nominate one closer compatible group. Workers must be able to do the build or lay a route. Existing local guards stay in place. An available transport must have a compatible hull and no current cargo. The lookup checks live orders, movement, role, ownership, capacity and terrain before probing up to two closer routes. Peer probes are limited to four turns for construction and defense or twelve for rescue, subject to the caller's shorter limit.

An offer gives a closer group first refusal. It breaks equal-distance search ties, and a group can hold only one offer. A nominated group still makes its own decisions and rechecks the job at activation. Only normal missions reserve actual work. An offer that survives the round prevents another deferral of the same job during the next round. Stale offers can be released sooner. Urgent posts, military happiness and simultaneous demand for multiple guards bypass deferral. The scheduler makes local decisions, so it cannot guarantee the globally shortest travel time.

## 8. Smart Pathfinding

The first query from a component labels it by walking the map's actual neighbor lists. Further queries reuse the labels. The two physical maps cover land and sea. Workers with no enemies use these maps directly. The two filtered maps each retain the most recent set of hostile teams, including NPCs. Workers from different teams with exactly the same enemies reuse the labels. Workers starting in hostile territory can still seek a way out.

Each team's cached diplomacy row records enemies and free entry through friendly territory or open borders. War, peace, vassalage, team resets and changes to border agreements invalidate the rows. Plot ownership and player team changes invalidate the filtered labels. For civilian destinations without free entry, the group checks current passage rights, including limited borders, escorts and special units. A possible declaration of war defers to the engine. The physical and filtered maps remain optimistic about intermediate closed borders. The normal movement checks still decide exact routes, and permission to enter a plot does not grant permission to build there.

Land routes can traverse sea tunnels. Sea routes can pass through cities, forts acting as cities and improvements that allow ships. Two diagonally adjacent water tiles separated by two land tiles require an explicit connection. Map changes invalidate the relevant labels. Groups that can move on all terrain and special endpoints defer to normal movement checks.

City reachability searches use a separate per-owner sector index, cleared on topology and city ownership changes. They try the nearest connected cities first. For limited paths starting on the group's current plot, an optimistic lower bound uses the current movement balance and at least one internal movement point per edge. Fast roads can cover many tiles per turn.

The option also passes turn limits into selected worker searches. A road or irrigation candidate must beat the current integer score. For a score of `10000 / (turns + 1)`, the largest winning distance is `10000 / (best + 1) - 1`. The worker job index from option 8 uses the same geographic test when both options are enabled.

### DLL searches for map and network queries

Option 8 also handles the eight specialized searches below. The player interface keeps its own FAStar finder. The ordinary unit move generator, map initialization of the legacy finders and their reset hooks remain in place. With option 9 off, the game uses the original FAStar services. The existing single-player, Earth, turn-boundary and Advanced Start restrictions still apply.

* Step distance and single team distances use A* with wrapped step distance and unit edge costs. Only callers that walk a route request parent links. The route runs from goal back to start. A tie is resolved by greater progress and then plot index. This can change the chosen path. When resolving a blockage the DLL checks the next tile toward the goal on that path. The EXE's internal list order is unknown.
* Team city searches, road checks and border checks resume breadth-first traversal for successive candidates in the same loop. Changing between water and land border goals restarts traversal. Team searches retain the original target-team exception, friendly territory, open borders and war plans. The civilian movement masks have different rules. These geographic queries do not imply that a particular unit can legally move.
* Region counts honor the excluded tile. Water area assignment uses four neighbors and land uses eight. Irrigation loss checks for fresh water before clearing the same visited region. Trade groups check the original directional trade links, update generation numbers and accumulate both hashes.
* The serial DLL reuses scratch storage across calls. Nested calls use separate storage. Each traversal releases its temporary distances when the query scope ends. No search results are written to the save file.

#### StepFinder reuse

Ordinary city-to-city distance queries reuse the result in either direction across turns, including unreachable pairs. The key is the pair of plot indices. Ownership, diplomacy, ports and tunnels do not affect these geographic distances. Excluded plots, paths requiring parent links and team-specific queries bypass the table. An impassable start can exit even though a path cannot enter that tile, so both endpoints must be passable for reuse.

The triangular table grows as city plots are queried. For 382 plots it uses 72,771 two-byte entries (142 KiB plus row and index overhead). It accepts up to 1,024 distinct city locations between resets. Further plots and distances above 65,533 use ordinary A*. Changes of area or plot type, terrain or feature changes affecting passability, explicit path resets and Smart Pathfinding resets clear the table.

Each blockade update uses one bounded breadth-first search. The original rectangle still determines processing order. Removing a blockade allows a detour of two extra steps for the existing stale-count cleanup. The test compares counter changes, trade updates and event order on 80 maps.

Synthetic medians for 40 batches on a 144 × 96 map with horizontal wrapping, Linux x86-64, g++ 14.2 and -O2. The baseline uses the DLL A* from dcd389f. Each of 382 cities is paired with one other city. The warm run reverses every pair. The blockade workload adds and removes 32 blockades on open water at radius three.

| Batch | Previous DLL (ms) | Updated DLL (ms) | Plots expanded before / after |
|---|---:|---:|---:|
| 382 city pairs, empty table | 6.810 | 6.890 | 40,671 / 40,671 |
| Same pairs reversed, populated table | 6.810 | 0.035 | 40,671 / 0 |
| 64 blockade updates | 0.749 | 0.146 | 6,894 / 1,550 |

#### Finder test suite

Run `python3 -B Test/SmartAI/finders.py` for the isolated comparison. It also runs as part of `Test/SmartAI/test.py`. Set `C2C_FINDERS_SKIP_TIMING=1` for correctness checks only. The suite checks 18,432 source/goal pairs, 40 maps of area, irrigation and trade group effects, wrapping, excluded tiles, diagonal water barriers, political access, nested calls and route reconstruction.

Example synthetic medians in milliseconds per batch on Linux x86-64 with g++ 14.2 and -O2. Each row uses 40 measured alternating pairs after four warm-ups on 144 × 96 plots. Step, team, routes and borders use six sources with 32 goals each. Other rows use six floods or a single area assignment pass. The irrigation workload removes supply from dry networks.

| Query | FAStar model | DLL | Adapter searches before / after, all measured batches |
|---|---:|---:|---:|
| Step | 36.858 | 35.828 | 7,680 / 0 |
| Team | 2.832 | 1.519 | 7,680 / 0 |
| Routes | 2.293 | 1.976 | 7,680 / 0 |
| Borders | 1.880 | 1.630 | 7,680 / 0 |
| Area | 0.331 | 0.271 | 80 / 0 |
| Plot group | 4.503 | 3.547 | 240 / 0 |
| Irrigation | 3.673 | 1.693 | 480 / 0 |
| Region | 2.520 | 1.999 | 240 / 0 |

The reference runs the game's original callbacks with a portable adapter. Timed single-goal steps use the same heap ordering and heuristic on both sides. The correctness oracle uses breadth-first search. The adapter models reuse for repeated goals and does not contain the proprietary EXE. The measurements cannot predict game turn time. Verify tied routes, blocked armies, irrigation after removing a farm, resource access after a blockade and area changes on Windows.

### Continuing an AI march across turns

Option 8 can reuse the remaining plots of an ordinary land or sea AI `MISSION_MOVE_TO` for up to three more turns. A direct-mapped table holds up to 1,024 routes, each with up to 64 steps and 32 members. Cargo, amphibious landings, forced attacks and explicit war orders use the usual search. Requests for full paths, turn counts and candidate scoring still use the path generator.

Each step checks the order, current position, member list, movement profiles, damage, destination, entry rules and danger. On a new turn the group also checks the remaining plots for unrevealed terrain and visible enemies. A failed check requests a fresh path. The path generator refreshes tactical edge costs and group combat characteristics on a change of turn, group or significant flags.

Terrain, rivers, ownership, cities, improvements and routes mark 8 × 8 sectors. The search restarts if a changed sector could affect a route up to 16 steps longer than the remaining march, allowing for map wrapping and partial sectors. This catches nearby shortcuts even when the old road remains open. A faster route involving a much longer detour can go unnoticed until the next search. Diplomacy changes invalidate all itineraries. Technology, bridge, route cost and mountain access changes invalidate the affected team's itineraries.

A separate 2,048-entry table shares non-human movement costs across turns. Domain and route access are evaluated live. A hit requires an exact match on the effective terrain or road rules. Neither table goes into the save file.

`python3 -B Test/SmartAI/travel.py` compiles the DLL movement, group checksum and mission functions with a synthetic map and a stand-in path generator. The four-turn uninterrupted march makes four search requests with reuse disabled and one with it enabled. This measures calls in a controlled case. Measuring turn time and the fraction of missions that continue across turns requires a Windows game run.

## Garrison assignments in Smart Task Management

The first remote search after a reset indexes cities and forts in one map pass. Each round rechecks demand and urgency, retaining unchanged spatial entries. Each owner publishes requests as needed and refreshes affected posts when units enter or leave, ownership changes or the city or improvement changes. Local guard checks still run first. Minimum garrisons, regular defense, military happiness and immediate danger influence demand. The board uses a snapshot of local needs. Nearby threats can change before the next refresh.

Defenders check incoming missions before requesting a path to a vacant post. Urgent vacancies receive a fourfold weight. Route limits shrink as the best score improves. The mission stores the destination post even when movement stops at the end of the current turn.

With Smart Task Management, allow up to four travel turns for routine defense or a fort, eight for an unmet minimum and ten for an emergency. A threatened post takes precedence over routine vacancies. The garrison board can retry emergencies with a longer caller limit when the first pass finds no emergency route. A shorter caller limit always applies. Routine searches try up to eight candidates. The contract broker ranks by distance-adjusted value, preserving advertiser order on ties. If those eight routes fail, a viable ninth candidate can be missed. These contract limits apply to stationary city jobs. Workers and moving escorts keep their own rules.

Military happiness has its own three-turn range. A positive civic benefit must address current unrest or a shortfall at growth within three turns. At ten military happiness units only current unrest qualifies. The ordinary AI defender estimate no longer adds another military deficit for the same purpose. Danger, minimum defense and the effect of departure on happiness can veto a transfer.

A healthy solitary land guard already assigned to its own safe city keeps that order for two out of three turns, staggered by unit ID. Damage, visible enemies, local danger, hazardous tiles or an incompatible assignment require full review. This can delay upgrades and voluntary transfers by two turns. Earlier status and construction checks still run.

For regular AI players, negative local danger no longer subtracts from other factors in strategic city threat. Tactical danger still has its original sign.

With Persistent AI Plans also enabled, a guard in transit can resume the city or fort stored in its mission. The AI checks ownership, demand, incoming guards, damage, local safety, the cost of leaving the current city and a new path under the limits above. If the checks fail, ordinary planning runs. Groups seeking reinforcements skip guards already travelling to a post. No destination pointer survives the decision.

For routine grouping, an idle general, city defender or sea escort without a caller deadline searches up to six turns away. Explicit limits still apply. This can exclude an isolated partner. Smart Pathfinding passes a finite caller limit to the path probe even without an assignment index.

## Transport assignments in Smart Task Management

A safe stranded land group at the coast can request pickup when its AI reaches a stranded check. Its head skips ordinary role planning while waiting. The group continues to check for danger, membership changes, movement, incompatible orders and cancellation. Topology and diplomatic changes schedule a fresh stranded check on the next passenger activation. Unassigned requests expire after four to six rounds, staggered by unit ID. Assigned requests expire after twelve rounds. The ship search uses the same twelve-turn ceiling.

Ships answering stranded calls examine their owner's requests. A live pickup mission reserves a passenger and its adjacent water tile. The mission validates the rendezvous again before remote boarding. One compatible ship loads at a time. Standard groups may split. Under Size Matters the entire group must fit on one ship. Regular port pickups use their own capacity checks and the shared assignment system. Inland units and roles which never reach a stranded check do not post requests.

For eligible AI units, the broker skips cargo and passengers with an active load order targeting a living friendly ship. After a move, the passenger checks its own ID and the ship again. It can board immediately at the port or keep the reservation after a partial move that emptied the queue. A different order takes precedence. A settler ferry delivering workers unloads only eligible workers up to the city's remaining need. Excess workers and escorts stay aboard.

## Property Control and healers

Option 7 activates support assignments when all three legacy task settings are on. A partial legacy profile retains its previous behavior. Each civilization builds one list on demand from its cities and occupied plots. Movement, damage, cargo changes, promotions, role changes and city transfers mark affected plots for review. The lists and offers are transient.

* Cities post a separate gap for each property. The estimate uses the existing ten-turn projection and the weighted constant city sources of the unit and its promotions. Current trends already include local sources. A unit can help several properties. The minimum local complement includes extra crime control for criminals.
* A controller normally travels at most three turns. City danger or a projected shortfall of at least 20% of the property operating range raises the deadline to nine. After ten local and responding controllers, an additional request needs danger or a residual gap of at least 5%. The threshold does not evict units or restrict military defense.
* Credit a mobile effect for the remaining turns of the ten-turn window. A live contract gets at most one travel probe per unit and destination per round. A local controller with at most three production turns left contributes constant effects after completion. A different delivery destination excludes this credit. Existing duplicate production checks remain separate.
* The support board protects a donor's minimum local coverage, positive Build Up effects and projected surplus, including earlier successful departures through that board this round. It also checks negative side effects against the recipient's surplus. These estimates use current trends and can change when orders, production or routes change.
* Medics respond by healing class and domain. Air patients count toward the local land or sea pool. Wounded units on the current plot and emergencies within four tiles take priority. The wider search covers 25 tiles. Healthy stacks request support in groups of three uncovered patients.
* Providers search by tile distance. A destination can offer work to a closer idle group after up to two extra path probes. Only that group can accept and issue movement. A missed offer cannot defer the same job again next round. Option 5 can wake the group and option 8 can reject disconnected candidates before a cautious path search. Actual travel time can differ from tile distance.
* Incoming assignments, live contract missions, outstanding requests and training orders with a delivery destination inform city and army decisions. Existing building choices and the land contract broker remain available. Option 3 carries accepted assignments forward one round at a time. The acting group rechecks the target, specialty, demand and route. On-site controllers keep their role without a random relocation check.

Run `python3 -B Test/SmartSupport/test.py` to compile the support board, spatial index, original scoring and rectangular searches, and broker filter with stand-ins for game objects and paths. On the 64 × 64 fixture, 32 idle healers visit 85,824 tiles in the two original rectangles. The shared census surveys 32 occupied tiles. With 32 controllers, two properties and 64 cities, need reads fall from 2,048 to 128 in both idle and active cases. The active case fills 32 distinct jobs with 32 path probes. These are work counts for selected functions. They exclude the game engine, actual route cost and full turn timing.

## Additional assignments

These policies share option 7 with the original three task settings. A role index is built on first use for each AI owner. Cities are indexed on demand by task and specialty. Plots and units are refreshed after changes. The index orders candidates by tile distance. Each role retains its own strategic scoring, safety checks and execution rules. A closer idle unit can receive first refusal. A missed offer expires and cannot defer the same job again in the following round.

| Request | Selection and reservation |
|---|---|
| Army contracts | A requesting unit can ask for different roles, capabilities and specialties at once. The broker uses the existing mission index when available and rechecks the exact destination. |
| Investigation | The city requests help for the positive difference between criminals and investigators. Local and incoming specialists reduce the shortage. Arrests take priority. |
| Detection | Cities and groups match the requested invisibility type with the current abilities of their units. Hide and Seek uses visibility intensity. Sea groups can directly nominate a naval detector. |
| Land escorts | Settlers and subdued animals can request compatible escorts. Workers first try to get home safely. A group rendezvous checks the target ID, group and position again before merging. |
| Naval escorts | Convoys and escorts use the role index for grouping and shadowing. Existing limits on speed, force composition and cargo still apply. |
| Regular transport | Ports list passengers and upcoming production. Ships reserve space for eligible groups. Size Matters checks the complete group volume and hull compatibility. Worker ferries record the actual destination city even on multi-turn trips. |
| Air defense and carriers | Cities advertise air defense needs. Planes and missiles check carrier compatibility, free space and pending arrivals. Rebase decisions still account for city danger. |
| Civilian missions | Religion and corporation lists exclude cities already covered. Spread, diplomacy, danger and airlift checks still run. Caravans skip duplicate hurry missions. |

Option 3 carries accepted assignments into the next round for revalidation. Option 5 can wake a nominated group and supply mission candidates to the broker. Option 8 provides the connectivity filter. Each setting can be disabled independently. No assignment data is serialized.

The synthetic comparison in Test/SmartSupport runs 32 searches with option 7 off and on. In a roster of 1,000 units containing nine matching fleet units, the two modes return 32,000 and 288 candidates to the caller. With 64 cities and eight producing the requested role they return 2,048 and 256 candidates. Both modes find the same eligible counts. A separate test compiles AI_airCarrier and AI_missileLoad from CvUnitAI.cpp. Across 32 calls to AI_airCarrier on 1,000 units with nine carriers, boarding checks fall from 32,000 to 320 including final validation. Both modes choose the same carrier. These counts exclude index construction, invalidations, travel and the game engine. They do not predict turn times.

For Windows validation, check mixed contracts for a single group, a moving convoy, a captured destination, a detector gained through promotion, a full carrier and a group exactly filling a ship. Check ordinary and Size Matters games, with and without Hide and Seek. Save and reload during a rendezvous and check for duplicate production or persistent waits.

## Tests and measurements

Run `python3 -B Test/SmartAI/test.py` using Python 3 and g++. It compiles the policies and the city search with small game substitutes and checks the BUG settings and reset hooks. The sector test compares 11,008 searches against a full sorted reference with and without wrapping. In a dense synthetic map with a task at every tile, 374 first-ring queries check 53,056 distances and return 9,350 candidates. Building a complete distance list would require 5,170,176 checks. These figures exclude index construction, reverse lookup, movement and mission costs. The transport test activates a ship 38 plots away before ships 17 and 3 plots away. It checks the nearest assignment and repeats with its route blocked.

The synthetic ocean test alternates among 35 teams at peace with 252 workers and 360 candidate tiles on a 144 × 96 map. The workers and targets are evenly distributed across three seas.

| Connection state | Candidate pairs accepted out of 90,720 | Adjacency lists visited |
| --- | ---: | ---: |
| Three isolated seas | 30,240 | 13,536 |
| City connects first two seas | 50,400 | 13,537 |
| Second crossing connects all three | 90,720 | 13,538 |
| City removed, second crossing remains | 50,400 | 13,537 |

The counts measure filter work on a constructed map. They cannot establish actual pathfinder calls or turn speed on Sunlight. The [integration tests](../Test/PerformanceIntegration/README.md) retain the original bit positions. Run the separate worker suite with `python3 -B Test/SmartWorkerManagement/test.py`.

For Windows playtesting, load the same save and compare the four combinations of Smart Task Management and Smart Pathfinding with other controls held fixed. Record median and slowest turn times, path calls, unfilled posts, stranded groups, waiting times and successful boardings. Verify a port capture and loss, war and peace, a broken tunnel, interrupted pickup, exact-fit Size Matters boarding and save/reload with a ship en route.

## Rally cities and assault fronts

Smart Task Management (7) replaces the pre-turn army loop with up to three rally cities per AI player. Known enemy cities are grouped by team and connected region. The largest known city in a region supplies a direction for the front. At a land rally point the normal target search gives that objective a 20% bonus. Existing siege plans, combat checks and route validation still apply.

A front requests eight city attackers, two siege units, two screening units, a healer and a detector. Naval fronts also request two empty assault transports and an escort. These are initial tuning values. Groups stay intact and their full size counts toward the role of the head unit. The closest groups by step distance get first refusal. An idle group can claim another open position if its nominated city becomes invalid or the route fails. Groups with cargo, garrison duty, a queued mission or a pending contract are excluded.

Pre-turn planning issues no missions. The active group checks danger, movement and a route of up to eight path turns. It only orders the current turn's movement. Failure at all open posts blocks more staging probes for this group until the next turn. A small assault group may wait once for attackers already advancing. A wait or an accepted move without displacement gives ordinary AI the next turn. Persistent AI Plans (3) gives progressing groups priority for three turns and expires a continuous assignment after eight turns. There is no additional save data.

Smart Map Processing (6) caches team-specific threat scores separately from general defense and reuses port surveys. Smart Pathfinding (8) uses connected regions for tunnels and canals and tries promising staging cities first when the shared board does not apply. Smart Unit Processing (5) includes ArmyPlanning, Staging::serve and AI_moveToStagingCity in the existing slowest-decision report in UnitWork.log. Army planning uses group -1.

Run python3 Test/Staging/test.py --before 685b6a3 for a reproducible comparison. The test compiles the selector, threat method and army bookkeeping from each revision against a small simulated map. One route model requires a detour, the other reaches the adjacent city this turn. Counts are requests at the selector boundary. A full reachable-set request may reuse an internal cache in the game. The 100-group shared-front case measures rally probes only. Groups without a post can still spend time on other actions.

## Retreat and recovery

Smart Pathfinding (8) uses the owner's spatial city index for general retreats and nearest-city searches. Retreat retains its usual search radius of up to 25 plots. A nearest-city search can expand to the whole map. Both skip the reachable-set expansion. Physical connectivity is an optimistic filter. Exact paths validate movement, including access to ports and tunnels.

Each movement mode needs at most one traversal. Normal paths prefer acceptable danger levels for vulnerable groups. The emergency pass prefers arrivals within one turn. Only a proven lower bound from remaining movement and maximum speed can rule out later rings on cost. A farther city can win via roads. An exact probe must satisfy the caller's turn limit and beat the best eligible score. A group that has already found a preferred destination can stop at its Smart Unit Processing budget.

Smart Unit Processing (5) remembers exhausted primary-area and airlift filters within the current decision, with the same horizon. Missions, nested decisions, path cutoffs and deferrals prevent reuse of incomplete results. Smart Map Processing (6) shares danger estimates by city and owner until a local tactical change or round reset. Persistent AI Plans (3) can supply a first candidate for three turns with option 8. Only IDs and plan metadata persist between decisions.

Smart Task Management (7) uses travel time plus the injured group head's healing time during safe recovery. Local treatment can include forts. A zero or infinite estimate indicates unavailable treatment. Immediate retreats prioritize escape. Existing healer and property specialists keep their indexed shelter search. An isolated group can request a pickup after an unrestricted failed retreat. A wounded patient can instead ask for a nearby compatible medic. Offers leave the patient's ordinary actions available.

Run `python3 -B Test/Retreat/test.py --before 20dcbe2` from the repository root. The harness compiles the selectors and sector search with simulated routes and danger. To compile the old selector with GCC, it qualifies two local plot pointers as const. Counts measure calls to the route and reachable-set interfaces, including requests that might hit a cache in the game. The 10,000 generated cases compare the optimized retreat policy with an exhaustive evaluation of that same policy.

## Tactical search and upgrades

These changes use the existing switches. They add no save fields or settings.

* Smart Pathfinding (8) stops siege verification at the first accepted city in descending score order. It limits reinforcement routes by the available turns, including the delay for groups that cannot move together. Queries with a saturation threshold can return once that threshold is exceeded. Calls requesting an exact count retain the full sum.
* For upgrades, a decision shares route results across unit types. Training, cargo and area rules still apply to each type. A failed route retains the original distance penalty for airlift. Persistent AI Plans (3) can seed the search with the last city for two subsequent turns. Nearer cities and earlier equal scores can still win.
* Returning units collect their cities' trade networks once per decision. A sector search finds the closest city in the same area. Safety checks use the maximum possible roll and terrain damage to bound the route length. Smart Unit Processing (5) can reuse failed safety probes within a decision.
* With Smart Map Processing (6) and option 8, protection and naval pursuit start from visible occupied tiles. The former reachable-set radius becomes a geometric candidate radius. Exact movement and danger checks still decide the mission. Smart Task Management (7) discounts distant targets already covered by responders this turn. Adjacent attacks retain full priority.
* Assault ships use the existing coast index with option 8 and regional indexing. Option 7 can favor a current naval staging objective. Reinforcements consider connected seas, including canals. Step distance supplies an arrival estimate if the step finder cannot reach land from water. Option 5 supplies the mission index for synchronized arrivals and cancellation of join orders.
* Option 6 shares up to 32 airbase footprints for ranges up to 15. The entries hold plot numbers and an empty-ocean subtotal. Map changes, tactical stamps, visibility, team, range and turn control reuse. Occupied plots and foreign territory are scored for each aircraft. Larger ranges use the normal rectangle.

The single-player AI may choose different missions. Skipping losing safety probes and changing naval candidate order can change subsequent random draws.

Run `python3 -B Test/TacticalSearch/test.py --before f639637` from the repository root. This compiles the decision loops against deterministic C++ fixtures for both revisions. The fixture uses an open 64 × 64 map, controlled rolls and simulated route outcomes. Counts cover route requests, network comparisons, candidates entering the scoring loops or airbase plot reads including cache construction. Candidate counts exclude mask traversal and index setup. The landing comparison covers candidate selection up to the cargo checks. The tests do not measure an in-game turn or predict elapsed time on a save.
