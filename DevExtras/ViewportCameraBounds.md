# Native camera bounds across polar viewport rebases

The player reported vertical arrow/mouse-edge scrolling stopping inside the
world while minimap navigation still worked. Both input methods use the same
native camera. DLL picking/coordinate clipping and native camera limits are
separate contracts.

A preserved full scene switch skipped InitGraphics even when isWrapY changed
between a real non-wrapping pole and a rolling interior. This contradicted the
polar rebase's existing comment and left native initialization out of sync with
the active viewport. The full-switch path now compares the previous/new wrap
mode and requests native initialization for that transition only. Ordinary
interior strips and same-mode jumps retain their existing path.

InitGraphics resets the native eye and invalidates its look-at position (the
live test returned x=1000000). Capture the fractional look-at point, actual eye,
zoom, base pitch and base turn before it, then restore them. SetZoom is applied
by the next camera update: restoring the eye with SetCurrentPosition also
prevents the default native distance appearing during the current update.
Do not read GetDestinationPosition/GetTargetDestination as idle-state storage;
the game's bindings returned uninitialized values when idle.

ViewportWorldBoundaryRegression executes extracted production coordinate and
wrap functions on x86, plus checks the native initialization integration.
ViewportCameraRegression24 exercises the actual Python functions under Python
2.4, including ring aliases, fractional offsets, poles, terrain heights and a
native-reset eye differing from the saved eye. Real-game evidence and its
limits are recorded with the build; offline mocks alone are not native camera
or renderer confirmation. Save layouts and gameplay coordinates are unchanged.

Live-engine validation used an unchanged private copy of Cleopatra782. Native
camera initialization reset the eye and look-at state; the final helper restored
the saved eye immediately and the original zoom on the subsequent camera update.
South-pole departure/return and a full jump back to the village area preserved
fractional aim, eye offset (within 0.25 world units) and zoom 0.502461493.
Continuous camera translation then travelled forty world rows south and back,
exceeding the 26-row ring period. All three automatic labels disappeared outside
the resident viewport and returned once at their canonical plots (133,78),
(136,78), (132,81). PythonErr was empty. The probe had tracing and a suppressed
recalculation dialog; neither belongs in release. This is a functional engine
test, not a performance result. The player's intermittent arrow stop and original
long cross-land boat animation were not directly reproduced visually.
Evidence: shared Build/RiverBoatAutoViewport_2026-11-30/snapshot and
game-verification.json. Player saves and the live installation were untouched.
