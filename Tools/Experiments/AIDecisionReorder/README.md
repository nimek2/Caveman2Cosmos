# AI decision reorder experiment

This experiment moved ordinary civilizations' passive economy and city accounting
after the complete sequential unit-movement chain. It did **not** reduce the
measured cost outside movement: 2.303 to 2.392 seconds per turn (+3.90%). Whole
scenario time fell from 8.162 to 7.445 seconds, but gameplay/RNG diverged at
boundary822, ownership and workloads changed, and observed CPU clocks differed.
The latter is not an isolated or universal optimization percentage.

Measured on2026-11-24 against `performanceFinal` at
`3f9198572dc527623fade06b3fd87b42a7cca712`, including the four earlier optimizations
(`96f18c399`) and stabilized five-turn civic reviews (`3f9198572`). The unrelated
uncommitted building-value memo experiment was discarded before this test.

## Archived implementation

The experiment commit contains the policy changes in `CvPlayer.cpp`, `CvGame.cpp`,
`CvCity.cpp`, `CvCityAI.cpp`, and [SerialCivPhases.h](../../../Sources/SerialCivPhases.h).
It is followed by a full revert so the live branch retains the previous behavior.
Use the experiment commit to inspect or restore both source and documentation;
the revert removes this archive from the live tree as well.

The engine still drives the ordinary sequential movement loop. Player activation
prepares strategy, worker plans, defender requests, city unit effects and unit
refresh. A pending-player queue then settles income, research, resources and
city progression after movement. Dirty automatic citizen reassignment waits for
the movement barrier; invalid worked plots are still removed immediately.
Golden-age state is captured before movement. Owner/city identity distinguishes
captured/new cities, and each prepared surviving player settles once.

This prototype supports Earth, single-player sequential turns. NPC scheduling is
unchanged. It requires both `C2C_SERIAL_CIV_PHASES` and
`C2C_SERIAL_PHASES_BENCHMARK`, and the private no-autosave benchmark adapters.
Its pending queue is not serialized; it is not a player DLL or a save-compatible
feature ready for deployment. The ordinary build keeps the original path.

## Results and method

- [Full findings and per-civilization times](RESULTS.md).
- [Machine-readable results](summary.json).
- [Movement/other time, unit refresh and workloads for all players](civilizations-before-after.tsv).
- [Exact procedure, phase boundaries and launch commands](TEST-PROCEDURE.txt).
- [Source base, DLL/PDB/profile identities and evidence hashes](provenance.json).
- [The actual tested10000-round scheduler fixture](SchedulerFixture.cpp).

Four campaigns ran A/B/B/A from the same native Snofru T821 checkpoint. Labels821
and822 warmed up;823..832 were measured,833 trailed, and834 was the final boundary.
Both variants used identical observation, Clang21.1.8 x86 Full LTO, retained
performanceFinal PGO profiles, assets, seeds and settings. No routeRev DLL or
external Engine payload was used. Shared world and uninstrumented/engine time
are reported separately; nested self times avoid double counting.

The control matched all42 detailed files over14boundaries and RNG/events of the
previous two-commit control. Each policy reproduced itself exactly on repetition.
The actual order log confirmed all PC movement preceded PC accounting. Native
scheduler fixtures and exact Python2.4 hook fixtures passed. Each run restored738
protected files and preserved112original save-inventory entries and input hashes.

For Aborigines, full citizen assignment remained about twice per city per turn.
Reordering did not remove those passes. Building valuation and resource accounting
also remained substantial. This observation motivates investigating the two
assignment callers separately, rather than keeping the reorder as a performance fix.

## Evidence retained locally

Raw snapshots, logs, complete instrumented source copies, binaries, profiles,
compiler/link commands, restoration proof and harness scripts remain under
`Build/PerformanceFinalSerialPhases_2026-11-24` in the main development workspace
(outside the linked worktree). They are not versioned here. The per-run state
bundle digest in `provenance.json` hashes the UTF-8 JSON map of42snapshot filenames
to SHA-256 values, sorted by key with compact separators. Native build flags and
ABI constraints are described in the [Clang x86 runbook](../../ModernMsvcX86/ClangClX86.md).
This archive is a source/results record, not a standalone redistributable build kit.
