# Static unit candidates for bonus valuation

Profiling Sunlight identified resource-exchange valuation as about 1.09 s/turn
inside AI_doDiplo. Whole-category/early-price experiments changed the actual
simulation and were rejected; see [their record](TradeCategory.md). This
isolated experiment keeps every original diplomacy decision and resource
valuation call, and targets the full unit-info scans inside those calls.

`TradeDecisionCache::bonusUnits` returns sorted, deduplicated unit IDs related
to a bonus through an AND/OR training prerequisite or any nonzero bonus
production modifier. Modifier-only units must be included: AI_baseBonusVal
values production benefits independently of training prerequisites. Negative
modifiers are included too, keeping a conservative candidate superset.

AI_baseBonusVal and AI_bonusTrade iterate this list in original unit-ID order.
All original era, available-bonus, production, training, upgrade and strategic
checks remain live. In the denial path the original prerequisite test also
filters modifier-only candidates. Unrelated units contribute zero in the
original valuation and take no dynamic training/upgrade/value branch.

Only static XML relationships are cached. The list shares the technology
index's reset and XML/database invalidation, including modifier recalculation,
and its info-count fingerprint now includes bonus count. No game/save object
fields or exported Python API are changed.

The process variable `C2C_BONUS_UNIT_INDEX=0` disables the new iteration path;
the default is enabled. It also honors `C2C_TRADE_CACHE_MODE=0`, reference
queries, initialization and database-change bypasses.

With `C2C_VERIFY_TRADE_CACHE`, set `C2C_TRADE_BONUS_INDEX_VERIFY=1` to compare
every bonus list with an independent full scan of the actual XML. Audit errors
use `C2C_TRADE_CACHE_ERROR`; the harness stops on any error. `bonusUnitScan`
profiling records candidate-list sizes and scan time. Early-breaking denial
loops can visit fewer positions than their list size, so these counts are not
literal executed loop iterations.

`Test/TradeDecisionCacheRegression.py` compiles the actual runtime with the
legacy compiler. Its independent XML oracle covers prerequisite and
modifier-only membership, duplicate entries, negative modifiers and database
reset. The broader memo/policy/transaction/control-mode regressions remain in
that test.

The isolated in-game comparison is retained in
`Build/BonusUnitIndex_2026-11-28`: exact source/build hashes, private DLL/PDB,
`control-01`, `candidate-01`, `internal-index-tests.log`, `Report.md` and
`results.json`. Control and candidate use one Clang 23.1.6 x86 Full LTO +
PGO/CS-PGO DLL, differing only in the new iteration switch. Both retain the
preceding exact-packet cache. Ten serial Sunlight turns per run, full
recalculation first, Fluid/workers off, no excluded warmup. State, RNG, world
snapshots, decisions and events are compared with the original golden run.

## Verified Sunlight result

Both ten-turn runs passed all 11 recorded state/RNG boundaries, detailed
T3622/T3624/T3632 world snapshots, both decision endpoints and complete
city/combat event sequences. The native actual-XML oracle checked 1,870,748
unit/bonus pairs with zero mismatch. Original save/live DLL unchanged; private
files/settings/save inventory restored. No Python or audit errors.

| Measurement | Control | Index |
|---|---:|---:|
| Mean turn / control, s | 22.651600 | 21.369846 |
| P95 turn, s | 38.512562 | 37.117676 |
| Total ten turns, s | 226.516000 | 213.698455 |
| AI_doDiplo, s/turn | 2.944922 | 1.931487 |
| AI_bonusTradeVal, s/turn | 1.157196 | 0.137167 |
| Measured CPU estimate, MHz | 3745 | 3725 |
| Peak sampled private memory, MiB | 1195.1 | 1190.9 |
| Resource valuation calls | 415270 | 415270 |
| Listed unit candidate positions | 173780460 | 548556 |

Observed saving: 1.281755 s/turn (5.66%), or 12.817545 seconds across ten turns.
Diplomacy decreased 34.41%. Candidate-list positions decreased 99.684% while
the valuation call count and original decisions stayed unchanged. The measured
candidate clock estimate was slightly lower. This is one diagnostic pair,
not a fixed-frequency or repeated-trial general speed claim. P95 is the
nearest-rank maximum for ten samples.

The [invalidation audit](BonusValueInvalidation.md) records the existing
per-turn reset and technology hook plus additional dependencies needed for
any future multi-turn value reuse. The current change caches static XML
relationships; it does not extend the lifetime of dynamic resource prices.
