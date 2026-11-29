# Continuous Saves v5

Release v5 combines the packed save layout and shared-memory continuous saving developed under the internal v15/v16 experiment names. It reads native v4 saves and the retained packed development layout. Continuous snapshots identify their format as v5. Ordinary manual saves, Quick Saves and native autosaves also write packed v5 and retain legacy v4 loading. Save compatibility is specific to the gameplay branch: this does not make routeRev saves compatible with performanceFinal or original C2C. Older v4-only DLLs cannot read newly written v5 saves.

Continuous Saves is enabled by default in BUG General options. It captures the end of the completed world turn into `Saves/single/continuous`. Each file contains up to eight consecutive turns, with Zstd level 12 compression and delta construction in a separate process. The game sends its serialized body through a shared slot with a 256 MiB capacity. Completed turns replace the file atomically. A failed publication preserves its previous complete contents.

Native autosaves use the same immutable snapshot transport even when the additional Continuous Saves option is disabled. Serialization and submission remain on the main thread; the separate process compresses and publishes the file. With Fluid End Turns, capture waits for world publication, so it never reads a mutating world. A bounded queue preserves accepted requests, and the worker drains accepted jobs after the game exits. Initial autosaves are excluded from numeric autosave rotation. If the bridge cannot handle a request, the native autosave remains the fallback.

The performanceFinal port retains its road/rail plot fields and uses InitCore flag `0x200` for omitted default player tables. This flag describes the packed save layout; it is independent of modifier recalculation. It does not restore separate recalculation versioning.

Open the file through the standard Civ IV Load Game screen. A turn-selection dialog lists the newest turn first and preselects it as recommended. Selecting it permits fallback to the previous valid turn if the newest frame is damaged. Selecting an older turn requests that turn explicitly. The native v4 loader, manual saves and Quick Save have independent entry points. Continuous saving runs in single-player games.

Release archives include a native metadata header so the existing file browser can list them. The footer locates the compressed eight-turn archive. This adds one native shell to each file. A private runtime is bundled with the mod so players need no installed Python or Zstd tools.

## Build the release runtime

`BuildContinuousSave.ps1` builds the x86 codec shim and Python 2.4 bridge and assembles the Python 3 worker runtime. Pass the workspace root, a new output directory, Python 3 home, Zstd executable and the native zlib DLL. The generated `engine` files go beside `Civ4BeyondSword.exe`, and `mod/Assets` belongs in the mod. The mod source changes and the newly built v5 game DLL are also required. The bridge validates the tested BtS 3.19 load entry before installing its in-process dispatch. Internal archive tests run with `Test/ContinuousSaveRegression.py --zstd <zstd.exe>`.

## Historical v16 benchmark workspace

The scripts use PowerShell 7, Python 3, the retained x86 Clang and SDK inputs, Zstd 1.5.7, and the prepared Snofru harness and game copy under Build. The launcher checks the EXE hash and the harness restores the codec and any overlaid files after the run. The generated DLL, worker logs, intermediate files and archives live under Build.

```powershell
$workspace = 'C:/civ4-dev/Caveman2Cosmos'
$lab = Join-Path $workspace 'Build/PerformanceSave_2026-11-17'
$tools = Join-Path $lab 'checkout/Tools/SharedSave'
$python = (Get-Command python.exe).Source

& "$tools/BuildProxy.ps1" -WorkspaceRoot $workspace
& "$tools/RunSharedSave.ps1" -Lab $lab -Python $python -Mode capture
$archive = Join-Path $lab 'runs/v16-shared-capture/Snofru-T743.c2cstream'
& "$tools/RunSharedSave.ps1" -Lab $lab -Python $python -Mode load -InputSave $archive
& "$tools/RunSharedSave.ps1" -Lab $lab -Python $python -Mode load -Name 'v16-load-t744' -InputSave $archive -Turn 744
```

Use fresh run names on subsequent invocations. Pass `-Python` and `-Zstd` to select the local executables. The archive reader also accepts the earlier prototype's standalone and continuous archive signatures.

## In-game Quick Load experiment

`-WarmFrom` starts the game on a native checkpoint and triggers Quick Load after the game is initialized. The benchmark redirects one native Quick Load request to the supplied target, then restores the original instruction in the running process. A v16 archive target is expanded into shared memory before the timed request. The timer covers the request through the first update of the initialized target game. The benchmark writes a fresh checkpoint and gameplay state after timing.

```powershell
$native = Join-Path $lab 'runs/v15-sparse-plots-b'
$start = Join-Path $native 'BenchmarkCheckpoint_T745.CivBeyondSwordSave'
$target = Join-Path $native 'BenchmarkCheckpoint_T746.CivBeyondSwordSave'
& "$tools/RunSharedSave.ps1" -Lab $lab -Python $python -Mode load -Name 'warm-native' -WarmFrom $start -InputSave $target
& "$tools/RunSharedSave.ps1" -Lab $lab -Python $python -Mode load -Name 'warm-v16' -WarmFrom $start -InputSave $archive -Turn 746
```
