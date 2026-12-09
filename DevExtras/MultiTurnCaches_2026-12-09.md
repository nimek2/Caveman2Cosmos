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

## Continuation: shared scans and repeated planning

Continued from the retained measurements; the original control was **not run
again**. The following series each have a separate commit on performanceFinal:

| Commit | Change | AI/gameplay policy change |
|---|---|---|
| `fdbfc9e1d` | Lazy capture and requested observer rows in the existing diplomacy deal index | No |
| `f6fbc94e7` | Retain the existing city population-growth accumulator until contributing buildings change | No |
| `21bac13c8` | Reuse the existing city trainability cache as a candidate list | No |
| `43fc6aede` | Share raw attack candidate scans by tile/range across groups; keep visibility and legality live | No |
| `5b7642306` | Retain failed city role selections for the current turn in the existing best-unit cache | **Yes:** newly available units can wait until the existing clear or next turn |
| `efa5e31f1` | Retain cargo planning estimates in the existing per-player capability cache | **Yes:** estimates may remain until its next clear; real loading checks remain live |
| `e59394d7b` | Read participant deal IDs from the existing diplomacy snapshot rather than scan all world deals for every pair | No |
| `87afd1999` | Bound merchant trade path searches using the strict best-score limit | **Yes:** changed path search/cache warming can change later AI/RNG |
| `6a32dbe20` | Expand the existing global bonus/unit XML catalog with UnitAI-role rows, shared by city/player selectors | **Yes:** omit property-expression side effects for zero-value XML-ineligible roles |
| `5d8d52dc5` | Add validated slot hints to the existing danger LRU, preserving its exact replacement order | No |
| `98bf0a166` | Expand the existing per-call sight geometry buffer into bounded reuse across units/groups | No |
| `22892fdf1` | Reuse accepted commerce sliders between three-turn reviews during stable peace | **Yes:** routine spending priorities may respond up to two turns later; emergencies remain immediate |
| `496149419` | Reaffirm existing settled city-garrison orders between three-turn reviews | **Yes:** routine redeployment/upgrade travel may wait up to two turns; danger, damage and changed missions remain live |
| `60710cdea` | Extend the same global unit catalog with conscription candidates and reject losing scores before eligibility | **Yes:** omit trainability-expression/callback side effects for zero-value or noncompetitive types |
| `c333b21c2` | Reuse the larger computed sight envelope for shorter-sighted members; extend only the outer ring for a larger range | No |
| `cd42c875b` | Populate the existing technology-source count buffer on its first requested exchange | **Yes:** newer snapshot and omitted eligibility callbacks can change AI/RNG progression |
| `9c3eb24e0` | Apply map review multiplier 2 to the shared diplomacy interval 3 | **Yes:** AI-initiated map valuation/eligibility/random attempts and exchange run every six staggered turns |
| `26da3692b` | Extend the existing attack candidate cache with globally shared plot/unit-ID rows and sparse spatial columns | **Yes, experiment; withdrawn by `7e65378ba`:** publish positions after each civilization finishes moving; new arrivals and new city/fort target sites can wait until that boundary |

City trainability is cached mostly during the city turn; outside that phase the
adapter correctly falls back. The actual profile found only about 94 usable
cached candidate requests out of 1,424 eligible misses per turn, motivating the
global immutable role index. Role rows follow the selected XML variants and all
existing catalog reset/replacement hooks; no civilization-specific copy is made.
Asynchronous and negative-property criteria retain their full city traversal.

The native game shares visibility by team. Attack candidate membership caches
only occupied tiles, cities and potential forts in native rectangle order.
Unit-specific hostility, target class, mobility and odds remain live. Selection
group membership changes do not invalidate this raw tile list.

Sight geometry reuse is independent of membership too. Origin, range, map and
the team's extra water sight determine the key. Each unit still performs its
native visibility/spotting counter updates, intensity calculation and callbacks;
changing membership never removes a unit's sight contribution. Plot, terrain,
feature, improvement, reload and XML changes invalidate before and after their
callbacks. Nested scans/callbacks revalidate each cell. Aircraft retain their
native behavior; unusually large ranges retain the previous local buffer.

## Continuation measurements

All completed continuation runs use 24 turns / 22 measured turns after two
warmups, the same Sunlight input and private Hide and Seek setting. These are
separate single runs; **9 seconds has not yet been demonstrated**.

| Candidate | Source through | Mean measured turn | Recorded boundaries versus old final |
|---|---|---:|---|
| Retained `final-cargo-estimate-24` | `f1f0677bd` | 10.704961 s | Reference |
| `final-cache-next-24` | `21bac13c8` | 10.949405 s | All 25 state/RNG boundaries identical |
| `final-shared-scan-24` | `43fc6aede` | 10.690133 s | All 25 state/RNG boundaries identical |
| `final-orders-24` | `87afd1999` | 10.731476 s | First difference T3624, intentional policy changes |
| `final-vision-24b` | `98bf0a166` | 10.081988 s | First difference T3627 versus orders, XML-role expression policy |
| `final-plans-24` | `60710cdea` | 10.302701 s | First difference T3623 versus vision, intentional policy changes |
| `final-plans-lean-24` | Same DLL as plans | 10.353322 s | All 25 state/RNG boundaries identical to full observers |
| `final-map-review-24` | `9c3eb24e0` | 10.840279 s | First difference T3623 versus plans, intentional policy changes |
| `final-positions-24` (withdrawn experiment) | `26da3692b` | 11.664047 s | First difference T3624 versus map-review, intentional policy changes |

The first pure-cache continuation had an extra high-frequency observer around
`FlushCanConstructCache` (about 1.2 million calls per turn). It was disabled in
later builds. The 10.69 versus 10.70 result is effectively noise, not evidence
of a meaningful whole-turn gain. Observer sets expanded from 243 old-final
names to 255, 263 and 267 respectively; nested timings overlap.

In `final-orders-24`, participant deal review and merchant route bounds reduce
their focused costs, but the whole-turn mean remains approximately unchanged.
Largest exclusive scopes include path generation 1.325 s, city turn work
0.570 s, plot-group updates 0.456 s, city unit selection scan 0.426 s, adjacent
sight 0.370 s, commerce planning 0.321 s and diplomacy 0.260 s. Cargo best-unit
selection is about 0.103 s over 41 calls. These timings motivate the next role
catalog, danger lookup and geometry series; no unmeasured gain is assigned.

All completed continuation runs restored 72 private-runtime files, retained
their snapshots/reports and left the original save hash unchanged. Build/source
identities and matching DLL/PDB artifacts are retained in `cache-next-native`,
`shared-scan-native`, `orders-native` and each run directory. The new geometry
series completed after the observer-table correction described below. The
vision build verifies 554 ordinary production files, including the added shared
geometry header. Its mean is 6.052% shorter than orders; trajectories differ,
so the full change cannot be attributed to pure cache work alone. Focused
inclusive timings change approximately: city unit scan 0.427 -> 0.185 s,
player best-unit scan 0.103 -> 0.0017 s, adjacent sight 0.378 -> 0.308 s and
exposure checks 0.204 -> 0.149 s. The remaining city draft assessment was
identified at 0.179 s, motivating the conscription catalog extension.

The next three-series build (`60710cdea`) passed the same full native
verification. Measurements compare full diagnostics with the preceding
vision run, then the same DLL/source with only the two outer native timers
active. The latter checks the cost of roughly one million private observer
scopes per turn and preserves identical state/RNG boundaries to the full run.
No production game rule depends on observer mode; the Windows wall timer and
detailed boundary snapshots remain active in both cases.

The full/lean observer comparison found no measurable whole-turn improvement:
10.302701 -> 10.353322 s, within run variance. The plans series reduces native
draft work to about 0.017 s, but changes the AI trajectory and increases path
and diplomacy work, leaving the whole-turn mean above the prior best 10.08 s.

The `cd42c875b` 24-turn candidate was interrupted by disk exhaustion while
writing the detailed boundary after the twentieth completed turn. It is marked
`INCOMPLETE.txt`; all files, including the partial final snapshot, remain.
Twenty-one timer rows were written, but only the first twenty turns have intact
boundary evidence. It is **not** counted as a completed 24-turn result.

Two short diagnostic runs on that same production source add observers only:
`final-diplo-phase-08` and `final-diplo-detail-08`, each eight turns / six measured.
Each preserves all nine recorded state/RNG boundaries versus its matching
retained prefix. Their short-prefix means must not be compared as 22-turn
performance results. Detailed profiling identifies the map exchange block at
about **0.733 s**, while `AI_mapTradeVal` itself averages only **0.000286 s**
(0.33 calls per turn). Most cost is repeated map copying, not valuation.
Resource exchange is about 0.123 s; war-payment/alliance categories together
about 0.180 s. The lazy technology-source buffer is only about 0.0016 s, so it
was not the substantial remaining diplomacy cost.

At the user's request, map reviews now use `diplomacyReviewInterval = 3` and
`mapReviewMultiplier = 2`, producing six turns. The shared divisor ensures a
map review is also a normal peacetime diplomacy turn; no 3/5-calendar overlap
or new persistent price cache is introduced. Original map-offer construction
and longer human contact delays remain unchanged. Incoming/public trade
legality is still live. Commit `9c3eb24e0` explicitly labels this as an AI
behavior change.

The updated native run completed 24 turns / 22 measured: mean **10.840279 s**,
median 10.571022 s, maximum 12.335342 s. This is 5.218% slower than the retained
plans run (10.302701 s); the best completed mean remains **10.081988 s**.
There is no demonstrated whole-turn improvement from this series. The measured
map block is now 0.000019 s over 198.1 entries per turn, with no map valuations
in this run, versus 0.733 s in the earlier six-sample diagnostic. Those cohorts
and AI trajectories differ, so this is not an isolated estimate of savings.
Total diplomacy is 0.498 s; other work, including city turns and sight, grew.
Recorded state/RNG boundaries first differ at T3623 versus plans, as permitted
for the explicitly labeled AI policies. All options match. The original save
is unchanged, and all 72 private-runtime files were restored. The original
control was not rerun.

The completed build verifies 554 ordinary production files and x86/LAA/VC7.1
runtime identity. Production source tree:
`821db43fe6ef8d6764e850d56be904cfe1abc45e`.
Measured DLL SHA-256:
`8546898d3e7622de4f21c581c9e1856451f00167463cb0fb3552007bcecd50cd`.
Detailed results remain in `Build/MultiTurnCaches_2026-12-09/` under
`final-map-review-24`, `map-review-comparison.json` and `build-verification.json`.

## Final experiment: published unit positions

**Measured, then withdrawn from current performanceFinal by `7e65378ba`.** The
experimental implementation remains in commit `26da3692b` and its build and
measurement artifacts are retained. Current production source is identical to
the six-turn map candidate `9c3eb24e0`; the map policy and earlier cache work
remain. No original control or additional candidate run was needed to restore
that exact source tree.

The native `CvPlot::m_units` already indexes every plot's units. The experiment
copies those IDs into the existing `AttackCandidatePlots` cache, with sparse
columns for occupied plots, cities and potential forts. Local attack preflights
query those columns in the native x-outer/y-inner order instead of probing each
neighboring plot. The existing bounded origin/range entries share the result
across groups and are not invalidated by every movement. This replaces the raw
rectangle scan for the attack preflight; other neighborhood scans remain.

Each initialized map is captured on first use, then refreshed once when a
civilization finishes its movement, before the next civilization activates.
During that civilization's moves, fog, native unit detection, hostility,
target-class checks, group mobility, entry/attack legality and odds stay live.
Only IDs are retained; dead, missing, captured and moved-away entries are
rejected. New arrivals may remain absent until the next publication. Newly
created city/fort target sites can also wait. These are intentional AI behavior
changes, explicitly marked in the experiment commit. Actual combat execution
still uses the native live world. Simultaneous player/team turns fall back to
the previous live candidate cache. Map release, plot reset and loading clear
the published rows. No saved fields or native CvPlot/CvCity layouts change.

Verification passes 21,009 actual index/adapter contracts: clipped and wrapped
maps, tiny-map repeated visits, exact order, empty cities/forts, live fog and
detection, zero warm native list reads, frozen movement, publication boundaries,
dead/missing/captured IDs, map separation/reset and concurrent-turn fallback.
The existing 48,000 shared-range and 48,000 full live-preflight comparisons
also pass. The x86 native build verifies all 554 ordinary production files,
LAA, legacy runtime imports and exact source identity. Private instrumentation
has 315 metric names / 318 sites, including capture, spatial lookup and live
snapshot filtering. Production source tree:
`45ef756212fa97d36ff479057fcb05ed76a127fb`.
Measured DLL SHA-256:
`dfd7fded2e748954b01175891fb58d8d64b0782e1b43f4ea25317f530cf48dfe`.
The run completed 24 turns / 22 measured: mean **11.664047 s**, median
11.420132 s, maximum 14.007355 s. The retained map-review reference mean is
10.840279 s, so this run is 7.599% slower. Initial T3622 and T3623 state/RNG
boundaries match; divergence begins at T3624. Options match, the source save
remains unchanged, and all 72 private-runtime files were restored. AI trajectories
differ, so the whole-turn increase cannot be attributed entirely to index cost.

Focused means explain why this full-copy implementation was withdrawn:

| Scope | Before | Experiment |
|---|---:|---:|
| Complete attack preflight | 0.055374 s / 2,500.6 calls | 0.056920 s / 2,832.5 calls |
| Publish all unit-position rows | None | 0.072014 s / 42 publications |
| Sparse target lookup (nested in preflight) | None | 0.002668 s |
| Snapshot unit filtering (nested in preflight) | None | 0.004307 s |

Publication alone costs more than the entire prior preflight, while the new
preflight still incurs its normal live checks. There is no demonstrated net
benefit. The best completed overall mean remains **10.081988 s**, and the
current retained source's latest measurement is **10.840279 s**. Nine seconds
has not been reached.

The benchmark retains its established disabled world/fauna worker settings.
The separate deferred NPC path commits its movements in
`FaunaMultitask::finishRound`, after those players deactivate. This prototype's
publication hook would also need to follow that batch commit before broader use;
that path was not exercised or claimed as verified by this serial experiment.

Results are retained under `final-positions-24` and `positions-comparison.json`.
Its exact compiled source remains under `final/source`; its DLL/PDB and verified
identity remain under `final/native` and `code-identity.json`. The selected
retained production DLL is instead `map-review-native/CvGameCoreDLL.dll`, with
its own matching source identity and earlier completed measurement. The explicit
selection is recorded in `selected-native.json`.

## Continuation targeted verification

- Diplomacy: 416,160 independent index comparisons; lazy unused scopes, requested
  rows, copied participant IDs surviving cancellations and 120 changed worlds.
- Growth: 16,000 actual rebuilds with identical float bits, 13,485 unchanged
  reuses; building probes 96,000,000 -> 2,055,921. Native x86 `sizeof(CvCity)`
  remains 2,432 bytes; no serialized field was added.
- Attack scans: 48,000 shared range comparisons plus 48,000 complete preflight
  comparisons, including live membership, visibility, forts and mobility.
- Empty choices: 1,000 turns, repeated empty scans 30,000 -> 1,000; expiry,
  availability, rejected-positive replacement and async/property bypasses.
- Cargo estimates: 500,000 multi-map queries -> 7,000 full selections;
  disjoint builder keys and the existing builder witness contracts verified.
- Merchant trade: 20,000 complete selectors, exact modeled winners/ties,
  thresholds and arrival/safety behavior; route queries 322,421 -> 270,650.
- XML roles: 276,288 actual catalog queries, same-count replacements, empty
  definitions and native order; 12,000 actual city selector comparisons retained
  winners/values/ties and both RNG streams for the deterministic fixture.
  Another 34,500 actual player selectors retained winners/ties through live
  availability changes, including empty and XML-undefined roles.
- Extended role/draft catalog: 287,808 actual catalog queries, 34,500 player
  selections and 2,994 draft selections; same winners/ties under deterministic
  eligibility, including changing availability. Draft eligibility calls
  590,583 -> 36,097. Omitted callback side effects are explicitly permitted
  policy changes, not claimed to be deterministic equivalence in every mod.
- Commerce: 4,724 actual gate contracts cover staggered review, immediate war,
  research, culture, golden-age and finance handling, 64-bit gold forecasts and
  live gold-safety verification; the full existing planner after the gate is
  byte-identical. The existing sliders themselves hold the accepted plan.
- Stationed guards: 318 actual gate contracts cover accepted singleton land
  orders, immediate danger/damage/ownership/mission handling and reaffirmation
  before skip. The prior status/construction/property prefix and subsequent
  full planner are unchanged. No additional per-unit state was introduced.
- Danger hints: 500,000 real lookup comparisons retain exact results, internal
  calls, hits, every LRU entry, eviction order and reset behavior.
- Sight: 20,000 full update comparisons retain every event/intensity and live
  terrain callback; rays 3,380,622 -> 1,651,317 in that controlled fixture.
  Another unit on the same tile reuses geometry with zero warm ray evaluations.
  Also verified 5,000 collision, map, team-water and nested invalidation cases.
- Wider sight envelopes: the same full event oracle also verifies zero warm
  ray evaluations for shorter ranges, retained inner cells after expansion,
  departures, map/team switches and reentrant invalidation.
- Lazy technology sources: 6,000 actual-buffer contracts retain native counts
  and iteration order, one build for 30/40 repeated or empty queries, and zero
  unused queries; 552,626 eager calls omitted in unused test buffers. The
  existing 10,800 diplomacy cadence checks also pass.
- Map cadence: 4,328 actual handler contracts verify six turns in peace and war,
  balanced phases across 36 civilizations, no off-turn RNG/eligibility/value/
  exchange work, and byte-identical original offer/timer body. Existing 10,800
  diplomacy cadence cases still pass. Wounded-garrison recovery also retains
  its 512,000 actual branch contracts after the retained-garrison policy.

Two older standalone fixtures fail due to pre-existing missing mocks
(`TerritoryIncursions::intruderAt` and legacy mission mocks). The new full attack
preflight and relevant native build checks cover this series. An attempted
legacy standalone CRT link was not counted as a passed native DLL check; the
production DLL retains its separately verified VC7.1 ABI build path.

Five superseded private-build PDB files were removed after recording their
absolute paths, lengths and hashes, freeing 562,581,504 bytes. Their DLLs,
manifests and reports remain. This cleanup did not delete saves or screenshots.

The first `final-vision-24` launch was deliberately stopped before measurement:
six added observer names lacked their stage-table entries. It is excluded and
retained with its explanation. The private runtime was restored after waiting
for the stopped process to release the DLL. Only the private observer binding
needed recompilation; production files did not change. The corrected table is
checked for equal name/stage counts before the replacement run `vision-24b`.

Additionally, 63 obsolete object files from our private control build were
removed after recording hashes, freeing 254,477,272 bytes. The control's DLL,
matching PDB, source, reports, timing logs and snapshots remain. None of these
objects was referenced by the current candidate link response; the original
control was not rebuilt or rerun.

After the disk interruption, three additional obsolete private-build PDBs were
removed with path/length/hash receipts (338,305,024 bytes); their DLLs, source
identities and reports remain. The control and current DLL/PDB pair were kept.
Eighteen duplicate private diagnostic logs were removed only after matching
hashes against retained copies (245,470,022 bytes). Reports and snapshots were
then compressed in place with NTFS; their paths and every byte were verified
unchanged by SHA-256. No user save, image or report was deleted. The interrupted
private runtime was restored (72 files). Controllers now check at least 1 GiB
free before staging and restore the runtime before optional log copying.

For the final experiment, three more obsolete private PDBs (`phase-native`,
`lazy-native`, `detail-native`) were removed with path/hash receipts, freeing
338,378,752 bytes. Their DLLs and reports remain. The map-review measurements
and retained DLL/PDB were compressed in place with unchanged SHA-256 hashes.
No user save, image or report was deleted.

## Follow-up: logs, candidates and ten-turn religion reviews

The completed `final-economy-routes-24e` run measured 22 turns after two warm-up
turns: **10.891359 s** mean, versus the retained map-review run's **10.840279 s**.
This does not demonstrate a whole-turn improvement. Gameplay/RNG first diverged
at turn 3623; game options matched. The compatible Sunlight input SHA-256 remains
`0e452d94b1bf191f47b3ab323a14bb06af84c37e46dbff68f540a366a57d9e1c`.
The original control was not rerun.

That candidate includes commits `7db7bccba` (reuse commerce plans during war)
and `47d7c20d4` (defer settlement paths until specialist eligibility). Commits
`a2770c2ff` (debug-only billboard/calendar trace logging) and `7fda1bc24`
(three-turn proactive wartime diplomacy) have a completed, verified private
native DLL, but no in-game measurement. At the user's request, no further game
was launched while analyzing the retained logs.

### Implemented at the user's explicit request: religion review every ten turns

**AI behavior change.** `CvPlayerAI::AI_doReligion` now reuses its existing,
serialized religion timer and the same `CIVIC_CHANGE_DELAY` constant as civics
(currently ten turns). The counters remain separate. The timer is reset on
every due review, including unchanged or currently illegal conversions; the
legality scan is also skipped between reviews. A countdown reaching zero runs
the review on that turn, matching the civic timer's semantics.

This also replaces the former fifteen-turn/special no-anarchy post-conversion
AI delay with the ten-turn review interval. Existing saved countdowns run down
normally before the new interval takes effect. New conversion opportunities
may wait up to nine turns. Native conversion legality, the game's conversion
cooldown, religion spread/decay and human conversion controls are unchanged.

`Test/ReligionReviewCadenceRegression.py` executes the complete production AI
religion function plus the actual `canChangeReligion` and `canConvert` functions
with controlled player state. **9,906 checks passed**, covering unchanged and
blocked decisions, existing countdowns, NPCs, newly preferred religions and
conversion legality. No new full DLL build or in-game timing is claimed for
this change. The last measured AI religion cost was **0.155999 s self/turn**;
it is a cost pool, not a measured saving.

### Remaining proposals: not implemented or benchmarked

Costs below come from the completed economy/routes run. Self times avoid
double-counting nested profiled calls; the path figure is a separate global
pool and must not be added to its callers. Exact independent proposed diffs
against `7fda1bc24` are retained under
`Build/MultiTurnCaches_2026-12-09/proposals` in the main workspace.

| Candidate | Observed cost per turn | Existing mechanism and gameplay effect |
| --- | ---: | --- |
| Building scores | 0.259554 + 0.140781 s self | Retain both existing city score caches between three-turn reviews instead of clearing them each turn. Changes AI priorities; scores can be stale for two turns. Other invalidations remain. Normal construction eligibility still uses its live checks. Diff 03. |
| Citizen assignment | 0.226682 s self; 329.5 calls | Use existing `AI_updateAssignWork` dirty gate between three-turn full reviews; retain current human cadence. Dirty cities still recalculate immediately. Untracked strategic changes can take two turns to influence assignment. Dirty frequency limits actual savings. Diff 01. |
| Worker demand | 0.098293 s self; 381.5 calls | Retain existing `m_iWorkersNeeded` between three-turn reviews. Changes worker production/allocation priorities; new demand can wait two turns. Worker movement danger checks remain live. Diff 06. |
| Civic reviews | 0.205180 s self | Already has a ten-turn timer; it is incorrect to assume the full calculation always runs. Coalescing urgent resets into three-turn phases is a further AI behavior change and may delay civic responses to war/technology. Lower priority. Diff 04. |
| Economic publication | `updatePlotGroup`: 0.684954 s | Extend existing `EconomicUpdateBatch` across each player's city-turn loop. This defers eager all-player bonus publication; explicit observer refreshes remain live. Resource/building callback ordering may change game state. The profiled plot-group pool also includes other callers, so this is not a promised 0.68 s saving. Diff 02. |

The largest remaining global pool is path generation: **1.288439 s**, about
22,086 calls/turn. Main observed callers include group movement (0.144 s),
search-and-destroy (0.137 s), exploration (0.097 s), city attack (0.076 s),
spies (0.067 s) and attack selection (0.067 s). Existing scout order reuse and
bounded searches are already implemented. Further target persistence for other
roles is a candidate for targeted investigation, not a verified missing global
cache or a ready code change.

`exposedToDanger` costs 0.173952 s self across about 124,314 calls/turn. Existing
`PlotDangerCacheScope` already shares boolean danger within read-only searches;
the complete answer additionally depends on the observing group's best
attacker/defender and requested odds. Extending reuse requires those dependencies
and invalidations, rather than sharing one answer for every unit on a tile.
City defender demand already has `m_neededDefenders` caching within the unit
turn, and contract matching already indexes candidates and reuses path failures.

Other measured pools include `CityUnitChoice::scan` (0.214010 s), trainability
cache population (0.150010 s) and trade routes (0.168400 s across 5,690 calls).
These warrant checking invalidation frequency before adding any new cache.
Worker best-build evaluation already has `m_bestBuildValuesStale`; vicinity
history is only 0.002483 s and the city Python event is 0.008773 s. Outbreak and
overcome checks had zero calls in this save. City religion spread/decay costs
0.134054 s, but reducing its frequency changes game probabilities and rules,
so it is separate from the implemented AI conversion review cadence.

Current measured 10.891359 s still needs about **1.89 s** to reach nine seconds.
These cost pools are not additive guaranteed gains; the proposed cadence
changes alone do not establish that target.
