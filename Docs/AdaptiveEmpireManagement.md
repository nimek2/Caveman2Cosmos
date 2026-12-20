# Adaptive Empire Management

In **BUG Options → General → Misc**, [Adaptive AI Management](PerformanceOptions.md) controls both the city and empire schedules. It defaults to off and takes effect at the next round boundary. It can change AI decisions and random number consumption. The two schedules retain independent review dates.

It applies to living single-player major AI empires. Human slots, including disabled humans, NPCs and minor civilizations are excluded. The round switch also excludes multiplayer, simultaneous turns, World Builder and advanced start. Transient schedules and geographic estimates are cleared on reset or toggle. No fields are added to the save format.

## Scheduling

The scheduler compares successive observations and decisions. Stable results lengthen the period along a 1, 3, 5, 10, 15, 20, 25 turn ladder, bounded per task. A changed result resets the period. Each player and task gets a phase offset to spread work. The first review or a change of period can produce a shorter interval to reach that slot. Events can bring a review forward to its next normal call site.

| Work | Period in quiet turns | What remains live |
|---|---:|---|
| Budget optimization | 3–5 | Gold safety checks, direct deal changes, strike, imminent shortfall and financial trouble |
| Espionage weights | 5–10 | Spending still accrues each turn. A due weight review can bring budget work forward. |
| Peaceful diplomacy, resource and technology offers | 3–5 | Incoming offers, mandatory deal checks, war and financial trouble |
| Unit composition scan | 3–5 | City danger, combat, movement and defense. War forces a scan each turn. |
| Military and naval production roles | 5–10 | A changed role still marks the city's production choice dirty |
| Strategic resource values | 5–10 | Explicit invalidations, tech effects and changes in capital resource availability |
| Research valuations | 5–10 | A new tech is chosen immediately when needed, including overflow. An empty choice gets a fresh single-step attempt. |
| Potential war targets | 5–10 | Only geographic scores are reused. Power, attitude, war rolls, ongoing plans, eligibility and peace logic still run. |
| State religion | 10–20 | Conversion legality and timers |
| Civics | 15–25 | Revolution legality, timer updates, relevant discoveries and golden ages |
| Victory direction and religious victory plans | 10–20 | Launch checks run every turn |

Stable civic choices keep the long existing cooldown. Their first quiet interval is spread across 20–25 turns. Newly unlocked civic choices wake the review. Unrelated tech gains no longer reset the civic timer. City losses, shifts in capital, new contacts, growing local danger, war plans and financial shocks invalidate the relevant schedules. Strategic timing uses game turns.

Smart Turn Processing retains phase order. The first player has an updated danger grid at the start of the economy phase. Other players sample visible threats within two tiles of each city and include the normal decay of the previous value. This read leaves the grid untouched. Activation refreshes the tactical grid once before movement. When both options are active, only the empire schedule determines peaceful diplomacy and religion review dates. When empire management is off, the original Smart Turn Processing intervals still apply.

## Verification

Run `python Test/AdaptiveEmpireManagement/test.py` with Python 3 and g++. The fixture compiles the production scheduler and selected DLL control paths, including the military ranking loops. Stand-ins replace the engine, scoring algorithms, map, diplomacy and economy. It tests the branch's configured 40 player slots and a separate 50-slot fixture. The latter does not change the game's player limit.

For one simulated empire with 12 cities and 120 quiet turns, holding Smart Turn Processing off, the call counts were as follows.

| Calls | Off | On |
|---|---:|---:|
| Unit composition scans | 120 | 26 |
| Full budget reviews | 120 | 38 |
| Espionage weight reviews | 120 | 14 |
| Outgoing diplomacy reviews | 120 | 26 |
| State religion evaluations | 120 | 9 |
| Civic evaluations | 5 | 5 |
| Military and naval rank calls per city | 720 | 30 |
| Gold safety checks | 120 | 120 |
| Victory launch checks per victory type | 120 | 120 |

With Smart Turn Processing alone the same fixture makes 40 diplomacy reviews and 24 religion evaluations. With both enabled the counts are 26 and 9. A separate stress case sends a non-civic technology notification every turn and checks that it never forces a policy review.

These counts do not predict turn time. For a Sunlight benchmark, use the same save, renderer, CPU frequency, build and other settings. Measure both empire settings with Smart Turn Processing off and on. Compare mean and p95 turn time, military readiness, research gaps, financial crises, trades, war starts and conversions. Repeated short runs from the same position help separate timing changes from divergent AI choices.

## Adaptive settlement planning

On the Earth map, eligible AI players can retain found values and the shortlist of city sites between unit turns. An active settler or an empire without a city keeps the full review each turn. A settler in training caps the interval at 3–5 turns by player slot. Otherwise the first quiet interval is 15 turns and stable intervals can reach 30. A team or city-count change forces a full review. Starting locations, explicit recalculation requests and existing checks before founding retain their normal paths.

Changes to revealed terrain, known borders, cities and resources queue local work for the affected players. At the next unit turn, local scoring also restores the neighborhoods around previously selected sites so that old spacing penalties cannot accumulate. A decrease of an area's best score invalidates that area for the next request. The shortlist is ranked again on demand. A burst of 128 distinct changes triggers full invalidation.

Run `python Test/TurnIndexes/test.py` to check cadence, owner and team scope, a wrapped neighborhood, area maximum invalidation, exclusions and switching modes. The stable fixture requests five full invalidations over 120 rounds. Active settler checks still run each round. This scheduler can change settlement choices and timing.

## Settlement scoring

The empire schedule counts resource occurrences while scoring eligible plots in the city radius. A local array of at most 37 distinct IDs preserves first-copy weighting and the original total and unique resource penalties. The free culture check visits the player's existing free building counts and ignores zero counts and area-only grants. No new data persists between sites or turns.

Run `python3 -B Test/AdaptiveValuation/test.py` to compare 1,000 synthetic site inputs, including empty sites, repeated resources, 37 distinct resources, starting locations and free culture buildings. The test covers the changed scoring fragments. The empire scheduler and its exclusions are covered by `Test/AdaptiveEmpireManagement/test.py`.
