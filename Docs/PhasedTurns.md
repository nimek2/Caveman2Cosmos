# Phased single-player turns

Experimental, opt-in branch based on nimek2/Caveman2Cosmos at 27d6b2e4. This is the first single-threaded implementation. It targets the public fork. It has no dependency on the private PerformanceFinal worker, the renderer, or a particular build profile.

## Smart Turn Processing

Open **BUG Options > General > Misc** and check **Smart Turn Processing** below **Minimize AI Turn Slices**. It defaults to off. BUG saves the preference in the Main section of BUG Main Interface.ini. The DLL samples the setting at the next full world boundary. No restart is needed when changing the checkbox.

Use matching Assets and a rebuilt DLL. An explicit C2C_PHASED_TURNS value of 0 or 1 overrides the checkbox for repeatable benchmarks. Leave the variable unset for normal play. To clear it in a Windows command prompt before launching the game, use `set "C2C_PHASED_TURNS="`.

## Running the experiment

Build a fresh Windows DLL from this branch. Run the same binary twice from separate processes. Preserve a copy of the original save and use independent test saves. In the shell that starts Beyond the Sword, set the variables below. Use a different log name on each run because timing files append.

~~~bat
set "C2C_PHASED_TURNS=0"
set "C2C_TURN_TIMINGS=%TEMP%\sun-off.tsv"
~~~

For the second process use the following settings.

~~~bat
set "C2C_PHASED_TURNS=1"
set "C2C_TURN_TIMINGS=%TEMP%\sun-on.tsv"
~~~

The default is off. The new order starts at the next complete world boundary. A loaded legacy save can therefore run the old remaining activations and the first new batch in one interval. Discard that transition. No multiplayer, simultaneous turns, WorldBuilder or advanced start. The scheduler arms on Earth. Existing secondary-map processing stays in place and needs separate testing.

## Ordering and invariants

1. The existing engine retains control of activation, unit preparation and movement. Just before an AI controls units, refresh garrison requests for its current cities, including cities captured since settlement. Combat, visibility, ownership, connection checks and resource counts stay live.
2. Multiple trade-partner reassignment requests from plot-group rebuilds and war or peace during AI movement set a flag per affected player. A direct player-level route update clears that flag. Drain the remainder before world processing. This does not cache the legality of a trade or a move.
3. The existing world turn still processes deals, teams, maps and other effects. After the counter advances, the first normal activation starts the batch. Verify deals before settlement. Run player economic turns for living slots, then policy reviews, diplomacy and finalization. Repeat validation when cancellations reduce the deal count. The stable case has four global scans including doDeals.
4. Move civic and religious policy behind the economy pass. Preserve existing cooldowns. Stagger eligible religious reconsideration over five turns except during a golden age or without a state religion. Stagger peace-time diplomacy over three turns, with exceptions for war and financial trouble. Keep victory evaluation every turn.
5. Consume each settled player's marker once on activation. Death invalidates the marker. Tagged saves include remaining markers and pending routes. The same branch must handle reloads during this experiment. A stock DLL cannot be expected to honor outstanding markers. The compiled scheduler tests model marker restoration only. They do not exercise the game's save reader.
6. A city journals the initial value of each changed bonus. On reaching 16 distinct changes it reconstructs a dense snapshot. Flush in ascending bonus order. Plot batches sort and deduplicate touched indices. The existing pre-production flush stays in place. Overlapping blockades must not leave the deferral flag set when the effective network did not change.

The rotation of the phases is intentional. Economic settlement follows the preceding round of movement and precedes the next one. The human slot enters the same settlement pass. This changes gameplay, including the timing of city effects and AI actions. The player-turn event pairs now span the batch. Check Python listeners that expect adjacent begin and end events. This version uses sequential live city calculations and native diplomacy. It does not implement a fully immutable world snapshot, a simultaneous diplomatic proposal resolver, or speculative background decision-making.

## Portable checks

Use Python 3.9 or newer and g++. From the repository root run the following commands. The extractor accepts only the unmodified [Sunlight88 post 28](https://forums.civfanatics.com/threads/performance-x36-times-faster-and-beyond-less-memory-usage.705412/post-17010530) save or its ZIP. It uses about 1.3 GB of temporary space. Keep the save and the generated fixture outside the repository.

~~~sh
python3 Test/PhasedTurns/test.py
python3 Test/PhasedTurns/sunlight.py ../Test.CivBeyondSwordSave.zip ../sunlight.txt
python3 Test/PhasedTurns/test.py ../sunlight.txt
~~~

The first test compiles the real phase driver and engine adapter against a mock world. It covers exclusions, re-entry, death, restoration of pending markers, route coalescing, cascaded cancellations and 120 simulated rounds. The second test extracts the modified city and plot methods directly from Sources. External game effects are replaced by checksums. Both paths must agree on callback order, net changes and final resource values.

## Sunlight bookkeeping measurements

One Linux x86-64 run with g++ 14.2 and -O2. The original save contains 13,824 plots, 382 cities, 14,671 unit records and 1,200 deal records. The fixture uses actual city owners and arrays of 902 bonus entries. There are 42 live slots including NPCs. Events are synthetic. The benchmark alternates execution order for 120 pairs after six warm-up pairs. Values are milliseconds per workload.

| Workload | OFF median | ON median | OFF P95 | ON P95 |
| --- | ---: | ---: | ---: | ---: |
| 382 windows, zero dirty plots | 4.428 | 0.003 | 6.739 | 0.003 |
| 382 windows, three dirty plots each | 5.494 | 0.108 | 10.059 | 0.345 |
| Two windows per owner, one changed bonus per city | 0.534 | 0.012 | 1.313 | 0.015 |
| Twenty windows per owner, four changed bonuses per city | 8.108 | 0.405 | 21.368 | 1.541 |
| Two windows per owner, all 902 bonuses changed per city | 9.792 | 10.404 | 16.318 | 21.121 |

The dense case is slower. The simplified plot layout, synthetic edits and stub callbacks change the absolute costs. Never add these rows or apply these speedups to total turn times. The harness does not time the actual deal verifier, AI, pathfinding, engine, graphics or a complete Sunlight turn.

## Measuring full game intervals

The optional tab-separated log has no header. Columns contain starting turn, enabled flag, milliseconds, full deal scans and player-level route rebuilds. Timing begins on active-slot deactivation after automation, and ends after the next active-slot warnings. It includes intervening engine time but excludes earlier human auto-moves and the first fully responsive rendered frame. Keep resolution, presentation interval, camera, window visibility, CPU, build and automation fixed. Log at least 121 consecutive rounds per mode. Compare the same turn numbers with the included tool.

~~~bat
py -3 Test\PhasedTurns\compare.py "%TEMP%\sun-off.tsv" "%TEMP%\sun-on.tsv"
~~~

The script discards the first common round and reports median and nearest-rank P95. Repeat short runs from identical starting saves because military outcomes and world size can diverge. Check normal End Turn and autoplay, capture, overlapping blockade removal, war and peace, trade expiry, unit upgrades, diplomacy popups, elimination and tagged save/reload. Confirm one income and production tick per eligible slot and one unit activation per surviving player. Check defender requests, army activity and financial stability alongside timing. A Windows DLL build and these in-engine checks remain outstanding.
