# Fluid with unit movements — experiment, part 2

This commit is a self-contained continuation of `fca2f76bf`, including the
original preview implementation because that first experiment was reverted.
It is intended for immediate revert, not deployment.

The correction gives each graphical copy an independent ID and a group whose
native movement index is zero. Native `QueueMove` otherwise falls back to
`SetPosition` when the copy is absent from its group. Copies retain their lookup
entries until entity destruction finishes. Initial graphical setup and fog
preparation follow the ordinary movement order.

`FluidUnitPreviewPart2Results.txt` records the private tests performed before
this archival commit, including DLL identities and limitations. One test ends
Fluid while the native renderer is still moving; the other covers discovery,
three movement steps, approach to combat, combat during Fluid and resolution
after publication. Both assert exactly one cleanup and no repeated publication.
The second route command uses Shift queue semantics. Seamless transfer of the
copy's internal animation state to the real entity is not implemented.

The camera fixture and Python 2.4 hook are saved as
`FluidUnitPreviewGameFixture.h` and `FluidUnitPreviewGameTest.py`. The private
integration is preserved separately in `FluidUnitPreviewCameraHooks.patch`:

1. Apply that patch only in a disposable diagnostic source snapshot compiled
   with `C2C_WORKER120_DIAGNOSTICS=1`. It introduces diagnostic fixture symbols
   that ordinary builds do not provide.
2. Copy the fixture header into that snapshot's `Sources` directory. Retain the
   private `recalculateModifiersForBenchmark` binding used by the diagnostic
   staging recipe; it is not added to the ordinary game interface here.
3. Use the isolated runtime/profile and compatible original C2C Sunlight save.
   Install the Python hook as the private `SunlightBench.py`. Configure
   `FLUID_UNIT_OUTPUT`, `FLUID_UNIT_PROFILE`, `FLUID_UNIT_KIND` (0: end during
   movement; 1: approach/combat), `FLUID_UNIT_DEMO=1`, `C2C_WORLD_WORKER=1`,
   `C2C_WORLD_CONTINUOUS=1`, `C2C_WORLD_INPUT_TEST=1`,
   `C2C_WORLD_INPUT_AFTER_CALCULATION=1`, and
   `C2C_WORLD_MIN_DURATION_MS=300000`.
4. Finish loading the old-save informational popups, keep the private game
   render-ready, and create `start-test.txt` in the output directory. Observe
   the camera as well as `camera-demo.tsv`, `motion-state.tsv`, and `status.txt`.

The tested local runner and complete native build remain under
`Build/FluidUnitPreview_2026-12-11`; per-run evidence is under
`Build/FluidUnitPreview_2026-12-10/graphics-midstep-01` and `graphics-final-01`.
The archival commit does not contain unrelated compiler compatibility changes,
runtime assets, the save, or binary build outputs.
