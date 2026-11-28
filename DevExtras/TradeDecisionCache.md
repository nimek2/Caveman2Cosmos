# AI diplomacy decision caches

The follow-up [whole-category experiments](TradeCategory.md) were rejected
after in-game divergence. The isolated [bonus-unit index](BonusUnitIndex.md)
tests static candidate filtering with original decision and valuation order.
The measurements below describe the preceding exact-packet-cache experiment.

These changes share repeated diplomacy queries without changing the order of AI
actions or random-number calls. They add no save fields and change no exported
game-object layouts. The gameplay base tested was performanceFinal
`fff54b737da1ea95d7a99e725b992a9b31114019`.

## Evaluation memo

`TradeDecisionCache` wraps `CvPlayer::getTradeDenial`,
`CvPlayerAI::AI_dealVal` and `CvPlayerAI::AI_considerOffer`. An evaluation scope
surrounds `AI_doDiplo` and `AI_doPeace`; nested scopes share entries, and the
outer scope clears them on entry and exit. A later civilization can reuse the
same directed query made during that evaluation. Reversing the parties creates
a different key.

Keys include the query kind, both players, evaluation flags, change mode, and
every item in each ordered trade packet, including quantity and item flags.
Thus refusing 100 gold never implies refusing an otherwise different offer.
The denial dispatcher only reads item type/data, so its key uses those fields.

Supported categories are technologies, resources, gold, gold per turn, maps,
open borders, defensive pacts, embassies, rite of passage and free trade zones.
Other categories use the original path. Action-like queries and unaudited
categories are not replayed or memoized.

Deal implementation, deal cancellation and diplomacy callbacks suspend the
memo and invalidate it both before and after the operation. Epoch checks stop
an in-flight query from storing a result after a transaction. Player reset,
alive state, personality and team changes also invalidate and suspend the
relevant state. Full offer valuations/acceptance results never survive the
outer evaluation.

## Political refusals across turns

The technology-trade attitude refusal uses a directional team-pair snapshot of
the current attitude category and the maximum refusal threshold among alive
team members. A result can survive any number of turns while these exact
inputs remain unchanged. Team membership, personality and alive-state changes
invalidate the threshold summary; transitional callbacks calculate it live.

Human, war, vassal and worst-enemy checks remain live in their original order.
This caches the stable political predicate, not an entire technology-trade
decision. Technology ownership, monopoly value and the other dynamic tests
still use current state.

## Technology indices

A sorted, deduplicated XML index maps each technology to the units, buildings
and projects for which it is a prerequisite. Building entries include the
prerequisite of their special-building category. Dynamic production/world
checks remain in the original ascending item order. New game, reset, XML
database changes and modifier recalculation invalidate these indices.

Sorted known-technology lists are invalidated immediately on actual technology
ownership changes and on reset. They replace only unrotated technology scans;
randomly rotated candidate loops retain their original iteration and RNG order.

## Controls and diagnostics

The process environment variable `C2C_TRADE_CACHE_MODE=0` disables the new memo,
political-summary and indexed iteration paths. The default is enabled.

Build with `C2C_VERIFY_TRADE_CACHE` to enable an oracle that recomputes supported
queries through the original implementations. `C2C_TRADE_CACHE_VERIFY=1`
enables it at runtime. References bypass all three cache layers and compare
both the result and game/map RNG seeds. `C2C_TRADE_CACHE_ERROR` selects an audit
error file. These diagnostics are opt-in; the game test harness stops on an
audit error. `C2C_DIPLO_COST_PROFILE` adds query, hit/miss, policy, index,
reference and diplomacy-phase counters. Nested inclusive times must not be
summed. Reference time is excluded from enclosing profiler scopes, but remains
part of measured turn wall time.

## Validation and measured limits

`Test/TradeDecisionCacheRegression.py` compiled the actual cache runtime/core
against game stubs with the legacy compiler. It passed 96,000 political
reference comparisons after membership/personality/alive mutations, 200
unchanged turns, 2,000 original-query audits, directed packet/amount/mode keys,
nested transaction barriers, stale-write guards, technology acquisition and
removal, unsupported RNG actions, XML replacement and special-building cases.
A separate process verified disabled control mode.

The actual game used Clang 23.1.6 x86 Full LTO with retained PGO/CS-PGO, Sunlight
T3622–T3632, ten consecutive serial turns, Fluid disabled. All 11 recorded
player/RNG boundaries, three detailed world snapshots, both city/unit/group/
mission endpoints, city/combat events and game options matched the original
uninstrumented control. There were no reference mismatches or Python errors.

The natural trace produced 2,111 memo hits and 36,226 misses (5.506%). It did
not reach the political-refusal or XML-index paths, so an additional read-only
game probe made 10,080 technology-denial calls across 36 civilizations,
including 2,808 unique attitude refusals. Repeated responses and the recorded
initial world/RNG state matched. A separate private native probe passed 2,829
actual XML-index comparisons, 512 valuations, 512 acceptance queries and 256
direct denial queries across 128 directed player pairs. Repeated 100/500 gold
packets matched the original implementations. It executed no deal, preserved
RNG and the recorded initial world snapshot, and produced no audit errors.

The measured `AI_doDiplo` cost was 2.924290 s/turn versus 2.879802 s/turn in the
preceding diagnostic run. Measured CPU estimates were 3,754 and 3,771 MHz.
This establishes no meaningful speed gain on Sunlight. Expanded profiling,
different clocks and reference recomputation prevent treating these runs as
a normal-build end-to-end speed comparison. Existing-deal processing remains
a substantial cost (about 0.505 s/turn in the newly instrumented phase), and
the memo hit rate on this particular workload is low.

Artifacts in the repository's ignored `Build` tree:

- `Build/TradeDecisionCache_2026-11-28/Report.md` and `results.json`: results.
- `Build/TradeDecisionCache_2026-11-28/run-01`: ten-turn state/performance logs.
- `Build/TradeDecisionCache_2026-11-28/probe-01`: read-only denial matrix.
- `Build/TradeDecisionCache_2026-11-28/native-tests-final.log`: internal tests.
- `Build/TradeDecisionEngineProbe_2026-11-28`: private engine offer/XML probe.

The harness uses an isolated game installation, disables all saving, restores
its private DLL/scripts/settings and verifies that the original save and live
installation DLL are unchanged. The extra native test hook is private to the
experiment and is not part of the production source changes.
