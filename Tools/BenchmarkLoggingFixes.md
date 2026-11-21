# Autoplay and benchmark logging fixes

These changes port the tested final autoplay batching rule from
`576c30ce00c11dd599848894f451b55589dc7626` and the later private logging fixes.
They do not enable NPC, economy, Pathfinder or predictive-cache experiments.

## Autoplay

`CvGame::update` includes active-player autoplay in the existing bounded AI
batch. It performs at most 17 slices, retains timer updates and yields when
the turn changes or autoplay returns control. The existing predicates for
multiplayer, ordinary human control and rival AI remain unchanged.

The original five-turn Snofru validation found T830 dropping from 35.917316 to
13.890604 seconds, largely by removing time between update calls. That is
autoplay overhead, not a worker or ordinary human End Turn speedup. Port tests
exercise each branch's actual update tail; they do not constitute a new
in-game performance result for either target branch.

## Live status readers

Read files written by the game with `Get-C2CBenchmarkLogText`, using
`FileShare.ReadWrite | FileShare.Delete`. The sampler has its own identical
reader because `Start-Job -FilePath` did not reliably provide the script root
in the retained benchmark workflow. Do not replace it with a relative
dot-source. The controller and ordinary benchmark launchers use the shared
reader instead of `Get-Content` for live status files.

Save inventories hash locally available originals. Files marked Offline,
RecallOnOpen or RecallOnDataAccess are recorded by metadata, without hydration.
All benchmarks still operate exclusively on independent workspace save copies.

## Large connectivity witnesses: Python 2.4

The retained helper is
`ModernMsvcX86/workspace/harness/ConnectivityStreaming24.py`, relative to this
directory. Include its source before a hook that calls
`_worker120ConnectivityStreamSame(currentPath, referencePath, boundary)`.
It is a reusable helper for hooks that record connectivity witnesses; existing
hooks without those witnesses do not need it. No benchmark DLL export or
gameplay module is added by this helper.

The native writer must append and flush complete, monotonically turn-labelled
TSV batches before the next boundary is checked. The reference must be immutable.
Every completed-prefix byte is compared with reads bounded to 64 KiB, followed
by a reference completeness check. Synthetic current files containing future
rows use the bounded-line fallback. Header/fallback handling retains the tested
private hook contract; this is not a general comparator for arbitrary log formats.
Do not restore the old `read().splitlines()` comparison of the whole cumulative
trace inside the 32-bit game. It caused a logger MemoryError at T830.

The helper eliminates unbounded memory use; it still performs real I/O. Keep
validation, snapshot and diagnostic flush durations separate from useful turn
work. Report raw turn times and, if measured, separately labelled times after
subtracting benchmark I/O. Never silently subtract an estimate, move timing
boundaries between arms or call logging overhead a gameplay optimization.

## Offline checks

- With the documented VC71 dependencies available, run
  `Test/AutoplayTurnBatchRegression.py` using the host Python 3 runner. It
  compiles the actual update tail and checks 256 legacy states, the batch cap,
  timers, turn boundaries, autoplay termination, multiplayer and death.
- Run `Test/BenchmarkLoggingRegression.ps1` with PowerShell 7. It tests a live
  writer, 100 status rewrites, the actual sampler as `Start-Job -FilePath` with
  synthetic PDH samples, launcher syntax and actual inventory functions with
  synthetic cloud files. It never starts a game or accesses original saves.
- Run `Test/BenchmarkConnectivityStreaming24.py` in actual Python 2.4. Set
  `C2C_BENCHMARK_CHECKOUT` to this checkout's absolute root and
  `C2C_CONNECTIVITY_STREAM_FIXTURE` to a dedicated disposable directory under
  its `Build` tree. The test creates `current.tsv` and `reference.tsv` there.
  It checks 300,000 rows, late mismatches, chunk cuts, missing/incomplete rows,
  future reference data and actual read-size bounds. An embedded Python 2.4
  host may be used; a Python 3 syntax check is insufficient.

All these checks passed on both `performanceFinal` and `routeRev` during the
2026-11-21 port. Native DLL builds and new in-game tests were not required for
this source/tooling port and were not launched. Historical evidence remains
under `Build/PerformanceFinalMultitask_2026-11-19`; port check logs remain under
`Build/AutoplayLoggingPorts_2026-11-21`. Never overwrite occupied run directories
or rebuild retained binaries merely because another agent continues the task.
