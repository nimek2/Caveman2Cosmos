# Clang x86 for the original Civ4 engine

The experiment uses `performanceFinal` at `15a486dfccb34de1e2b54ab50b7013f560d277ee`. The compatibility patch applies to a private copy of `Sources`. LLVM 21.1.8 runs on a Windows x64 host and targets `i686-pc-windows-msvc`. The resulting `CvGameCoreDLL.dll` is large-address-aware x86.

The portable archive is `clang+llvm-21.1.8-x86_64-pc-windows-msvc.tar.xz`. Its SHA-256 is `749D22F565FCD5718DBED06512572D0E5353B502C03FE1F7F17EE8B8ACA21A47`. The retained copy is under `Build/ClangClX86`. [Official LLVM release assets](https://github.com/llvm/llvm-project/releases/expanded_assets/llvmorg-21.1.8)

## Rebuild

Run from the main C2C workspace with PowerShell 7, Git, Windows `tar.exe`, and Python 3.11 or later. Use the existing dependencies described in [the MSVC runbook](README.md). This kit reuses the saved FASTBuild config from `Build/MinimalAIDrawing/variants/current-viewport20-pgo`, the Xerces Ninja graph from `Build/ModernMsvcX86Abi/xerces-build`, the adjusted VC 7.1 CRT import library from `Build/MinimalAIDrawing/native`, and the compiler compatibility headers and modern x86 import libraries from `Build/CrossCompilerDeterminism`. Keep these inputs with the portable LLVM archive.

```powershell
$kit = './Tools/ModernMsvcX86'
$work = & "$kit/PrepareClangWorkspace.ps1" -Python python
& "$work/ProbeClangAbi.ps1"
& "$work/BuildClangXerces.ps1" -Jobs 6
& "$work/BuildClang.ps1" -Lto -Rebuild -Jobs 6
& "$work/LinkClangLto.ps1"
python "$work/CheckClangDll.py"
```

Point `$kit` at the Performance Final checkout if it is a linked worktree. `PrepareClangWorkspace.ps1` accepts `-Repository`, `-Name`, and `-LlvmArchive` for a different workspace or archive. The ABI probe and the benchmark must run from a Windows session that can execute the original x86 programs and write to the isolated game's temporary profile.

The DLL retains `/O2 /arch:SSE2 /MD /GR /EHsc`, uses `/Zc:wchar_t-`, and disables sized deallocation and thread-safe local static initialization to match the established x86 ABI. In Full LTO mode, `-flto=full` emits LLVM bitcode for both C2C and Xerces 3.1.1, and `lld-link` performs the link. Xerces builds in C++03 mode with the VC 7.1 headers. Preserve the original VC 7.1 STL and runtime, legacy Boost.Python, and Python 2.4. The local VC 7.1 header overlay updates dependent-type syntax, `offsetof`, a signed limit, and the x86 variadic argument macros without changing the type layouts.

FASTBuild 0.99 needs `.CompilerFamily = 'msvc'` for the Clang driver. Its dependency scanner can report `Failed to process includes` after Clang has emitted all the objects. The separate link script checks the compile log and exact expected object set before it runs LLD. Check the logs in `native-lto` and `variants/clang-lto` if the object check fails.

## Compatibility checks

The VC 7.1 caller reads the returned `std::string` from the Clang-built probe and checks the short-string layout, length, and capacity. The result should report `sizeof(std::string) == 28`, an inline buffer at offset 4, and the string `SNFR`. Check the final DLL's import and export report separately. The original engine has 1,207 delay imports and the tested Clang build adds zero missing imports relative to the working MSVC DLL. The same two optional imports are absent in both builds.

The first Clang LTO DLL faulted in MSVCR71 during XML logging. The crash dump pointed to log helpers that derived a varargs pointer from the address of the last named parameter. The compatibility patch uses compiler-backed `va_start` and passes preformatted strings through an explicit format. The full engine smoke test is required because the small ABI probe and export check did pass on the crashing build.

On that crash the controller briefly saw Civ4's crash-reporting child as a second game. The Windows Application event recorded `MSVCR71.dll`, exception `0xc0000005`, offset `0xfedc`. The process capture, minidump, and symbolized stack are in `Build/ClangClX86/runs/clang-lto-viewport20-4-crash-capture`. The temporary diagnostic controller and debugger source are in `Build/ClangClX86/harness`.

The repaired DLL loaded Snofru, completed a four-turn smoke test with a 20×20 viewport, and restored the installation. Player totals and both RNG values match the archived MSVC run through T745. The first different combat event occurs during T745 at (41, 10). Player 2 loses unit 622694 in the Clang run and unit 622599 in the archived MSVC run. Player totals and both RNG values first differ at T746. The reason for the different combat target is still open.

## Snofru benchmark

The runner checks the original Snofru Atomic T742 save and the GOG Beyond the Sword executable by SHA-256. It uses the archived BUG settings with viewports off, adaptive graphical paging on, Minimize AI Turn Time on, and Stack Promotions off. It runs the full recalculation before timing, records player totals and both RNG streams at every turn boundary, and writes city and combat event logs. The controller restores the temporary overlays and checks the original save inventory and hashes. There are no checkpoint saves. Use `-Viewport20` to reproduce the initial smoke test.

```powershell
& "$work/RunClangSnofru.ps1" -Turns 4
& "$work/RunClangSnofru.ps1" -Turns 120
python "$work/SummarizeClangSnofru.py" "$work/runs/clang-lto-viewports-off-120" --table
```

The 120 timed turns are T742–T861, ending at the T862 boundary. Results go to `Build/<workspace>/runs`. The existing benchmark comparison table is `Build/PerformanceFinalForum_2026-11-10/ComparisonWithX64.md`. The archived MSVC 19.44 adaptive-pager runs use revision `9fcea6497`. The timing comparison includes the source revision and any differences in the simulation.

The viewports-off Full LTO run completed all 120 turns in 20:57.544. Mean and P95 turn time were 10.48 s and 14.46 s. Peak private memory was 1,678.5 MiB and peak working set was 1,769.0 MiB. The run recorded 30 new cities and 35 conquests. A direct comparison with archived MSVC 19.44 LTO without PGO reproduced the T745 combat difference and T746 boundary difference. The same differences appear against archived MSVC LTO + PGO. The original installation and save inventory passed the restore checks. See `Build/ClangClX86/runs/clang-lto-viewports-off-120/clang-summary.json` for hashes, timing, and the first different combat event.

## Clang without LTO or PGO

Compile both C2C and Xerces to native x86 COFF and link with the same LLD and legacy runtime libraries. The output is `variants/clang-no-lto/CvGameCoreDLL.dll`. `-CaptureDecisionState` uses the archived decision snapshot hook to compare cities, units, groups, and missions against MSVC LTO at every boundary. The snapshots are collected between timed turns, and the hook produces no savegame checkpoints.

```powershell
& "$work/BuildClangXerces.ps1" -NoLto -Jobs 6
& "$work/BuildClang.ps1" -Rebuild -Jobs 6
& "$work/LinkClangLto.ps1" -NoLto
python "$work/CheckClangDll.py" --mode no-lto
& "$work/RunClangSnofru.ps1" -Mode No-Lto -Turns 120 -CaptureDecisionState
python "$work/SummarizeClangSnofru.py" "$work/runs/clang-no-lto-viewports-off-120" --mode no-lto --table
```

The original no-LTO run was stopped at T777 for the consistency investigation. Keep its logs separate from the corrected DLLs. Its first different production queue is at T745. The cause was signed overflow in the city culture percentage used by the building scorer. The saved values were valid. The Full LTO variant exposed a separate overflow when the contract broker added three turns to a process with no completion date. `Build/ClangClX86/ConsistencyInvestigation.md` records both reproductions, the repairs and the tie rules.

The corrected MSVC LTO, Clang without LTO or PGO, and Clang Full LTO builds match on all nine recorded boundaries from T742 through T750. The comparison includes both RNG seeds, player totals, cities, units, groups and missions, full production queues, and city and combat events. Evidence is in `Build/ClangClX86/consistency-production-fixed/comparison.json`. Historical 120-turn measurements use the earlier DLLs.

## Clang PGO

LLVM supports both Full LTO and ThinLTO. This experiment uses LLVM IR counters with `-fprofile-generate` and `-fprofile-use`. The retained MSVC `.pgd` and `.pgc` files are specific to MSVC. The host tar archive supplies the x64 profile library. `PrepareClangProfileRuntime.ps1` extracts the i386 library from `LLVM-21.1.8-win32.exe` using the repo's 7-Zip. It verifies the installer SHA-256 `0492C5C292E515EBBBC2533671E54C5895FE209E534812313F64257407233181` and checks the COFF architecture before placing the library in the workspace. The verified library SHA-256 is `CFDF9689D703FEC5BFAE9D404595D86206A802C2D2513762246CA5F781C074C2`. The x86 profile probe verifies that the library writes counters readable by the same version of `llvm-profdata`. [LLVM release assets](https://github.com/llvm/llvm-project/releases/expanded_assets/llvmorg-21.1.8) · [Clang PGO](https://clang.llvm.org/docs/UsersManual.html#profile-guided-optimization) · [ThinLTO](https://clang.llvm.org/docs/ThinLTO.html)

The shipped profile archive defines its own UCRT `fprintf` wrapper. LLD reports `_fprintf was replaced` when that definition collides with the old CRT import during Full LTO. The preparation script renames the wrapper inside the private profile archive with `llvm-objcopy` so that game code keeps the VC 7.1 import. The resulting archive SHA-256 is `E4694F9335989447FCB4A72E01976B1CE7D94930D7245999EBA6FB77922082C9`. [llvm-objcopy reference](https://llvm.org/docs/CommandGuide/llvm-objcopy.html)

```powershell
& "$work/PrepareClangProfileRuntime.ps1" -Archive './Build/ClangClX86/LLVM-21.1.8-win32.exe'
& "$work/ProbeClangProfile.ps1"
& "$work/BuildClangXerces.ps1" -ProfileMode Train -Jobs 6
& "$work/BuildClang.ps1" -Lto -Rebuild -ProfileMode Train -Jobs 6
& "$work/LinkClangLto.ps1" -ProfileMode Train
python "$work/CheckClangDll.py" --mode train
& "$work/RunClangSnofru.ps1" -Mode Train -Turns 4
& "$work/RunClangSnofru.ps1" -Mode Train -Turns 120
& "$work/MergeClangSnofruProfile.ps1"
& "$work/BuildClangXerces.ps1" -ProfileMode Pgo -Jobs 6
& "$work/BuildClang.ps1" -Lto -Rebuild -ProfileMode Pgo -Jobs 6
& "$work/LinkClangLto.ps1" -ProfileMode Pgo
python "$work/CheckClangDll.py" --mode pgo
& "$work/RunClangSnofru.ps1" -Mode Pgo -Turns 120
python "$work/SummarizeClangSnofru.py" "$work/runs/clang-pgo-viewports-off-120" --mode pgo --table
```

Train and rebuild in the same workspace so the Unity translation-unit paths match the names in the profile. Keep the library variants separate under `xerces-lto`, `xerces-lto-train`, and `xerces-lto-pgo`. At the final training boundary the benchmark's training-only Python binding calls `__llvm_profile_write_file` before reporting completion to the controller. The controller can then close Civ4 after the profile is on disk. The training run has instrumentation overhead and is excluded from the performance table.

The instrumented run completed T742–T862 in 41:17.941. LLVM merged 40,302 function records and 265,096 counter blocks. Of those, 16,851 functions had at least one nonzero counter. The profile, detailed summary, and input hashes are under `Build/ClangClX86/profile`. Against plain Clang Full LTO, training player totals first differ at T759, gameplay RNG at T760, and map RNG at T761.

The optimized DLL completed T742–T862 in 19:08.248 at 9.57 s per turn. P95 was 14.76 s. Peak private memory was 1,690.3 MiB and peak working set was 1,775.0 MiB. It recorded 35 new cities and 37 conquests. It matched training player totals and both RNG streams at all 121 boundaries, along with the city and combat logs. Against plain Clang Full LTO, the measured total fell 8.69%. Over the first 16 turns with matching player totals and RNG, the total fell from 79.039 s to 71.527 s, a 9.50% reduction. The sampled mean CPU clock was 3.996 GHz for PGO and 3.889 GHz for LTO. The comparisons between Clang and MSVC use different source revisions and diverge at T746. See `Build/ClangClX86/runs/clang-pgo-viewports-off-120/clang-summary.json` for the measurements and checks.
