# Snofru x86 cross-compiler determinism

The benchmark starts from the original Snofru Atomic T742 save and measures 120 turns through T862. All builds use the original Beyond the Sword executable, the same assets and gameplay options, Stack Promotions off, and full modifier recalculation after loading the starting save. The source includes the Great General city selection fix in `13414f7e5`.

## First full pass

| x86 build | Total turn time | Mean | P95 | Peak private | Peak working set | Founded | Conquests |
|---|---:|---:|---:|---:|---:|---:|---:|
| VC 7.1 + LTO | 25:06.850 | 12.56 s | 17.54 s | 1952.9 MiB | 2047.0 MiB | 32 | 51 |
| MSVC 19.44 + LTO | 23:44.687 | 11.87 s | 16.04 s | 1955.0 MiB | 2056.1 MiB | 32 | 51 |
| MSVC 19.44 + LTO + PGO | 21:38.909 | 10.82 s | 14.89 s | 1961.9 MiB | 2061.4 MiB | 32 | 51 |

All three builds match at every one of the 121 turn boundaries. The comparison covers the complete persisted DLL, init-core and Python payloads, player, city, unit and group snapshots, gameplay and map RNG witnesses, and mission, production, research and war-plan records. The RNG witnesses include the draw count, seed, bound and result. Earlier raw traces recorded a compiler-dependent swap of diagnostic labels for two equal-bound attack-odds rolls whose values are added. Each run verified restoration of the game installation and input saves.

The totals sum the timed game turns. Loading, boundary saves and detailed snapshots sit outside those intervals. The benchmark includes in-turn RNG and decision digest work. The PGO build took 8.83% less time than MSVC LTO and used 6.9 MiB more peak private memory. It reused the previously merged 120-turn, 64-bit-counter profile. The linker used profile data for 126,760 of 126,794 functions and 99.6% of the profiled instructions.

## Adaptive paging and fresh PGO

| x86 build | Timed turns | Total turn time | Mean turn time |
|---|---:|---:|---:|
| Historical Master | 120 | 10:22:53.839 | 311.45 s |
| Performance Final `9fcea6497`, MSVC 19.44 LTO + PGO | 120 | 0:16:56.392 | 8.47 s |

On Snofru Atomic, Performance Final ran **36.8× as fast** and reduced average turn time by **97.28%**, calculated from the total time over the same 120 turns. Both runs began from the original T742 save and timed T742–T861. Historical Master followed a different gameplay trajectory.

The three Performance Final compiler builds matched at all 121 turn boundaries through T862. Adaptive paging and Minimize AI turn time were enabled, and Stack Promotions was off. The follow-up results and fresh 120-turn PGO profile evidence are in `Build/PagerSnofru120/summary.json`.

## Correctness changes

- Initialize temporary city production priority and pre-combat damage on their existing gameplay paths.
- Sequence the existing RNG draws explicitly where their assignment could depend on compiler evaluation order.
- Preserve the legacy record sizes and fields for orders and trades. Zero only the unused tail padding during serialization.
- Keep live war weariness intact during saves. Preserve the legacy whole-value record and append the exact integer hundredths in an optional tagged array.
- Keep display-only combat evaluations from changing saved commander and commodore bindings, shared combat caches or the AI's hit-point predictions.

The new DLL loaded the original Snofru save and round-tripped all 2,601 war-weariness entries from T772, including 1647.31 and 10893.55. The prior DLL loaded the same new save and used its legacy whole-value records. Both readers loaded identical player, city, unit and group snapshots and matching RNG seeds.

The local workspace `Build/CrossCompilerDeterminism` contains the detailed report, checkpoint and RNG comparisons, save round-trip evidence, run scripts, and build and profile provenance. The historical master and OpenCiv4 x64 measurements are in `Build/PerformanceFinalForum_2026-11-10/ComparisonWithX64.md`.

## Checkpoint comparison rules

1. Pin the save, engine, assets, settings, and DLL hashes. Apply the same load and recalculation policy to every build. At each turn boundary, compare the decoded save payloads, both RNG seeds, the RNG draw witnesses when available, and the recorded AI state and events.
2. Keep the original checkpoint bytes and their hashes. In a separate comparison hash, canonicalize the Clang `virtual ` prefix only in verified tagged object-start labels. The reader consumes the label and uses the delimiter type and nesting to match the object. Preserve field names, field values and object boundaries.
3. For the single-player benchmark, exclude only the verified tagged fields `CvGame::m_iTurnSlice` and `CvUnit::m_iLastMoveTurn` from the comparison hash. Record their original values and check that movement timestamps follow the observed frame-counter offsets. Simultaneous multiplayer uses these fields for move timing and requires its own comparison policy.
4. At an unexplained difference, hold the candidate at the first affected boundary. Keep the raw checkpoints, nearby event logs and RNG witnesses, then identify the first differing field or decision. Fix genuine gameplay, uninitialized-state and serialization bugs at the source. Preserve RNG call order, save precision and backwards compatibility.

The local Codex comparison under `Build/CodexCrossCompiler120` uses `CheckBoundary.py` to check the candidate before it advances and `NormalizeCodexState.py` to compute the comparison hashes. The forum Clang Full LTO + PGO DLL and MSVC 19.44 LTO matched at all 121 boundaries from T627 through T747, including both RNG seeds and the ordered city and combat logs. The raw differences consisted of the tagged labels and frame timestamps described above. The game slice counters differed by 70 at every boundary, and unit last-move timestamps differed by either zero or the same 70 slices.
