# Repository instructions

For native Beyond the Sword x86 builds with modern MSVC, LTO, or PGO, read [Tools/ModernMsvcX86/AGENTS.md](Tools/ModernMsvcX86/AGENTS.md) and the runbook in that directory. The verified build and benchmark artifacts are under `Build/ModernMsvcX86Abi`.

## Beyond the Sword Python API

- C2C's `CyPlot` has no `isNone()` method. For a mouse-over plot, use `plot = CyInterface().getMouseOverPlot()` and guard it with `if plot:`, as in `CvMainInterface.updatePlotHelp()`. To check for a missing plot inside an existing `CyPlot` wrapper, use its `getX()` or `getY()` result. Both return `-1` when the underlying plot pointer is null. See `Sources/CvPythonPlotLoader.cpp` and `Sources/CyPlot.cpp`.
- Before using a Python method in game code or a benchmark hook, verify the binding on the current branch. Search `Sources/CvPython*Loader.cpp` and `Sources/Cy*Interface.cpp` for the method and check the matching wrapper for its return values. C++ declarations and APIs from other Civ IV mods can differ from the Python bindings.
- For methods supplied by the BtS executable, check the API on the actual game runtime with `hasattr` and a minimal call when the argument or return contract is unclear. For example, `CyCamera.GetLookAt(point)` fills a supplied `NiPoint3`, and `CyCamera.GetZoom()` returns the zoom. Compiling with Python 2.4 checks syntax only. Run a short API check before starting a longer in-game test.
