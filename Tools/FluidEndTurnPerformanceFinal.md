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
