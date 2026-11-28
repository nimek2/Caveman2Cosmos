# Unit-indicator position guard

After a viewport shift, a living unit can retain a native entity handle whose
3D model has been released. This lifecycle already exists in the committed
rolling/full viewport code. It is independent of the uncommitted progressive
terrain-loading experiment.

The BtS unit-indicator accessor checks the unit and entity pointers, but assumes
that either the model root or its fallback position object exists. Both can be
NULL. The reported Sunlight crash and a fresh-load paging-OFF reproduction fault
at `00498AB6`, reading address `00000024`. The latter failed at the first full
viewport jump after 28 successful local W selections. Disabling paging during a
session is therefore not necessary to expose the bug.

Living units must retain non-NULL entity handles: a rejected alternative
crashed another native reader at `005047CA` on `entity+0x1c`. Removing old 3D
models and keeping a lightweight handle are separate requirements.

The guard is installed once from `CvViewport::resizeForMap`, before rendering
the map. It verifies a unique 40-byte x86 instruction fingerprint and the
original accessor epilogue in executable sections. A small trampoline returns
through that existing epilogue when the position object is NULL; otherwise it
executes the original position load and resumes normally. Unsupported or
ambiguous executables are left unchanged. The EXE on disk is never modified.
The process-lifetime trampoline references no DLL code.

This change does not include progressive loading, three-cell scheduling,
selection-readiness callbacks, new class fields or recalculation changes.
Its regression checks the exact instructions, relocation for low/high x86
addresses, NULL without a memory read, unchanged non-NULL position loads and
rejection of modified signatures/epilogues. If a local executable is available,
it also checks the real fingerprint; set `C2C_BTS_EXE` to use another local path.

Native build and game-validation evidence is retained under shared
`Build/ViewportWCrash_2026-11-28/standalone`. The earlier experimental-loader
candidate separately passed 42 W selections and 7 viewport changes in each of
three modes: paging OFF, paging ON, and live ON-to-OFF. Those checks are recorded
separately and must not be presented as tests of the isolated commit.

The isolated guard was also built against the complete committed 48x27 base,
recompiling Unity16 and reusing the other 65 objects, with Clang 23.1.6 x86,
legacy ABI, Full LTO and retained standard/CS-PGO inputs. DLL SHA-256:
`563406b8f1fb0210eb7f49bef8720b29feb29cac2901d91eb209a94a9a4cd1bc`.
It completed 42 camera stops with paging ON, then a live switch OFF and all 42 W
selections (7 viewport changes). The full 1,630-unit active-player snapshot,
movement points, activities, missions, turn T3622 and both RNG seeds were
unchanged. No Python errors or crash occurred. Guard installation was confirmed;
there is no progressive-loading code in that native source and no progressive
trace. The session is closed, overlays restored and input save hash unchanged.
See `standalone/game-validation.json` and `standalone-live-on-off` in the shared
artifact directory. These checks do not run turns, saves or recalculation.
