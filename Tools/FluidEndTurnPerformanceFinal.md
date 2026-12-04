# Fluid End Turn on performanceFinal

Fluid End Turn is enabled by default in BUG General / View, beside graphical
paging. Existing BUG preferences persist normally. Players can disable Fluid to
use synchronous world resolution. Network, simultaneous, hotseat and PBEM modes
retain the synchronous path.

This release always retains the original NPC AI, shared RNG consumption and
turn order. The experimental NPC packet planner is disabled in native code;
old UseMultitasking preferences and environment overrides cannot activate it.
Its checkbox is removed. Existing source interfaces remain inert for history.

The UI thread handles presentation while a persistent simulation thread resolves
the remaining turn. Engine and Python calls use synchronous dispatch and Python
2.4 GIL ownership. There is one simulation writer. Early input supports planning
and buffered commands; commands publish after completion against validated live
objects. Popups publish in order. Save/load is gated during a pending world job.
Worker cancellation and interpreter shutdown drain outstanding work safely.

City production input has a presentation-only queue during pending world work.
Appending, replacing, inserting and removing orders updates the native EXE and
Python queue reads immediately, including reconstruction after reopening a city.
Only input presentation can read these copies. The worker and ordinary engine
RPC calls continue to read the live queue; making counters, production, events
and RNG are unchanged by the preview. Publication discards the copies before
executing the original message FIFO against the completed world, once and in
the same turn. Cancellation and owner changes discard both messages and copies.

`Test/FluidCityQueueRegression.py` exercises the actual preview, city accessors,
packet execution and publication functions on x86. `Test/WorldTurnRegression.py`
covers the surrounding persistent worker, Python 2.4 GIL, input-frame and popup
protocol. `Test/FluidCityQueueGameTest.py` is a Python 2.4 native-game hook for an
isolated diagnostic harness: it compares delayed control commands with buffered
input, checks the rebuilt HUD and verifies simulation witnesses before merge.
It requires the harness-only recalculation and forced human End Turn bindings;
these bindings and diagnostic no-save DLLs are not part of player releases.
The native-game harness also emits a read-only before-publication event, after
the worker finishes and the preview is hidden. The hook models the unchanged
FIFO on that completed queue: an old order can finish during background work,
so publication must not restore the obsolete preview of that order.

The 2026-12-04 native Sunlight T3622 test passed with six city-queue messages
across two cities: immediate Python/EXE reads and a rebuilt visible HUD matched,
and the preview left stored production, making counters and both RNG streams
unchanged. All six messages committed once at world completion. Delayed control
input and Fluid input produced identical tracked world/RNG snapshots at all four
boundaries T3622-T3625, including two subsequent turns. Evidence and the isolated
runner are retained in `Build/FluidCityQueue_2026-12-04/comparison.json` in the
shared checkout. These functional runs include a diagnostic render hold and do
not measure performance.

The game window is verified and retained across resizing/minimization. If no
verified window exists before dispatch, the turn runs synchronously.

The Snofru test completed 120 measured turns with Fluid and original serial NPC:
366/366 detailed files across T742-T863, both RNG streams, player totals, unit/
world witnesses, city/combat events and the measured NPC phase order matched the
control. Mean time to input readiness was 6.311 s in the control and 4.811 s with
Fluid (1.500 s / 23.8% earlier). Frequencies differed: 3655 vs 3784 MHz. This is
one measured autoplay scenario, without player orders during background work.

Detailed evidence remains in the shared checkout under
Build/PerformanceFinalFluidMultitask120_2026-11-24/LEGACY_FLUID_RESULTS.md.
Benchmark DLLs disable autosave and expose diagnostics; never distribute them.
Public builds define C2C_PUBLIC_RELEASE=1, retain normal save/autosave behavior,
omit benchmark exports, and omit startup self-rebuild/FPK hooks.
