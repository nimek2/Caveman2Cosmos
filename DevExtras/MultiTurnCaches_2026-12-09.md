# Sunlight: extending existing caches, 9 December 2026

Baseline source: `performanceFinal` merge `e98f8d094`, including master
`713f472b0`. Target: reduce the approximately 18-second Sunlight turn toward
9 seconds. This report distinguishes changes to calculation cost from
disabling a gameplay option.

## Changes

1. `02163633d`: retain the existing city culture-distance map between completed
   plot-culture passes when its exact effective inputs match. The comparison
   uses the native terrain-cost formula, river crossings, city tiles, culture
   range and border modes. Missing queries, explicit clears and loading revoke
   reuse. No second distance table or save-format field was added.
2. `a34295c5c`: use the existing bounded worker road-field cache for city-job
   bidding. The key now includes the search budget: existing route selectors
   retain 96 nodes, city jobs retain their original 512 nodes. Existing map,
   road, access, team, river and revelation invalidations remain authoritative.
3. `ea4cfb558`: extend the existing map ownership/resource index with raw
   unimproved bonuses, including unowned plots. Workers can prove an empty
   search and skip candidate evaluation. See correction `0fca63ae2` below:
   the original shared reachability construction must still run.
4. `c334ed109`: skip city searches for hurry orders when both XML hurry
   coefficients are zero. The native production formula is then identically
   zero. Capable units retain the original selection code.
5. `c2723b032`: retain bounded positive city-pair connection proofs in the
   existing trade topology cache. Its topology revision expires proofs after
   structural changes; endpoint eligibility is checked live. Negative and
   policy-transition queries keep the original implementation.
6. `e70c557c8`: extend the existing plot-stack invalidation lifetime with raw
   ownership evidence. Five enemy queries avoid rescanning an own garrison;
   foreign and mixed stacks still evaluate live predicates. Unit replacement,
   loading and list corrections invalidate the evidence. The extra byte uses
   existing alignment space: native x86 `sizeof(CvPlot)` remains 592 bytes.
7. `0fca63ae2`: preserve the original shared reachability-cache warming before
   returning from an indexed empty worker search. A false selector can change
   later candidate iteration/RNG if its cache side effects are omitted.
8. `69d909fd3` — **AI behavior change**: extend accepted civilian orders to
   ordinary worker city jobs. Continue one useful, legal and safe job before
   searching alternatives, for at most six turns. Group/type/ownership/target,
   build, reservations, city-count, financial and route safety changes wake the
   ordinary selection. Irrigation relays retain the old policy.
9. `b9872c7e8`: share the existing real land/sea travel graphs across players
   and teams with exactly equal friendly and wartime connector permissions.
   Build political rows once per team and existing invalidation epoch; reuse
   the same graph objects and connector watchers. Potential layers were already
   shared. Personal armies, fog and economic values are not shared by this code.
10. `cea303992` — **AI behavior change**: stagger proactive peaceful diplomacy
    every third turn by player. Keep existing-deal review and wartime contacts
    every turn. Independent peace/war planning and incoming human offers stay
    outside the cadence; proactive peaceful offers can be delayed two turns.
11. `9a782e912`: add global resource-ID-to-plot rows to the existing map
    ownership/resource cache using `AIPlotCandidateIndex`. Initialize in its
    existing single map pass. Discovery/depletion/replacement updates only the
    affected old/new resource rows; ownership, technology and improvements do
    not rebuild them. Reads can filter native reveal technology/forced reveal.
    `countOwnedBonuses` uses these rows with its original per-turn, city,
    ownership and Advanced Start revelation semantics.
12. `d6a7f07aa` — **AI behavior change**: war values use global resource rows
    and the existing indexed adjacent-land count instead of two full map scans.
    Unmined deposits still count; no extraction, improvement or connection is
    required. The deliberate policy change removes undiscovered resources from
    bonus-war value, matching the technology filter already used by plot-war
    objectives. Local strategic weights and live ownership remain unchanged.
13. `23016e402`: include the team AI declaration required by the native resource
    technology filter.
14. `2dd115d8e` — **AI behavior change**: defer the empire-wide best-unit cargo
    estimate until an actual transport passes the existing role index, loading,
    area, cargo and reservation gates. Resolve the original two-unit volume
    threshold at most once per attempt. This removes eager evaluation outside
    `AI_load`, including when no usable ship exists. No new cache was added.
    Skipped/delayed property expressions may change AI/RNG sequencing.
15. `6c211cab7`: read stored religion influence/presence before querying the
    existing trade-network connectivity cache. Zero-influence cities cannot
    spread that religion; absent religions cannot contribute to its decay.
    Keep formulas, city order, integer rounding and random draws unchanged.
16. `f1f0677bd`: match the base `CvUnit` virtual declaration to the deferred
    cargo-estimate signature. No virtual slot or object data field was added.

The four commits explicitly labeled **AI behavior change** intentionally affect
decisions and may change RNG and the subsequent simulation. Other commits intend
to preserve native results. No gameplay XML or save-format field was changed.

## Validation

- Actual culture functions: 294,375 map/query comparisons, 928,011 identical
  ordered relaxation updates. Of 60,000 simulated passes, 41,451 reused the
  existing map. Includes terrain/feature/road/team edits, wrapped and tiny maps,
  all border modes, external queries, reload-style clears and nested scratch.
- Existing road-cache fixture: 2,000 identical fields and guides; 2,000 builds
  became 400 in its stable-query workload. Additional checks cover mixed
  96/512-node budgets, invalidation, eviction and allocation reuse.
- Actual resource-cache methods: 43,584 player/map comparisons and 130,752
  worker preflight comparisons with full scans after 1,800 mutations on three
  maps. Ownership, neutral plots, improvements, bonus removal/restoration,
  technology rollback, team changes and regeneration are covered. A source
  audit confirms that the remaining worker selector is unchanged.
- Actual hurry selector plus production and legality formulas: 10,000 cases,
  identical return values and missions, 126,696 futile connectivity queries
  removed from the fixture.
- Trade-network graph oracle: 260,779 checks, including stable city-pair reuse,
  resource-only changes, broken/restored links, revelation and live endpoints.
- Actual stack enemy queries: 100,020 comparisons across ownership, teams,
  wars, visibility, hostility, death, loading and revision rollover. A further
  30,000 warm queries across 100 simulated unchanged turns perform no enemy
  predicate calls or unit lookups.
- Worker prefix/cache sequence model: 1,296 comparisons of extracted native
  entry code. The withdrawn pre-flood return changes cache state in 972 cases
  and later target/RNG in 33. The corrected ordering matches the original in
  all cases. This is a hash-container sequence model, not a complete game run.
- Civilian production continuations: 63 invalidation cases, safe execution,
  arrival and six-turn city-job expiry, plus the existing escort/route cases.
- Real political travel sharing: 30,000 cross-civilization warm queries with no
  additional map reads; asymmetric borders, war-only gates, vassals, connector
  edits and the previous multi-map/foreign endpoint lifecycle cases pass.
- Proactive diplomacy cadence: 10,800 immediate wartime checks, balanced player
  phases and one peaceful round per three turns. Existing-deal placement and
  independent peace evaluation are audited in source.
- Global resource rows and native `countOwnedBonuses`: 480,000 comparisons after
  5,000 discovery/depletion/replacement, ownership and revelation events. Known
  technologies, force reveal, Advanced Start and city counts match the original.
- Native war-value functions: 160,000 comparisons with full-map formulas after
  5,000 mutations. Plot objectives are identical. Bonus-war values match the
  independent full scan with the declared reveal policy; 36,370 cases explicitly
  demonstrate that intended policy difference.
- Deferred cargo estimate: 40,000 selections, 21,696 without any estimate and
  18,304 with exactly one. Explicit thresholds, loaded/carrying units, area
  rejection, many rejected ships and immediate availability changes pass.
- Both complete native religion-turn functions: 10,000 scenarios with identical
  spread, decay, buildings, event sequence and exact RNG arguments/seeds.
  Connectivity queries fall from 265,192 to 52,148 in this fixture.
- The older `LoadMissionCompletionRegression.py` fixture does not compile:
  its mocks lack `assaultTarget` and `AI_setMissionAI`. The extracted dispatch
  block is identical before/after the cargo change; this is a pre-existing
  fixture limitation, not a passing check.
- Clang 23.1.6 x86, legacy VC7.1 STL/CRT, SSE2 and Full LTO build passed.
  Private observers are absent from production source. The built candidate's
  553 ordinary production files were checked against the worktree after
  removing observer statements; the additional Python observer bindings are
  isolated in the build copy.

## Measurements

Established original C2C/performanceFinal Sunlight T3622 input, SHA-256
`0e452d94b1bf191f47b3ab323a14bb06af84c37e46dbff68f540a366a57d9e1c`.
The input is copied unchanged; it is not a RouteRev workload. Private isolated
BtS installation, serial turns, Fluid and background workers disabled,
full-map mode, Clang 23 Full LTO O2/SSE2 without PGO, unlocked CPU clocks.

Initial six-turn checks exclude two warm-up turns:

| Configuration | Mean measured turn |
|---|---:|
| Baseline, Hide and Seek enabled | 19.072464 s |
| Baseline, Hide and Seek disabled | 15.466736 s |
| First three cache changes, Hide and Seek disabled | 15.061865 s |

The first three changes matched all seven recorded player/unit/city/RNG
boundaries. The 2.618% difference is a short diagnostic result, not a final
performance estimate. That pair had nine extra private timers in the candidate;
the longer comparison uses the same 225 timers in both builds.

Hide and Seek was disabled only in the private runtime before full modifier
recalculation, as authorized. Disabling it changes gameplay and produces a
different simulation from the enabled run; its timing difference is not a
cache speedup. The original save was not overwritten.

The interrupted control retained 116 complete turns (114 measured after two
warm-ups) and 117 detailed state/RNG boundaries. The user explicitly requested
no control rerun. Its complete data and restoration receipt were audited and
accepted in `control-off-120b/partial-reference.json`.

The first five-change candidate stopped at its first recorded difference on
turn 3659, after 37 turns. Boundaries through turn 3658 match. On the matching
34 measured turns (samples 3 through 36), the means are 15.837225 seconds for
control and 15.584450 seconds for candidate: 0.252775 seconds / 1.596% shorter.
This is a provisional matching-prefix result for the withdrawn worker shortcut,
not a validated speed claim for the corrected implementation. The first
difference includes Soren RNG; the complete evidence is retained in
`first-divergence.json` and `final-off-116`. The private runtime was restored.

Correction `0fca63ae2` addresses a reproduced cache-sequence defect. Its in-game
short comparison with the additional stack optimization matched all seven
recorded boundaries: four measured turns averaged 16.000170 -> 14.661514 seconds
(8.367% shorter). This has 231 private timers in the candidate versus 225 in
control and is a short diagnostic, not the final performance estimate.

The city-order policy diagnostic averaged 14.089538 seconds over four measured
turns. As expected, recorded state/RNG differs from turn 3624 onward. Its timing
cannot establish a pure cache speedup because the simulation has changed.

The full 116-turn candidate includes changes 1–13 and reuses the retained
control: **114 measured turns average 15.763079 -> 14.233181 seconds**, a
1.529898-second / **9.706%** throughput reduction. Median/max and complete
profiles are in `final-comparison.json`. Options and the initial detailed
boundary match. All 116 later recorded boundaries differ, starting at T3623;
intentional AI changes make this a changed-simulation throughput comparison,
not a pure causal cache speedup. The original input is unchanged and all 72
private runtime files were restored.

The final build, including changes 14–16, completed a separate 24-turn run:
**22 measured turns average 15.845246 -> 10.704961 seconds**, a
5.140284-second / **32.441%** throughput reduction against the same 22-turn
prefix of the retained control. Median changes 15.718666 -> 10.403221 seconds;
maximum changes 18.900177 -> 15.363098 seconds. The earlier 13-change candidate
averaged 13.418224 seconds on that prefix. These are single-run comparisons of
intentionally different AI trajectories, not an isolated causal estimate for
each optimization, and the shorter final run is not the 114-turn estimate above.

The final candidate has 243 private timing metrics versus 225 in control;
the 116-turn candidate had 240. Extra observers add some measurement overhead.
Both measured configurations disable Hide and Seek. The final native build
verified all 553 ordinary production files, exact DLL hash, x86/LAA and legacy
CRT compatibility. No PGO or CPU clock lock was used. Final DLL SHA-256:
`447c5faf25dce463ae44203873428782d17ff1c759293a6de030f199ecc9b275`.

All 25 final detailed boundaries were retained. The initial boundary and options
match; later state/RNG differs from T3623 as explicitly permitted. The input
save remains unchanged and all 72 private-runtime files were restored.
Compilation ran after the long measurement ended, before the final run.
**The 9-second target has not been reached.**

In the final short series, worker AI averages 0.226241 seconds inclusive and
0.001135 seconds exclusive; religion averages 0.114997 seconds. The remaining
best-unit cargo estimates are 0.267911 seconds across 104 calls, mostly in sea
decisions. Largest remaining exclusive scopes include path generation
1.381992 seconds, city turn work 0.512052, best-unit AI 0.483946 and diplomacy
0.416021. Nested timings overlap and must not be added.

The stored long control's largest measured costs per turn are worker AI
2.169 seconds inclusive (1.913 seconds exclusive), native path generation
1.493 seconds, culture relaxation 0.838 seconds and religion 0.634 seconds.
`AI_guardCity` is 0.392 seconds inclusive across about 4,560 calls; its nested
attack searches account for 0.287 seconds. These inclusive costs overlap and
must not be added. `AI_anyAttack` scans a local rectangle, not the whole map.

Existing defense-need, garrison commitment and civilian-order caches were
reviewed. A general settled-garrison skip would also affect upgrades, contracts
and sorties; that broader policy was not introduced. Ownership evidence removes
repeated pure-predicate scans. The explicitly marked worker policy extends the
existing order cache rather than introducing another order-state mechanism.

## Building economy investigation

The current code already has global XML building definitions, technology-driven
building modifiers, incremental `processBuilding(+1/-1)` effects, city commerce
dirty flags and player totals updated by the difference. `processTech` also
applies changes at the technology event. A second global technology-only cache
would duplicate part of that machinery and omit local conditions.

A confirmed remaining full sum is `CvCity::updateBuildingCommerce`: it sums
the city's owned buildings after building/corporation/commerce changes and via
`CvGame::setGameTurn`. The latter includes age-based commerce doubling.
Contributions also depend on activation/religion, state religion, global
religion/corporation counts, and orbital infrastructure/population. The next
useful extension would retain the existing sum, update changed contributions
and revisit only time-sensitive/dynamic contributions, with those dependencies
covered. That broader change has not been implemented or assigned an unmeasured
speedup in this series.

Religion already queries the same `TradeNetworkViews` store as route tiers:
physical threshold 0 includes the complete trade graph. Land-only thresholds
1–11 cannot replace it because river/sea connectivity must remain supported.
The city-pair proof extension above reuses positive answers across turns.

## Evidence and retained inputs

The ignored directory `Build/MultiTurnCaches_2026-12-09` holds source/build
manifests, the exact candidate patch, native-check outputs, private DLL/PDBs,
benchmark controllers, timing/profile tables, recorded state boundaries and
runtime-restoration receipts. `code-identity.json` identifies the commits
and source/asset trees. `build-verification.json` verifies the candidate bytes.

`control-off-120` was retired before measurement because staging selected the
retained 216-timer DLL while its replacement was still linking. It is marked
`EXCLUDED.txt`; the private runtime was restored. The replacement campaign
waited for the verified candidate build before starting autoplay. The five-change
DLL, manifest and verification are retained separately under `cache5-native`.

Seven duplicate copies of our own diagnostic billboard logs were removed only
after byte-hash verification against retained copies, freeing 273,218,002 bytes.
The cleanup receipt lists both paths. No user saves, screenshots or previous
reports were deleted. Master and the live installation were not modified.
