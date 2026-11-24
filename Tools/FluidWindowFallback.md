# Fluid End Turn: resilient game-window handoff

The Snofru T742 combined run completed 40 turns, then failed at T782 with
`No game window on simulation thread; worker handoff refused`. Native logs show
zero worker CPU and zero RPC calls for the failing job: the exception happened
before dispatch, rather than because the UI failed to wait for the worker.
The matching minidump records a C++ exception from `CvGame::doTurn`/`update`.

The old implementation rediscovered the game window every turn and rejected
client rectangles smaller than 200 by 150 pixels. A real Win32 regression
reproduces rejection of a valid hidden, resized window. The failed game run did
not record enough window details to identify which discovery predicate rejected
the window; minimization or a particular action by the harness is not proven.

The fix retains a verified main-thread, same-process, unowned HWND across turns,
with a per-window identity stamp and class check. Size is only used for initial
discovery. If the window is recreated, discovery stays within its known class.
Missing windows leave input interception inactive. If no verified window exists,
world resolution continues synchronously before any task submission or Python
GIL handoff, instead of throwing an exception.

Window hooks are refreshed before each job. Their separate HWND identity stamp
handles recycled HWND values without repeatedly inserting the wrapper into a
later overlay's WndProc chain. Frozen-view destruction removes its stamp and
releases interception.

Offline validation uses the actual production window header, hook function and
world runtime with real Win32 windows, x86 threads and Python 2.4:

- `Test/FrozenWorldWindowRegression.py`: small client rectangles, unrelated
  windows, lost identity, recreated HWND, stale hook-map entries, overlay hook
  chains, missing-window input passthrough and destructor cleanup. An optional
  path to the retained old header also reproduces the former failure.
- `Test/WorldTurnRegression.py`: missing-window fallback submits no task, creates
  no worker and retains the current Python thread state; subsequent jobs, input,
  RPC, publication, cancellation and interpreter finalization still pass.

No game benchmark is required by these fixtures. The original failed DLL/PDB,
dump and logs remain in the shared checkout's
`Build/PerformanceFinalFluidMultitask120_2026-11-24` directory. The repair alone
does not establish a completed 120-turn combined performance result.
