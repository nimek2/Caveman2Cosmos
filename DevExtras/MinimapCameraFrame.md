# Camera footprint on the viewport minimap

The old white outline showed the loaded viewport dimensions, for example 40x26
plots, rather than the camera's current terrain footprint. Its size stayed fixed
when the player zoomed. The map-to-minimap scale already used the full world;
the wrong input was the rectangle being scaled.

CyMap.getMinimapCameraBounds samples the real engine scene in gameUpdate. A
5x5 screen grid includes corners, edges and interior hits. Ground intersection
fractions are converted from render cells to canonical world coordinates and
unwrapped relative to the camera across world seams. Their bounds describe the
visible terrain footprint, including camera zoom, orientation and window aspect.
Unready scenes, map transitions, globe mode, another foreground process and
insufficient intersections produce no frame, rather than a viewport-sized guess.

The Python layer samples at most ten times per second, separately from terrain
color refresh. Frame-only changes do not scan or redraw the full minimap raster.
Finite maps clip the outline; wrapping maps split it at the seam. Samples from
an old viewport are discarded. The existing camera-center and pending-click
markers, terrain colors, click navigation and saved dotmap coordinates remain.
The white frame uses two inward strokes (2 pixels) for visibility without
inflating the footprint. Very small frames retain their valid outer bounds.

No XML, save fields or gameplay/RNG calls are added. Ship the matching DLL,
CvEventManager.py and ViewportMinimap.py as part of the complete Assets update.
Internal regressions execute the production native sampler with Clang 23 and
the actual renderer with Python 2.4. Sunlight game evidence and master comparison
are retained in Build/PerformanceFinalCameraForum_2026-11-28.

Sunlight acceptance, T3622: zoom 0.4 measured 8.493x7.274 world plots; zoom 0.7
measured 18.905x14.208. Panning shifted the sampled left edge by 13.106 plots
at unchanged zoom. The inward 2px frame, zoom response and camera tracking were
confirmed in the real engine. No turn or save was requested and both candidate
RNG seeds stayed unchanged. Internal native and Python 2.4 regressions pass.
