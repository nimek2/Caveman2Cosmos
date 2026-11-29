# Commander/commodore removal cache invalidation

Port of master `e1903c0f700289f94164559ee8716a17e00dfb0e` (PR #1721), 2026-11-29.

Both performanceFinal and routeRev lacked the epoch advance when a commander/commodore role was removed with no remaining control points: the existing field-counter update was conditional on readiness. The master fix advances the corresponding epoch after releasing the role component, regardless of readiness. Ready field accounting, role-list removal, creation and early-return behavior are retained. No unit layout, XML or save format changes.

These branches already have a separate consumer-side safeguard: cached unit pointers are checked against the owner's live unit table, delayed death and readiness before use. The pre-port lifetime regressions passed on both branches. Consequently the master CTD was not reproduced on these branches; this port completes event-side invalidation while preserving their existing protection.

## Internal validation

Clang 23.1.6 native fixtures; no game or save was launched.

- New `CommandCacheRemovalRegression.py` extracts the actual production role setters and cache accessors. Before the port it reports eight missing-invalidation cases for exhausted commanders/commodores; after the port all 16 removal scenarios pass. Covers ready/exhausted roles, cached null/stale answers, live/deleted unit IDs, role/component lifetime, field counts, no-op and creation/domain guards.
- Existing `CommandCacheLifetimeRegression.py`: 20 cases pass both before and after, including inaccessible cached pointers, deleted IDs, exhausted/dying leaders and cleared bindings.
- Existing `CommandSelectionLifetimeRegression.py`: 16 full production slow-selector cases pass on each branch, including valid alternative leaders, removal, exhaustion, range, domain and field checks. Updated its fixture to include the actual `preferCommandLeader` helper and `CombatDisplayQuery` dependency used by the current selectors.

All three suites pass on both branches (52 primary scenarios per branch, plus lifecycle assertions). These are extracted-production-function fixtures, not a full DLL build or in-game benchmark. Retained evidence: `Build/CommandCacheRemoval_2026-11-29`, including `baseline-tests.json`, `after-tests.json` and per-branch logs. Other pending branch work is excluded from the commits.
