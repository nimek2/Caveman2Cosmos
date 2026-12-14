# Preserve selection while the viewport scrolls

When a selected unit leaves a recycled strip, rollAxis temporarily clears its
native UI selection. The browsing guard used to be set after those callbacks
and without refreshing its timeout. The game update could immediately expire
the guard, automatically select another unit, and reconstruct the full viewport.

Refresh the existing timestamp during strip work and enable the guard before
clearing selection. Continuous scrolling keeps the guard alive; the existing
idle timeout and explicit selection/order behavior are preserved. The change
adds no allocations, waits, rendering threads, or resource ownership changes.

Validation on 2026-12-15:

- A compiled probe using the actual selection handoff and timeout predicate
  failed before the fix and passed after it. Cases include stale timestamps,
  reentrant UI callbacks, scrolling longer than one minute, idle expiry, and
  tick counter rollover. Existing ring mapping retained overlap through 100
  simulated round trips. These are internal tests, not 100 in-game cycles.
- Full LTO x86 core built successfully in the isolated validation checkout.
- User-operated in-game panning, native synchronous D3D9, Graphical Paging OFF,
  rolling mode 1, no Globe View: 13244 measured RebuildPlot calls, zero
  RebuildAllPlots, zero InitGraphics, zero wrong-thread calls. The previous
  panning run recorded four full rebuilds. Routes/input were not identical;
  these counts are not a frame-rate or same-workload speedup benchmark.
- User confirmed smooth traversal without the unwanted reconstruction.
  Turn, both simulation RNG seeds, and all 1630 active-player units' positions
  and movement points remained unchanged. Live RTT/color/depth counts stayed
  3/3/3. After continued manual panning stopped, the final 60 seconds showed
  no variation in private commit, occupied VA, or largest free VA region.
  This does not establish the separate 100-cycle resource-lifetime criterion.

Local evidence: Build/D3D9On12_2026-12-14/rolling-browse-probe and
Build/D3D9On12_2026-12-14/async-visual-native-rolling-selection-fix-30.
Validated core SHA256: 45d85947f01413489a5699c91aa97ce2c8906c1a436e468adc0162b5f77f20fc.
The branch integrations use the identical tested handoff; their other pending
changes were not included in this fix or its build validation.
