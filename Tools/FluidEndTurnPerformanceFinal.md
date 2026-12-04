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

Citizen input also has presentation copies for specialist counts, forced
specialists, worked plots, citizen automation, all city emphasis flags and
specialist emphasis. Food/production/commerce and other priority buttons call
the existing citizen allocator against these copies, including bulk
reassignments. Shared-plot overrides use city IDs and the ordinary priority and
founding-turn tie rules. The worker and ordinary engine RPC reads see live
assignments. Derived assignment yields/health/happiness are read-only deltas;
the preview bypasses the persistent yield-value LRU and avoids economic,
production-choice, connection and defense-need writes. Publication clears the
copies before executing the original city-task messages against the completed
world. The completed allocation may differ from the earlier preview if the
world changed population, available plots or specialist slots in the meantime.

`Test/FluidCitizenPreviewRegression.py` exercises actual city-task packets,
assignment accessors/write guards, emphasis counters and publication on x86.
Its deterministic governor stand-in tests routing; native game tests exercise
the real governor. It also checks shared-plot overrides, preservation of forced
culture, worker isolation and cancellation/owner changes.
`Test/FluidCitizenGameTest.py` is a Python 2.4 private-game hook for manual
specialists, worked plots, automation and every emphasis button in two cities.
Besides the queue harness bindings, it needs a harness-only raw-readback switch
to compare live simulation state after each buffered input and the HUD rebuild.
That switch and the before-publication observer are not release interfaces.
World snapshots are taken after equal ordinary post-turn maintenance updates
with the city screen closed: `gameUpdate` runs before `AI_updateAssignWork`,
whereas a synchronous `doTurn` has already passed that maintenance stage.
The hook checks a supplied control snapshot before advancing each Fluid turn;
it keeps an immediate merge witness separately from the settled world snapshot.

The 2026-12-04 native Sunlight test passed with 56 mixed city messages in two
cities: production queues, manual/forced specialists, plot toggles, automation,
all eight priority buttons on/off and specialist emphasis. The real governor
performed bulk reassignments; native/Python preview reads and the city HUD's
specialist labels, automation and priority states agreed. Raw city/player/RNG
witnesses were unchanged after every buffered message and the HUD rebuild.
All 56 messages committed once at T3623. Control and Fluid matched at all four
settled world boundaries T3622-T3625 (159,286 rows), including all cities'
specialist/forced counts, worked plots, automation, emphasis, yields, commerce,
GPP and queues, player totals, units/groups, map plots and both RNG streams.
Evidence is retained in `Build/FluidCitizens_2026-12-04/comparison.json` in the
shared checkout. The private DLL/assets/profile/settings were restored and the
original save was unchanged. These are functional tests, not timing results.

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
