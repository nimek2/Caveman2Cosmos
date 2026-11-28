# Whole-category refusal experiments: rejected

These experiments tested whether a common refusal could avoid many individual
diplomacy queries. They passed internal predicate/selection tests but did not
preserve the actual game's recorded simulation, so no new whole-category
cutoff remains in the active production source.

| Experiment | Included changes | First recorded mismatch |
|---|---|---|
| TradeCategoryWar_2026-11-28 | Technology/resource/war cutoffs and deferred resource prices | T3630 |
| TradeCategorySafe_2026-11-28 | Original resource-price calls, technology/war cutoffs and XML unit index | T3631 |

The first variant matched recorded player/RNG boundaries through T3629; its
seven-turn prefix measured 1.68% shorter turns. The second matched through
T3630; its eight-turn prefix measured 7.00% shorter turns (23.310203 to
21.677479 s/turn). These are preliminary matching-prefix measurements with
different measured clocks, not valid full-run production speedups. The
controller stopped on each first mismatch and restored its private files.

The engine contains mutable caches behind apparent read-only getters:
AI_baseBonusVal fills trade/nontrade bonus values and completes them in two
stages; integer rounding and live inputs make changing that first-read timing
unsafe without a deeper audit. AI_getAttitudeVal fills m_aiAttitudeCache on a
miss. A war refusal precheck can add that call even when the original victim
loop would never reach its attitude conjunct. This provides a candidate
mechanism for early cache warming; the specific first causal cached value
has not been traced. Logical implication alone does not prove that hoisting
these getters preserves the complete engine state.

Rejected source, DLL/PDB, internal tests and raw mismatch logs remain under
the two Build directories above, including Rejected.md. None of the rejected
resource-loop pruning, price reordering or war/technology category cutoffs is
enabled in the active source. The next isolated experiment is the
[bonus-unit XML index](BonusUnitIndex.md), which preserves all original
diplomacy decisions and resource valuation calls.

## City filtering investigation

The current `AI_cityTrade` accepts liberation before its other checks; human
offers and wartime transfers also bypass the later proximity refusal. For an
ordinary AI transfer, after the financial-trouble check, the receiving player
must have a city in the same `CvArea` within wrapped `plotDistance <= 18`.
The code currently finds the nearest such city, although it only needs to know
whether one exists within that range.

A lack of shared borders is not a proof of refusal: neutral gaps and the
earlier exceptions matter. A conservative distance-to-owned-territory/border
filter could prove that no receiving city lies within 18, provided those
exceptions and original denial precedence remain intact. The current
adjacency-count cache alone does not encode that distance. An index of the
recipient's cities would answer the exact criterion with fewer objects than
a territorial-border scan; an existence query could also stop at its first
qualifying city.

The autonomous city-gift loop separately counts the recipient's ownership
within each candidate city's footprint. A histogram built once per candidate
city could serve multiple recipients, with exact invalidation on ownership
changes and transactions. This is distinct from the 18-tile denial rule.

Initial profiling measured about 22 ms/turn in `diploCityGifts` only. That
counter does not include every city valuation in peace negotiations. No
heuristic city-distance filter is included in the current experiment.
