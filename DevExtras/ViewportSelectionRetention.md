# Keep unit selection while browsing the map

Scrolling a selected unit out of the resident viewport cleared the native
selection list before releasing its scene. A full minimap jump also cleared it;
the completion handler restored the head only when it was inside the new view.
Consequently a player could no longer issue a distant movement order.

Capture stable unit IDs before either transition and restore the exact native
UI list when the scene transition finishes. Preserve its head and selected
subset rather than selecting its whole gameplay group. Do not move the camera
back to the source. Outgoing scene models still follow normal release rules.
Pending selection is discarded on reset/destruction, turn/player changes,
autoplay, dead units, or an explicit replacement unit/city selection.

Keep browsing mode active for an offscreen selection so automatic selection
updates do not pull the view back. Issuing a movement order ends browsing mode.
The transient state adds no serialized fields or CvViewport layout changes.

## Validation, 2026-11-29

- `Test/ViewportSelectionRetentionRegression.py` executes the production capture
  and restore functions: exact head/subset, busy transition deferral, stable
  IDs, invalidation, and explicit replacement selection all pass.
- Native x86 Clang 23.1.6 Full LTO PGO/CS-PGO build against `da67f8d53` plus this
  isolated fix. Experimental progressive loading, scroll speed changes and
  unrelated recalculation changes are excluded. DLL SHA-256:
  `0112923919c4b4fdfff63f8bcb385377e9c992d9ea055cd69a4a5c633de1e3a3`.
- Sunlight turn 3622, original C2C/performanceFinal save, 144x96 world, 48x27
  viewport: independent fresh-load cases with graphical paging OFF and ON.
  Far and queued minimap jumps, horizontal and vertical native mouse-edge
  scrolling beyond the source, and returns retain the same unit ID `3432523`,
  native selected flag, head, and one-element selection list. White selection
  circle returns to the original unit. A physical minimap click also checked
  in the OFF case.
- Before issuing an order, all 1,630 active-player units' positions, groups,
  moves, damage, activities, automation and mission counts, turn, and both RNG
  seeds match the initial snapshot. A real `selectionListMove` then successfully
  queues a move for that original unit from `(95,43)` to `(23,88)`, 72 plots
  away; this order is a deliberate state change, checked separately.
- No end turn or save was performed. Input save hash and private runtime file
  restoration verified in both cases. Runtime records are under
  `Build/ViewportSelection_2026-11-29/standalone-{off,on}`.

The standalone selection commit exposed a native graphics artifact: an
offscreen selection ring could appear in a reused render slot. The follow-up
controller described in `ViewportUnitIndicators.md` hides that graphics cursor
without removing logical selection, and restores its previous visibility on
return. Earlier prototype attempts are excluded from the standalone results
above (one synthetic pan harness failure and an inspection timeout, neither a
game crash).
