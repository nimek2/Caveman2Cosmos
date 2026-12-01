# Ordinary Fluid handoff optimizations

Fluid uses a job-local literal object-text cache and ordered live welfare-score
batching by default. The existing player/city/game turn order and the existing
world-worker boundary remain unchanged. This port contains no serial-economy
scheduler, expanded worker phase, benchmark save guard or Tech Diffusion timer.

The cache applies only on the continuous world worker with no substitutions.
Its key preserves exact UTF-16 tag bytes and form, including embedded NULs.
It is bounded to 4096 entries and invalidated at each job, dictionary updates
and language changes. Results are owned values.

Score batching executes the original live Python callback sequence in one
synchronous main-thread call. It preserves live alive checks, callback order,
score changes and results. GIL/RPC dispatch, lifetime and publication barriers
remain unchanged. Ordinary main-thread calculations still run locally.

`C2C_FLUID_OPT` is an optional diagnostic override: 0 disables both changes,
1 enables text caching, 4 enables score batching, and 5 enables both (default).
The selector is independent of any economy experiment.

The ordinary-Fluid experiment archived at b53690be5 measured 20 turns per arm:
worker time 2.1274 -> 1.9653 s, full control 18.5846 -> 18.1451 s, and worker RPC
3975.1 -> 3283.4 per turn (-17.4%). These are historical experimental timings,
not a fresh performance measurement of this production port.

Validation of this port: 8192 live-score mutation/order cases; actual runtime
fixtures with Python 2.4 and Clang 23.1.6, default enabled plus modes 0/1/4/5;
text key/invalidation, cancellation, exceptions, GIL, input and object-lifetime
checks. The fresh Clang23 legacy-ABI DLL also completes a four-turn compatible
Sunlight smoke test with all five state/RNG boundaries matching the same fresh
ordinary DLL with both optimizations disabled. Detailed/event checks pass before each advance. Runtime
counters confirm both optimizations active without a selector override.

Sources, compiler adaptation, exact DLL/PDB, scope/function hashes, raw smoke
logs and restoration checks are retained in Build/FluidProduction_2026-12-01.
That private verification DLL refuses saves; the production source save writer
is unchanged. Original player saves and live installation DLL are unchanged.

The old instrumented experimental DLL differs from this fresh production DLL
at T3623 even when both optimizations are disabled. That failed historical
comparison is retained separately; this port's native comparison uses the
matched current-DLL control. No historical timing is claimed for this build.
