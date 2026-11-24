# Serial phases: Snofru before / after

Base: `performanceFinal 3f9198572dc527623fade06b3fd87b42a7cca712` (commits `96f18c399`, `3f9198572`). Previous production memo experiment discarded; evidence retained. The serial-phase source is archived in this experiment commit and remains opt-in for no-autosave benchmarks. No routeRev DLL or external Engine payload.

Two repetitions per policy, A/B/B/A. Warmup821/822; ten measured native labels823..832 per run; trailing833 and final boundary834. Twenty measured turns per policy. Same checkpoint, executable, assets, settings, Clang21.1.8 x86 Full LTO and retained performanceFinal PGO profiles. No concurrent game/compiler.

| Metric | Control | Phased |
|---|---:|---:|
| Whole turn mean, seconds | 8.161542 | 7.444849 |
| Mean minus measured benchmark Python I/O, seconds | 8.056430 | 7.347853 |
| Ordinary civilizations: movement, ms/turn | 5037.596 | 4311.956 |
| Ordinary civilizations: other, ms/turn | 2302.582 | 2392.340 |
| Shared world/round scopes including hook I/O, ms/turn | 516.703 | 541.697 |
| Outside attributed DLL scopes, ms/turn | 242.060 | 137.379 |
| Observed busy-weighted affinity MHz | 3711.685 | 3775.861 |
| Sampled process CPU, sum of20turns, seconds | 158.923605 | 146.226524 |
| Founded cities / conquests in measured window | 2 / 12 | 1 / 8 |

Observed whole-turn scenario reduction: **8.781%**. Ordinary-civilization nonmovement time **increased 3.898%**. This does not establish a speedup of economic/city accounting. Most of the lower attributed time is in unit AI/missions. Gameplay differs from boundary822, including RNG, decisions, city ownership and combat. No measured same-simulation prefix exists. The phased runs also observed higher CPU clocks; times are not frequency-normalized. The result is a scenario comparison, not a universal or isolated optimization percentage.

| Civilization | Moves before ms | Moves after ms | Other before ms | Other after ms | Total before ms | Total after ms |
|---|---:|---:|---:|---:|---:|---:|
| Aborigines | 4881.145 | 4212.364 | 2002.630 | 2057.384 | 6883.775 | 6269.748 |
| America | 44.067 | 38.165 | 90.572 | 205.504 | 134.639 | 243.669 |
| Persia | 106.243 | 55.013 | 129.226 | 114.994 | 235.469 | 170.007 |
| Japan | 6.141 | 6.413 | 80.155 | 14.458 | 86.295 | 20.871 |

Movement means unit AI and mission execution in updateMoves. Other includes activation/deactivation, movement preparation, unit refresh, passive economy, cities, production and tender finalization. Nested child self time is subtracted before summing, so these categories do not double count. Unit refresh is also available separately in the TSV. Shared world/round functions and uninstrumented engine/outside-DLL time are separate. These are attributed QPC wall times including observation, not pure CPU cycles. The same observation is enabled in both policies.

| Civilization | Cities before / after | Units before / after |
|---|---:|---:|
| Aborigines | 74.7 / 72.8 | 4020.5 / 3999.4 |
| America | 3.0 / 8.0 | 95.4 / 193.3 |
| Persia | 6.8 / 3.4 | 295.4 / 168.1 |
| Japan | 1.9 / 2.0 | 32.0 / 31.1 |

The first control had one longer unattributed interval (T825); the second control did not repeat it. All samples are retained. Per-run means (seconds): control 8.332156, 7.990928; phased 7.471685, 7.418014.

For Aborigines, selected inclusive substage means and call counts follow. Parent/child inclusive times overlap and must not be added.

| Stage | Before ms | After ms | Calls/turn before | Calls/turn after |
|---|---:|---:|---:|---:|
| city_citizens | 180.048 | 199.089 | 149.80 | 146.50 |
| city_building_values | 343.243 | 349.085 | 43.50 | 45.20 |
| city_production_choice | 623.187 | 566.621 | 72.90 | 66.50 |
| resource_consumption | 249.486 | 250.050 | 1.00 | 1.00 |
| ai_civics | 31.419 | 20.850 | 1.00 | 1.00 |
| player_unit_refresh | 129.597 | 211.001 | 1.00 | 1.00 |

Citizen assignment still executes about twice per city per turn in both policies. Moving passive accounting and deferring automatic dirty updates did not remove those full assignment passes. Full building evaluations and resource accounting likewise remain substantial.

Correctness and semantics: control reproduces the previous two-commit control at all42 detailed files/14boundaries plus RNG, player totals, world/unit witnesses and city/combat events. Both policies reproduce themselves exactly across repetitions. Candidate initial state matches; policy differences start at822 and are deliberately retained in phase-differences.tsv/state-differences.json. The actual phase-order log proves one refresh/settlement per surviving prepared PC and all PC movement preceding PC accounting in every measured turn. NPC code/scheduling was not changed, although a different global RNG/game trajectory changes its observed state.

Native scheduler fixtures PASS10000rounds in enabled/disabled modes, including duplicate settlement, NPC bounds, golden-age snapshot, owner/city identity, nested phases, epoch/reset and assignment barrier. Non-benchmark compilation rejects the opt-in. Exact Python2.4 tests verify strict initial-state/evidence checks and deliberate-policy logging. Source/object dependency hashes, all65translation units, exports, x86 recursive runtime dependencies and matching DLL/PDB checked.

Each run restored738protected installation/profile files and preserved112original save inventory entries and input checkpoint hash. No benchmark DLL is installed for ordinary play. The experiment is archived in Git and then reverted; these results describe the measured prototype, not the restored live branch.

Versioned summaries: summary.json and civilizations-before-after.tsv. Remaining raw evidence is retained locally in the main development workspace under `Build/PerformanceFinalSerialPhases_2026-11-24` (outside the linked worktree), not embedded in this archive. Local evidence: summary.json; civilizations-before-after.tsv (all players including NPC, unit refresh and workloads); per-run results.json/civilizations.tsv/nonmove-scopes.tsv/nonmove-counters.tsv/phase-order.tsv; detailed state/RNG/events and restoration; state-differences.json; TEST-PROCEDURE.txt; serial-phase-source.diff and working-tree.diff; complete native sources, command/source hashes, PDB/PE/dependency and compile/link logs; offline-audit.json and native fixture logs.
