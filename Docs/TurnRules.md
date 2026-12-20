# Reducing AI turn calls to the EXE and Python

Build the DLL and install the matching Python files. The changes reuse the [performance settings](PerformanceOptions.md) and add no saved fields. Simulation settings are sampled at a full world boundary. Limit Scene Redraw retains its own between-turn gate.

| Setting | Work avoided |
|---|---|
| Smart Task Management (workers) | For AI players, a build lookup keeps a worker ID and checks its current capability on reuse. Ordinary builds skip the Python result cache and continue normal DLL validation. Bonus builds check live resources, water, availability, the Greater Great Farmer option and placement rules. |
| Adaptive AI Management (empire) | Each regular scoreboard refresh scores each player slot once and accumulates team totals in the same pass. The original tie order, rank notifications and history updates remain. Victory and final scores still go to Python. |
| Smart Pathfinding | AI groups using CvPathGenerator skip the reset of the legacy FAStar pathfinder. Legacy builds and human groups keep it. The interface finder is independent. |
| Adaptive AI Management (cities) | AI cities share a per-team check for higher wealth, research, culture and espionage processes. Learning or losing a technology invalidates the team row. |
| Smart Turn Processing | The AI samples Minimize AI Turn Slices once per EXE update burst. Repeated gameUpdate dispatches in the same burst can be skipped while the viewer is inactive. Turn, player and control transitions still dispatch events. |
| Limit Scene Redraw | Repeated minimap and center changes use one entry per affected plot. A center read refreshes it immediately. Removing the center clears the departing unit, and unchanged centers keep their existing entity. A full minimap refresh subsumes individual repaints. Movement and combat animation queues remain live. |

The standard CvGameUtils methods are the reference for TurnRules.inl. Update both and run the comparison tests when changing them. CvGameInterface.turnRuleMask checks the BUG dispatcher once per round. An extra handler, listener, explicit default or callback logging retains the Python route. Registering handlers through BUG invalidates the affected fast paths immediately. Additional gameUpdate hooks and BugUtil deferred calls retain event delivery. Missing capability information disables the corresponding shortcuts. Use the BUG registration API for custom rules. Direct replacement of Python source or direct edits to internal handler lists bypass registration notifications.

Run `python3 -B Test/TurnRules/test.py` and `python3 -B Test/LimitSceneRedraw/test.py`. These tests compile the DLL routines against portable fixtures. The score comparison runs the shipped Python scoring code on the same inputs. The fixture with 40 slots replaces 820 score requests with 40 native evaluations. A worker in the last of 500 slots takes 1,499 capability checks for 1,000 identical lookups, including the first scan.

For a Windows smoke test, load the same save with the options disabled and enabled, allow one full round to elapse and compare rankings, worker orders, process choices and active-turn events. Check entering diplomacy, switching maps, loading a save, moving a stack and losing its displayed unit. Measure whole turns separately from the synthetic tests.
