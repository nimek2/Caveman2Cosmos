# Plot processing in Smart Map Processing

Build the Windows DLL from the branch and install the matching BUG configuration, Python and GameText files. Enable **BUG → General → Misc → Smart Map Processing**. It defaults to off and takes effect at the next round boundary on Earth in single player. Advanced Start, simultaneous turns, multiplayer and World Builder are excluded. No plot index, pointer or task queue is saved.

## What runs each turn

The first pass starts with every plot active. A neutral plot can leave the turn mask only if it has no unit, city, improvement, damage, bombardment, pending claim, culture or current/previous influence and cannot draw for growth or disappearance. The loop reads the current mask in plot order. A change can reactivate a later plot immediately. A plot already processed waits until its next turn.

Growth candidates come from autonomous features and the four cardinal neighbors, filtered by terrain and sorted in XML order. The original feasibility checks, modifiers, draw and disappearance rules still run. An unworked improvement with no possible discovery still draws its random start index. Culture decay visits positive entries in player order. The current owner wins a tie followed by the lowest player ID. Empty plots skip unit validation.

## Existing controls

| Option | Work reused or avoided |
| --- | --- |
| 4. Adaptive AI Management | Area and team terrain and feature counts, shared land borders, one city-radius pass for all resources and local updates after each city-site choice. Also available under option 6. |
| 5. Smart Unit Processing | Occupied plots for hostile ships, enemy counts and warnings. War evaluation counts attackers in one pass across all areas. |
| 6. Smart Map Processing | Ownership, bonus, visibility, coastline and area filters for AI and Python events, flag refreshes, local plot groups, map trades, naval unloading, pillaging and unit relocation. |
| 8. Smart Pathfinding | Reachable blockade tiles in plot order, optimistic approach tests for coast landings through connected seas and a distance lower bound for relocation. |
| 7. Smart Task Management | Persistent city and fort membership with fresh demand each round. Air bases include improvements acting as cities. Access is checked live. |

Area counts reflect changes to terrain, features and exploration during the round. Border rows count a tile once per adjacent player or team. Ownership changes invalidate the affected rows. A topology change drops area membership and coastline data. Team changes drop border rows. Event scripts retain their original predicates and fallback on older DLLs. Global warming retains its full sequence of draws.

Option 6 keeps the full visibility reset. It clears shared masks once, gathers source plots during the reset and groups recon units by target in player and unit order. A source change during reconstruction returns the remaining range to a live scan. Loading keeps the original full rebuild.

## Verification

Run `python3 -B Test/SmartPlotProcessing/test.py` with g++ and Python 3. It compiles the DLL algorithms against small substitutes. The 23 × 15 wrapped fixture over 120 rounds gave the following results.

| Synthetic check | Off | On | Parity |
| --- | ---: | ---: | --- |
| Feature info accesses during growth and disappearance | 2,129,398 | 70,231 | 34,779 draws and all feature IDs |
| Calls to plot doTurn | 41,400 | 35,920 | 35,368 draws and owner, ownership duration, feature and bonus after each round |

The two fixtures use different workloads. They measure operations, not game turn time. The suite also compares border rows, coastlines, revealed counts, culture ties and site selection with full scans and checks sight-source ordering and the fallback. The 384-case integration matrix covers options 1–7.

For Windows validation, compare the same save and seed with the individual `SmartPlotProcessing` INI key off and on while keeping the other settings fixed. Check terrain growth across a wrap seam, new territorial claims, a canal city capture, shared visibility and recon, save/reload and a World Builder round trip. Profile turn time separately from the test counters.
