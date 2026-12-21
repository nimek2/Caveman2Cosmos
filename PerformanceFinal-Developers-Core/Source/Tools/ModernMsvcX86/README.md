# LTO and PGO for the original Civilization IV x86 engine

The [clang-cl x86 runbook](ClangClX86.md) covers the LLVM full LTO experiment on a later Performance Final revision.

The experiment uses the GOG Beyond the Sword executable, C2C Performance Final `0b101470995a30d0fa93a6811706382fdc83a943`, and the x86 compiler MSVC `19.44.35230`. The compiler uses the VC 7.1 STL headers and ABI. The benchmark variants use `/O2 /GL /LTCG`. The instrumented link adds `/FASTGENPROFILE` and the optimized link adds `/USEPROFILE`.

The exact DLLs, PDBs, downloaded toolchain, rebuilt Xerces, profile and run outputs are in `Build/ModernMsvcX86Abi`. Use its `variants/lto`, `variants/train`, `variants/pgo`, `profile`, and `runs` directories to inspect or repeat that experiment. `artifact-hashes.json` records the hashes of the binaries, profile and other build inputs. `packages.lock.json` pins the Microsoft downloads. `source-compat.patch` reproduces the C2C source used in the benchmark from the pinned commit.

## Rebuild in a fresh workspace

Run from the repository root with PowerShell 7, Git, Windows `tar.exe`, Python 3.11 or newer, and Ninja. Keep the normal C2C x86 dependencies under `Build/deps`, including `Microsoft Visual C++ Toolkit 2003`, `Microsoft SDKs/Windows/v6.0`, Boost 1.32 and 1.55, and Python 2.4. The scripts also use the Windows SDK `10.0.26100.0` x86 UCRT import libraries from `Build/OpenCiv4/deps/msvc/Windows Kits/10`. The optional stock-STL ABI probe uses the MSVC `14.44.35207` headers from that same OpenCiv4 toolchain. `Tools/FBuild.exe` comes from the repository. Ninja can come from `Build/OpenCiv4/deps/ninja` or `PATH`.

```powershell
$work = & ./Tools/ModernMsvcX86/PrepareWorkspace.ps1
python "$work/RestoreInputs.py"
python "$work/BuildXerces.py"
& "$work/BuildNative.ps1" -Mode Lto
```

Run `RunProbe.ps1` to reproduce the ABI checks. Its three cases are the VC 7.1 control, the default MSVC 19.44 STL, and MSVC 19.44 with the VC 7.1 STL. `CheckExports.py` compares a built DLL with the imports captured by the probe. In the tested build it reports the same two missing delay imports as the working VC 7.1 reference DLL. The probe and benchmark tools accept `-GameRoot` for a different Beyond the Sword installation path.

The kit was verified in `Build/ModernMsvcX86KitCheck` using the retained Microsoft payload. It reconstructed the patched source, rebuilt Xerces and the DLL, ran all three ABI probes, and completed a four-turn Snofru smoke test in original Civ4. The state and RNG log matched the initial successful LTO smoke test at all five boundaries.

## Profile and measure Snofru

The benchmark starts from the original Snofru Atomic T742 save. It verifies SHA-256 `0744E0047E5D7DB0493DBFAA3058F2EC78F9D32160B24C3AA1991E4AFE887226`. The tested `Civ4BeyondSword.exe` has SHA-256 `90DBDBDCBD6C631C9D575881D0241D9A2012B1A5957BACBE68212745DA22174E`. `RunNative.ps1` defaults to the previous audited x86 asset snapshot and its pinned Git checkout in `Build/PerformanceFinalAudit_2026-11-10`. Use `-Checkout`, `-AssetRepository`, and `-Save` to provide those inputs at other paths. The controller overlays the test DLL, XML/Python assets, and test settings and restores the original files. The test define `C2C_PERFORMANCE_PORT_TEST` disables saving. These DLLs are benchmark artifacts.

```powershell
& "$work/RunNative.ps1" -Dll "$work/variants/lto/CvGameCoreDLL.dll" -Name lto-smoke -Turns 4
& "$work/BuildNative.ps1" -Mode Train
& "$work/RunNative.ps1" -Dll "$work/variants/train/CvGameCoreDLL.dll" -Name pgo-train-24 -Turns 24 -Train -StartupTimeout 420
& "$work/BuildNative.ps1" -Mode Pgo
& "$work/msvc/bin/Hostx64/x86/pgomgr.exe" /summary "$work/profile/CvGameCoreDLL.pgd"
& "$work/RunNative.ps1" -Dll "$work/variants/pgo/CvGameCoreDLL.dll" -Name pgo-120 -Turns 120 -StartupTimeout 600
& "$work/RunNative.ps1" -Dll "$work/variants/lto/CvGameCoreDLL.dll" -Name lto-120 -Turns 120 -StartupTimeout 600
python "$work/CompareNative.py" --lto "$work/runs/lto-120" --pgo "$work/runs/pgo-120" --training "$work/runs/pgo-train-24" --write-table
```

Use a new run name on each attempt. Training includes game startup, recalculation, and 24 turns. The controller calls `pgosweep /pid:<PID>` on the installed instrumented DLL before stopping the game. The runtime and sweep utility are in `msvc/bin/Hostx86/x86`. Use the `Hostx64/x86` copy of `pgomgr` for the summary. The working profile was `profile/CvGameCoreDLL!1.pgc` and its link log confirmed `126944 of 126945` functions optimized using profile data.

For a small source change, copy the previously merged PGD into the new build workspace and check the coverage reported by the `/USEPROFILE` link. Run the benchmark on the resulting DLL. Collect a fresh profile when the linker discards data for relevant code or when the retained profile no longer gives the required performance. The Snofru cross-compiler investigation retained the original profile files and linked the corrected DLL against a copy of the merged 120-turn PGD. [Determinism report](CrossCompilerDeterminism.md)

The timed runs use Stack Promotions off and the same full recalculation. The CSV measures T742–T861 and the state checks cover T742–T862, inclusive. The table includes total wall time, mean, P95, maximum, turns at or above 30 seconds, peak private and working-set MiB, founded cities and conquests. The state logs include player totals and both RNG seeds at every boundary, plus initial and final city, unit, and mission-group snapshots for the measured pair. The hook logs city events throughout the run and combat events from T832. `CompareNative.py` checks the build flags, DLL hashes, options, assets, timing hook and restoration before writing the table. The full historical table is `Build/PerformanceFinalForum_2026-11-10/ComparisonWithX64.md`. Use `--table` or `--legacy` to point to copies elsewhere.

If the controller was interrupted by a system restart, inspect `overlays.json` and `original-files` in its run directory. Use `RestoreInterruptedRun.ps1 -Name <run>` only with the game closed and before reusing the same installation. It checks destination paths, restores backed-up bytes, and verifies the save inventory.

## Verified 120-turn result

| Native x86 build | Total time | Mean turn | P95 | Peak private MiB | Peak working set MiB | Cities founded | Conquests |
|---|---:|---:|---:|---:|---:|---:|---:|
| VC 7.1 LTO reference | 0:24:23.169 | 12.19 s | 16.28 s | 1935.2 | 2033.2 | 33 | 47 |
| MSVC 19.44 LTO | 0:21:21.605 | 10.68 s | 13.71 s | 1934.2 | 2034.4 | 30 | 25 |
| MSVC 19.44 LTO + PGO | 0:21:31.760 | 10.76 s | 14.52 s | 1979.2 | 2078.6 | 40 | 46 |

Both MSVC 19.44 builds used `/O2 /GL /LTCG`, the same compatibility source, assets and game settings. The PGO run took 0.79% more wall time over 120 turns and 9.76% less over the first three turns with matching state and RNG. The player totals and game RNG first differed at T746, and map RNG first differed at T747. The detailed T742 snapshots matched. The detailed T862 snapshots and the city and combat event sequences differed. The full-run timing reflects these different simulations. The raw data and comparisons with VC 7.1 are in `Build/ModernMsvcX86Abi/comparison.json`.

The follow-up traced the first difference to the Great General's city at T745 and verified the fix on all three x86 build variants. [Great General city selection report](GreatGeneralRng.md)

## Failures already diagnosed

- **PGO with the installed VC 7.1 linker.** The original toolkit built `/GL /LTCG`, but its PGO instrumentation path required `pogodb71.dll`, which was missing. The verified PGO workflow uses the 19.44 compiler, linker, profiling runtime and sweep utility.
- **MSVC STL layout.** The original EXE delay-imports `CvMainMenuInfo::getScene()` with a `std::string` return. The stock 19.44 x86 string was 24 bytes with the short-string buffer at offset 0. VC 7.1 expects 28 bytes and offset 4. The probe found that the old caller read length 15 for the four-byte `SNFR` payload with the stock DLL. The legacy headers and STL import library produce the correct layout under the newer compiler.
- **`C1047` when linking Xerces.** The prebuilt Xerces 3.1.1 archive contains VC 7.1 `/GL` objects. `BuildXerces.py` rebuilds the original 299-file static release target with the newer compiler, old headers and the legacy XML feature selection. `RestoreInputs.py` verifies the Apache archive SHA-256.
- **Old CRT plus new compiler support.** `BuildNative.ps1` copies the legacy CRT archive into the workspace and removes its `ehvecdtr.obj` so the modern runtime can supply the array cleanup overloads. The isolated source adds the security-cookie glue. The resulting DLL still uses `MSVCR71.dll` and `MSVCP71.dll`, plus `VCRUNTIME140.dll` and UCRT services. The linker emitted `LNK4254` for the old `.CRT` section in the working build.
- **Crash reading unit graphics.** The conditional `tags ? tags[i] : NULL` made MSVC 19.44 return a pointer into a destroyed temporary `CvString`. `ArtTagProbe.cpp` reproduces the code generation. The patch calls `tags[i].c_str()` directly in the affected accessors. A diagnostic guard on the button lookup let startup advance but crashed later in `CvArtInfoUnit::getShaderNIF`. The completed smoke test used the accessor fix with the diagnostic guard removed.
- **Crash symbols.** Preserve the DLL and matching PDB together. `ReadNativeCrash.py <run> <variant>` reads the native dump from `runs/<run>` and looks for symbols in `variants/<variant>`. The original two crash traces are retained in `Build/ModernMsvcX86Abi`.
