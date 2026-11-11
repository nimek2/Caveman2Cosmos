# Native Civ4 x86 LTO and PGO

- Start with `README.md`. The saved, tested experiment is in `Build/ModernMsvcX86Abi`. Use that workspace for the original DLLs, profiles, logs, minidumps, and benchmarks. Use `PrepareWorkspace.ps1` when a fresh build is needed.
- The original Beyond the Sword executable expects VC 7.1 STL and CRT binary layouts across the mod DLL interface. Preserve the legacy headers, import libraries, Boost.Python 1.32, Python 2.4, and the calling conventions. `RunProbe.ps1` verifies the `std::string` return used by the original executable.
- Build the pinned source with `source-compat.patch`. Preserve the explicit `c_str()` calls in `CvUnitInfo` and rebuild Xerces with the modern toolset. Read the troubleshooting notes before changing compiler or runtime flags.
- Use `BuildNative.ps1 -Mode Lto`, `-Mode Train`, and `-Mode Pgo` on the same source and toolchain. Collect `.pgc` from the instrumented DLL while Civ4 is running. Check the linker log and `pgomgr /summary` after the PGO link.
- Use the benchmark controller for in-game measurements and let it restore the installation. Run one game or compiler at a time. Compare all 121 state and RNG boundaries, detailed initial and final state, city and combat events. Report divergence explicitly and use the matching prefix when estimating a speed change for the same simulation.
- Keep generated binaries, profiles, user saves, installation backups, and dependencies under `Build`. The kit contains the scripts, the exact source patch, and package hashes for restoring the inputs.
