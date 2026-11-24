# Multitasking and Fluid End Turn on performanceFinal

Both independent BUG controls are in General → View options, beside graphical
paging. They default to enabled, matching the RouteRev controls. Existing BUG
settings persist normally and refresh native preferences when the dialog closes.

**Use multitasking** computes animal/NPC plans and spawn candidates on a
persistent worker from immutable value packets. The simulation validates and
applies the results. Disabling the checkbox executes that same planner inline;
it does not replace the planner with the older pre-port NPC implementation.
Changes latch at the next round job. This worker is limited to Earth in
single-player sequential turns, with synchronous fallback in unsupported modes.

**Fluid End Turn** moves the remaining world resolution to a persistent
simulation worker. Engine/Python calls cross a synchronous bridge to the UI
thread, with the Python GIL and temporary argument lifetimes retained. The
simulation has one writer: input preview frames pause the worker. Early control
supports planning and buffered commands against the frozen presentation;
commands are applied after world completion and validated against current
objects. It does not expose a partially updated live world for concurrent writes.

Ordinary idle-turn input remains immediate. Popups publish after completion and
queued orders, one at a time. Cancellation, owner changes and dead objects drop
invalid input. Game unload and Python finalization drain and stop the workers
before releasing their dependencies. Network, simultaneous, hotseat and PBEM
games retain synchronous world resolution. Save/load controls are gated while a
world job is pending. No save-layout or engine-vtable changes are introduced.

With Fluid enabled, the main simulation lane itself is the world worker; an
inline NPC planner runs on that lane. With both enabled, a separate NPC worker
can overlap the world worker. Optional numeric city/combat/path worker caches
from earlier experiments are not part of this port. Existing performanceFinal
scoring and path memoization remain.

The backend originates from RouteRev `681730f36` (including its worker shutdown,
cursor, popup and Python/RPC batching fixes). Integration uses performanceFinal's
own gameplay, graphics/paging, serialization, and the citizen-production rollback
`191cbf4ac`. The separate RouteRev local-economy settlement is not imported.

The NPC planner/coordinator differs from the older performanceFinal execution
path, so comparisons against the old implementation can change RNG, NPC actions
and later gameplay. A throughput difference on a changed trajectory must not be
presented as an isolated same-simulation optimization.

Native checks cover persistent worker reuse, allocation failure and inline
fallback, immutable packets, cancellation, Python2.4 GIL/RPC/exit order, owned
popups, buffered input, promotion previews, viewport-only publication and BUG
option persistence. Integration checks retain the donor NPC implementation and
existing serialization, while keeping production in each city's own turn.

Private benchmark sources, the two DLL/PDB pairs, source/command hashes, native
QPC handoff validation, dependency audits, original Snofru T742 fixture and
120-turn evidence are under `Build/PerformanceFinalFluidMultitask120_2026-11-24`.
See that directory's `RESULTS.md` for completed measurements. Benchmark DLLs have
private no-autosave adapters and diagnostic exports and are not player builds.
