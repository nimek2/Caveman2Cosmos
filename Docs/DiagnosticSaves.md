# Diagnostic Saves for Windows x86

## Install and send a report

Install the matching `CvGameCoreDLL.dll` and `C2CDiagnostics.exe` next to one another in `Assets`, together with this branch's BUG Python, configuration and text files. [The Clang build](../Tools/Clang/Build.py) builds both binaries. Keep the corresponding DLL and PDB for each release so that a developer can resolve addresses. No symbols need to be distributed to players.

In **BUG → General → AutoSave**, leave **Use background autosaves** and **Diagnostic Saves** on. Both default to on. **Extended Diagnostics** defaults to off. These controls are separate from the ten performance switches. Diagnostic snapshots require **V5** in single player. Turning background saves off or entering multiplayer disables diagnostic capture. The dispatcher checks the actual version written by `CvInitCore` before handing a diagnostic snapshot to the writer. Loading an old save does not change how subsequent snapshots are written.

1. Note the turn number and the last visible action. For a hang, leave the game running long enough for the monitor to collect stacks.
2. Open the Beyond the Sword profile and look in `Saves\single\Diagnostics\C2C-...\` for the session. Wait for the monitor to finish after exiting. The folder name contains the session start time as a hexadecimal Windows FILETIME followed by the process ID.
3. Share **Diagnostic.zip** and the turn number privately. Check its contents first. Saved games, memory dumps, paths and logs may contain personal data. Nothing is uploaded automatically. For a continuing game the archive is updated after saves and hang snapshots. An interrupted write leaves the previous ZIP available.

The latest saved turn is a regular `Turn_N.CivBeyondSwordSave` inside the ZIP. Extract it before loading. For any retained turn, including a delta, use Python 3 in a directory where the destination does not exist.

```sh
python3 Tools/RestoreDiagnosticSave.py Diagnostic.zip 1234 Turn_1234.CivBeyondSwordSave
```

Load with the same mod and assets. For an incident during the transition from N to N+1, start with N or the last completed save before N. Look for the last commands, phase and active object in `events.tsv`. The log helps reproduce the sequence manually. It does not record every input or provide automatic replay. After loading an existing game, an incident before the first successful diagnostic capture can leave a report without a save. Keep the source save in that case.

## Timing and storage

* The initial new-game save and subsequent world publications share the ordinary background snapshot when it is scheduled. Otherwise a dedicated V5 snapshot is taken, including when the normal interval or retention is zero. Only the normal autosave directory follows the engine retention limit. In Fluid mode the capture waits for publication on the game thread.
* Serialization still touches live objects synchronously. The existing x86 autosave thread writes the immutable capture. A separate x86 process reads completed files and writes a temporary ZIP32 before replacing the report. It also handles memory samples, hangs and crashes. Without a working monitor the autosave thread can still package completed saves, with reduced telemetry and no external dump service.
* Each session retains up to eight completed turn numbers in the last eight-turn window. Rewinding discards later references. Native files remain beside the ZIP. Older ZIP entries reuse identical 4 KiB blocks from the newest complete file when at least four match in the first 64 KiB. Otherwise they remain complete. V5 payloads are already compressed. Heavily changed inputs can require eight full entries.
* Allow space for the loose snapshots, current ZIP, replacement ZIP, dumps and ordinary saves. ZIP32 has a limit just below 4 GiB. Previous session folders are kept. Remove unneeded sessions after closing the game. A failed monitor launch or full disk can leave less information. Check the save timestamps and `BackgroundAutoSave.log`.
* The event ring holds 16,384 records across threads. Busy sessions can wrap before eight turns. A failed or incomplete record is skipped. The helper samples the process at turn changes and every ten seconds. A crash can be reported by the game's exception filter with up to five seconds for the external dump. Forced termination or an unavailable handler may leave no exception context.
* A pending End Turn with no phase or measured work completion for 30 seconds qualifies for a stack sample. Up to three dumps are attempted per session at least five seconds apart. Normal player time is excluded. Popup and diplomacy waits detected by the main update pause the timer. A long uninterrupted calculation may look like a hang. A loop that keeps reporting progress may evade detection. The monitor never terminates the game.
* After at least four completed samples the current duration is compared with the median of up to 32 prior samples. A turn must exceed both twice that median and the median plus 500 ms. A trigger outside an existing window enables detailed Python callback timing for the next three turns. Extended Diagnostics requests it continuously. The separate Python log file still follows the existing Autolog option.

## How to read a report

`build.txt` identifies the PE image and raw CodeView GUID plus age if available. Match that identity to the archived DLL and symbols. `session.txt` identifies the process session. `crash.txt` can include the exception code, address, thread and dump status. Open `Crash.dmp` or `Hang-1.dmp` through `Hang-3.dmp` in a debugger with matching symbols. A stack gives evidence about the failure location. Determining the cause may require reproducing the turn.

The TSV columns begin with event sequence, Windows tick in ms, thread ID, turn and label. The last four columns are numeric. Timings are inclusive and can overlap. The turn on a record can refer to the transition that produced the save. Use the explicit target turn on save events.

| Label | Values in order |
|---|---|
| config, viewport, assets, rng | Original [14-bit option mask](../Assets/Python/BUG/PerformanceOptions.py), extended mode, active player and map. Separate records give viewport settings, asset checksum and two RNG seeds. |
| phase, phase.us, total.ms | [Phase index](../Sources/TurnPhaseTiming.h), phase duration in µs, then total time, planning time, first preview and phased mode. Negative preview values mean unavailable. |
| save.capture, save.write | Turn, synchronous ms, diagnostic requested and diagnostic only. Writer reports turn, success, ms and raw KiB. ZIP work is separate. |
| player.us, paths, path.ms | Owner and player, city, unit times. Owner and searches, failures, iterations. Owner and total path ms. |
| top.player, top.city, top.unit, top.path | Up to 20 longest calls per category. Owner, object ID, group, µs. The following location or search record gives coordinates, role or iterations and failure. IDs may be unavailable. |
| current, current.xy | Sampled kind (−1 idle, 0 player, 1 city, 2 unit, 3 path), owner, ID, group and last coordinates. Treat concurrent samples as hints. |
| memory.KiB, address.KiB | Private, resident, peak resident KiB and page faults. Free virtual KiB, largest free KiB, region count and percentage outside the largest region. |
| slow.ms, baseline.ms | Elapsed time, prior median, remaining detailed turns and current detail flag. |
| order.*, viewport.*, unit.kill, fluid.* | Numeric action IDs, viewport movement, unit removal, RPC counts, queues, popups and publication. |

The performance controls expose representative activity. `redraw` gives pending flags and dirty tiles (1). `option` rows give the control number and two counters for new and coalesced route requests (2), AI plan lookups and accepts (3), production reviews and skips (4), worker lists and candidates (7), and trade-link evaluations and reuse (9). Unit, group and reach records cover 5. `map` gives total and visited plots for 6. Path summaries cover 8 and Fluid events cover 10. A missing row can mean no eligible work. These are workload counts, not estimates of time saved by an option.

## Verification

Run `python3 -B Test/DiagnosticSaves/test.py` and `python3 -B Test/SaveFormat/test.py`. For a release, compare the same Sunlight save with diagnostics off and on, holding V5, all performance switches and the autosave schedule constant. Check commands, RNG, reloaded state, ordinary save names and retention, task manager process lifetime, report size, capture time and elapsed time to regain control. Test missing helper, unwritable directory, a controlled crash and a blocked turn on a disposable session. Verify that matching symbols resolve the stacks and that the previous archive remains readable after interruption.
