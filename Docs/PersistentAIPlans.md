# Persistent AI Plans

Enable **BUG Options > General > Misc > Persistent AI Plans** immediately below **Smart Turn Processing**. It defaults to on. Each switch works independently. The DLL reads this preference once at the next world boundary. Use matching Assets and a clean DLL rebuild because CvUnitAI now has a transient member.

## What AI keeps

Each group head may remember one objective. The unit still runs its normal role selector, including higher-priority reactions. When the relevant search runs again, a valid plan can replace a fresh comparison of competing goals. Movement still uses the engine's pathfinder and mission system. A group with a queued mission stays on the existing path.

| Search | Maximum span including selection | Checks before reuse |
| --- | --- | --- |
| City defense | 5 turns | Single defender, same city and garrison assignment, still needed, no danger |
| Resource defense | 5 turns | Same bonus, improvement, ownership, value threshold, availability and safe step |
| Settler | 5 turns | Still on the site list, founding legal, sufficient escort, no reservation, safe route |
| Exploration | 3 turns | Same search range, remaining exploration value, mission target, competition and exposure |
| Worker relocation | 5 turns | Same city still needs workers. Select a legal build there with the normal local evaluator. |
| March on a city | 3 turns | Long-range attack-city selection outside a formal army. Check enemy, city identity, war, current path, front and visible force balance. |
| Retreat or nearest owned city | 3 turns | Smart Pathfinding checks the previous city first. Check ownership, city ID, movement, current danger, policy, connectivity and a fresh route. A better alternative can still win. |

A candidate expires on a missed turn, mode change, role change, different group ID or size, changed owner, team or map, or lack of progress on a moving objective. Validation failures return to normal selection. No negative result is cached. Paused or interrupted groups may therefore resume full evaluation sooner. Ordinary patrols pick adjacent steps and retain their normal planning.

The option excludes multiplayer, simultaneous turns, advanced start and WorldBuilder at the round boundary. It excludes human slots including disabled humans, automated groups, NPCs, cargo, pending contracts, groups waiting for another unit, active group attacks and forced splits. Injured heads can only retain a retreat plan. It does not store plots, city pointers or paths in the plan. Save format is unchanged. Loading a game discards hints and can change subsequent AI choices and random draws.

## Verification

Run `python3 Test/PersistentAIPlans/test.py` and `python3 Test/PhasedTurns/test.py` from the repository root. The first test compiles the actual plan methods, declarations and boundary condition against a mock game. It checks all seven kinds, time limits, resets, interrupt conditions and the BUG registration. It does not execute the full Windows DLL, pathfinder, Python engine or combat.

For an in-game test, launch with an optional log destination.

~~~bat
set "C2C_AI_PLAN_LOG=%TEMP%\c2c-plans.tsv"
set "C2C_TURN_TIMINGS=%TEMP%\c2c-times.tsv"
~~~

The plan log appends six tab-separated fields per category for the last completed enabled round. Fields are turn, category, lookup count, time- and identity-eligible candidates, validated selections, and newly stored goals. A validated selection does not guarantee a mission completed. Lookups start after any cheap role-specific filters. The timing log's mode column identifies Smart Turn Processing only. Use separate filenames for each combination.

Keep Smart Turn Processing fixed while comparing plans off and on. Repeat with Smart enabled, using fresh copies of the same save. Discard transition rounds. Check median and P95, city losses, workers reaching jobs, settlement quality and invalid targets after peace. The standalone tests do not predict a change in total turn time.
