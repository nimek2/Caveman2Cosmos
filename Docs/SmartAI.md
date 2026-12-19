# Smart Pathfinding, Smart Garrison Management and Smart Transport Management

Rebuild the Windows game DLL and install the matching BUG and game text assets. The three independent checkboxes follow Smart Worker Management under BUG → General → Misc. All default to off. The game reads them at the next round on Earth in single player. Multiplayer, simultaneous turns, World Builder and Advanced Start are excluded. The policies apply to ordinary AI civilizations. Human players including disabled humans, NPCs, automated groups and cargo retain the usual selection logic. All three options can change AI decisions.

The tables are transient. Loading or changing maps clears them. A ship with a saved pickup mission can lose its reservation and the group may have to request pickup again.

## 9. Smart Pathfinding

The first query from a component labels it by walking the map's actual neighbor lists. Further queries reuse the labels. The two physical maps cover land and sea. Two more maps for the most recent worker team exclude hostile territory. Workers starting in hostile territory can still seek a way out. Open borders, movement restrictions, fog, danger and legal entry into ports still require the normal engine checks. The filter can admit an unreachable target.

Land routes can traverse sea tunnels. Sea routes can pass through cities, forts acting as cities and improvements that allow ships. Two diagonally adjacent water tiles separated by two land tiles require an explicit connection. Map changes invalidate the relevant labels. Groups that can move on all terrain and special endpoints defer to normal movement checks.

The option also passes turn limits into selected worker searches. A road or irrigation candidate must beat the current integer score. For a score of `10000 / (turns + 1)`, the largest winning distance is `10000 / (best + 1) - 1`. The worker job index from option 8 uses the same geographic test when both options are enabled.

## 10. Smart Garrison Management

The first remote search of the round indexes cities and forts in one map pass. Each owner publishes requests as needed and refreshes affected posts when units enter or leave, ownership changes or the city or improvement changes. Local guard checks still run first. Minimum garrisons, regular defense, military happiness and immediate danger influence demand. The board uses a snapshot of local needs. Nearby threats can change before the next refresh.

Defenders check incoming missions before requesting a path to a vacant post. Urgent vacancies receive a fourfold weight. Route limits shrink as the best score improves. The mission stores the destination post even when movement stops at the end of the current turn.

## 11. Smart Transport Management

A safe stranded land group at the coast can request pickup when its AI reaches a stranded check. Its head skips ordinary role planning while waiting. The group continues to check for danger, membership changes, movement, incompatible orders and cancellation. Topology and diplomatic changes schedule a fresh stranded check on the next passenger activation. Unassigned requests expire after four to six rounds, staggered by unit ID. Assigned requests expire after twelve rounds. The ship search uses the same twelve-turn ceiling.

Ships answering stranded calls examine their owner's requests. A live pickup mission reserves a passenger and its adjacent water tile. The mission validates the rendezvous again before remote boarding. One compatible ship loads at a time. Standard groups may split. Under Size Matters the entire group must fit on one ship. Regular city pickups and other naval operations keep their own logic. Inland units and roles which never reach a stranded check do not post requests.

## Tests and measurements

Run `python3 -B Test/SmartAI/test.py` using Python 3 and g++. It compiles the three policy implementations with small game substitutes and checks the BUG settings and reset hooks. The synthetic ocean test has 252 workers and 360 candidate tiles on a 144 × 96 map. The workers and targets are evenly distributed across three seas.

| Connection state | Candidate pairs accepted out of 90,720 | Adjacency lists visited |
| --- | ---: | ---: |
| Three isolated seas | 30,240 | 13,536 |
| City connects first two seas | 50,400 | 13,537 |
| Second crossing connects all three | 90,720 | 13,538 |
| City removed, second crossing remains | 50,400 | 13,537 |

The counts measure filter work on a constructed map. They cannot establish actual pathfinder calls or turn speed on Sunlight. The existing 384-case integration matrix covers options 1–7. Run the separate worker suite with `python3 -B Test/SmartWorkerManagement/test.py`.

For Windows playtesting, load the same save with fixed options 1–8 and compare all eight combinations of 9–11. Record median and slowest turn times, path calls, unfilled posts, stranded groups, waiting times and successful boardings. Verify a port capture and loss, war and peace, a broken tunnel, interrupted pickup, exact-fit Size Matters boarding and save/reload with a ship en route.
