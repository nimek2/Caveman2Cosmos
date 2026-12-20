# 13. Smart Python Processing

Rebuild the game DLL and install the matching Python, BUG configuration and game text files. Under BUG → General → Misc, enable **Smart Python Processing** below Smart Plot Processing. It defaults to off and takes effect at the next round on Earth in single player. World Builder, Advanced Start, simultaneous turns and multiplayer are excluded. No save fields are added.

## Rules and fallback paths

* Smart Turn Processing (option 2) or option 13 can coalesce repeated AI updates with the standard DealUtil handler. A change in the number of deals forces dispatch on the next update within the burst. DealUtil still delivers DealCanceled at the usual point. An additional handler, scheduled work or a control transition preserves the original dispatch.
* Adaptive Empire Management (option 5) or option 13 uses the standard native score formula for Tech Diffusion when BUG permits it. The welfare calculation includes every live player slot, including NPCs. Changes to scores, team membership, vassals and game limits invalidate the score table. Trade connections depend on the researching player's capital and the other team's members. Changes to plot groups, ownership, cities, capitals and players invalidate those connections. Contact, open borders, war and tech ownership are checked live. The research rate and overflow can share one modifier. Custom score handlers retain Python.
* Option 13 caches nine named BUG settings for at most a round. BUG changes and reloads clear the cache. AI movement skips selection cycling only when the viewer is inactive, no unit or city is selected and autoplay is off.
* The event manager reports which worker and combat notifications have no listeners. The DLL can skip building their arguments. When cityDoTurn only has its stock handler, AI cities without King's Crusade, Great Zimbabwe or Montreal Biodome can skip it. Human cities retain advice. Registering, replacing or removing a BUG handler invalidates the snapshot immediately.
* Seven stock city predicates and three unit predicates run in the DLL. Eight additional read-only city checks run in Python after XML prerequisites pass. Unknown predicates keep their original order. The event effects themselves stay in Python.
* The standard message path uses the current BUG font and the interface queue. Non-forced information and display-only messages addressed solely to an inactive AI can be skipped. Forced, debug, autoplay and disabled-human cases retain delivery. Custom message handlers use Python.
* The woodland and volcano loops run in the DLL from their normal BeginGameTurn handlers. They preserve the load-time candidate order, both random streams and the point at which each fire or eruption applies its effects. The first shuffle of each list compares the EXE order and final map seed with a native shuffle on an independent copy. A mismatch keeps the EXE shuffle. Empty or oversized lists use the original loops. Python still handles rare effects, damage and notifications.

Register custom handlers through BUG. Directly changing function bodies or editing handler lists without using the registration API can bypass detection. Disable the option for modified rule sets that do this.

## Profiling

Enable **Profile Python calls** under BUG → Logging. The separate diagnostic switch defaults to off and works with option 13 either on or off. Enable game file logging and play two full rounds. At each round boundary the DLL writes the preceding interval to PythonTurns.log. Each line records turn, option state, module and function or event name, number of calls, total milliseconds and longest call. Timings are inclusive of nested work and include calls during the human part of the round. Avoid summing nested rows. The instrumentation covers the DLL's Cy call helpers, event dispatcher, outcome callbacks and world cycle callbacks. It cannot measure independent EXE calls into Python.

For a comparable run, reload the same save with the same gameplay settings and discard the first partial round. Compare the call counts and timings, then turn profiling off to measure whole-turn wall time.

## Tests

Run `python3 -B Test/SmartPythonProcessing/test.py` and `python3 -B Test/TurnRules/test.py`. These portable fixtures exercise the production research functions, cache invalidation, message routing, listener masks, timer aggregation, city and unit checks, and 30,000 forest and volcano cases against the Python rules. They do not simulate a complete game. On Windows verify the DLL load, score changes after diplomacy, deals, forest fires, combat messages, autoplay and city wonder effects.
