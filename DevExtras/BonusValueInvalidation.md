# Resource valuation cache: invalidation audit

This is a source audit, not a change to the lifetime of cached AI decisions.
The isolated [unit candidate index](BonusUnitIndex.md) is tested separately.

## Existing behavior

`AI_baseBonusVal` already stores `m_aiBonusValue`, `m_aiTradeBonusValue` and
`m_abNonTradeBonusCalculated` per player/bonus. `AI_doTurnPre` calls the full
`AI_updateBonusValue()` on every civilization turn. That marks every bonus
uninitialized, and subsequent queries calculate values lazily.

Direct invalidation call sites currently found in Sources:

| Event/path | Current invalidation |
|---|---|
| Player AI turn preparation | All bonus values |
| Acquiring technology in CvTeam | All values of affected team members |
| Team merge | All values of affected members |
| Colony/empire split path | All values of the affected player |
| Player modifier recalculation | All values |
| Player AI save loading | All values |

`CvTeam::AI_updateBonusValue(BonusTypes)` provides a targeted invalidation
helper. This audit found no other direct source call sites invoking that
helper beyond its implementation/declaration. Additional requirements should
be checked against the exact event paths before using it for persistence.
The present per-turn blanket reset covers changes that lack finer hooks.

## Why technology alone is insufficient

The base value reads more than static unlocks:

- Unit training eligibility and upgrade availability, AND/OR bonus choices,
  counts of alternative resources, technologies, era and research-path length.
- Building eligibility, construction/obsolescence/limited-building state,
  building counts, city/coastal-city counts, commerce rates and religion/
  corporation counts. `canConstruct` itself uses mutable eligibility caches.
- Team and world project limits, `canCreate`, era and technologies.
- Best available route and route prerequisites.
- Own available amount and amounts held by alive, met civilizations for
  resource scarcity. A resource/network change abroad can change this term
  without a new technology or a change in the valuing player's borders.

The wrapper adds live corporation demand and marginal-value handling.
`AI_bonusTradeVal` further applies both players' city counts, a trade modifier,
treaty length and vassal/capitulation treatment. A long-lived base-value cache
should not be confused with a cached final price for every partner.

New/lost technologies, city founding/capture/loss, relevant building and
production eligibility changes, resource/network/import/export changes,
religion/corporation/civic effects, contact/alive changes, project/wonder
limits and route upgrades therefore require an explicit dependency policy.
This list is an audit map; it is not a proven complete event implementation.

## Preserving the current AI behavior

The existing value has two initialization paths: a cold trade calculation and
a later completion of nontrade buildings, or a cold full nontrade calculation.
The code divides intermediate integer contributions before combining the
two-stage result. Retaining a final value from a previous turn can therefore
change initialization semantics even when the obvious technology inputs did
not change. Changes to getter timing were rejected by the in-game experiments
recorded in [TradeCategory.md](TradeCategory.md).

Simply removing `AI_doTurnPre`'s reset and keeping the technology hook is not a
validated optimization. Adding immediate invalidations to events that currently
wait for the next turn can also change within-turn AI decisions.

The promising next design is to keep the original per-turn initialization
protocol while memoizing expensive structural contributions with exact
dependency versions. Cheap scarcity, available-resource and partner-price
terms should remain live. Any cached structural result must retain the
original raw integer/rounding and trade/nontrade calculation mode.

Before enabling reuse, a shadow diagnostic should compare proposed reused
values with original cold calculations at their original call locations,
record actual age/hits and which dependency changed, and leave all gameplay
returns unchanged. It should especially detect value changes without a tech
change. No multi-turn value reuse is enabled by the current source audit.
