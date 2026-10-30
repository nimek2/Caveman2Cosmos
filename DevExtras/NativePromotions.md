# Native Promotions

The default-off **Combat - Native Promotions** game option gives newly produced
combat units an origin based on their city's immediate environment. The internal
option remains `GAMEOPTION_PROMOTIONS_NATIVE` for tagged-save compatibility.

Every matching environment with **at least four tiles in the centered 3x3** adds
an automatic city effect. The center counts. Tiles need not be owned or worked.
A forested hill counts for both groups; there is no limit on simultaneous effects.

| Origin | Environment | Unlocks |
| --- | --- | --- |
| Native Guerilla | Hills, peaks and features that count as peaks | Guerilla I |
| Native Woodsman | Forest, young/ancient/burnt forest | Woodsman I |
| Native Jungle | Jungle and bamboo | Jungle I |
| Native Heat | Desert, dunes, salt flats | Heat I (`PROMOTION_WARMTH1`) |
| Native Arctic | Taiga, tundra, permafrost, ice | Arctic I (`PROMOTION_COLD1`) |
| Native Wetland Combat | Lush, muddy, marsh | Wetland Combat I |
| Native Rugged Combat | Barren, rocky, badland, jagged, scrub | Rugged Combat I |
| Native Fieldsman | Grassland, plains | Fieldsman I |

Each origin contributes **+5 percentage points of withdrawal on its matching
terrain/features**, subject to the existing combat calculation. It remains on the
unit alongside later ranks, so the bonus is not copied into each existing rank.
Overlapping origins contribute independently. Existing pursuit and diminishing
return rules still apply.

Origins cannot be chosen with experience. Their earned icons remain visible.
With the option on, the corresponding first rank needs its origin in addition to
its existing requirements. With it off, existing manual-promotion rules apply.
Workers, settlers and units outside the corresponding combat line's eligibility
do not receive these origins.

Only the city's unit-production path grants origins. Arriving, remaining in a
city, recalculation, or loading a game never assigns them to existing units.
Effects are refreshed on loading, recalculation, normal autobuild, and immediately
before assigning a newly produced unit's building promotions. Losing qualifying
terrain removes the city effect but does not erase a unit's birthplace origin.

When the existing BUG **Battlefield Promotions** option is enabled, a qualifying
first-rank battlefield reward grants its missing origin and rank I together.
Native origins are excluded from the random candidate pool. Existing battlefield
probability, weighting, unit eligibility, technology and other prerequisites stay
in force; higher ranks use the normal chain.

## Save compatibility

Old tagged saves missing the named game option offer **Native Promotions
Detected**, with Yes/No to enable it. The ordinary modifier-recalculation prompt
is independent. Yes refreshes city effects immediately. Neither answer grants
origins to old units or removes their existing terrain promotions. Saving records
the explicit option value, so a later load of that new save does not ask again.
Reloading the untouched old save can offer it again.

New games and saves with an explicit on/off value receive no migration offer.
Raw saves cannot establish named-option absence, and network games receive no
local migration offer. Choose network-game options during setup.

## Implementation and verification

The eight XML promotions/buildings are in `Assets/Modules/NativePromotions`.
`NativePrereqPromotion` adds an option-aware prerequisite without overwriting
existing prerequisites. `bNative` blocks experience selection. Native effects use
the normal conditional building free-promotion mechanism, with movement grants off.

The `IntegrateCount` evaluator now forwards its configured distance to
`foreachRelated`; otherwise a radius-one count would silently use distance zero.

- `Test/NativePromotionsRegression.ps1`: production save-detection/popup extracts,
  enum/XML ordering, BUG registration and real Python 2.4 callbacks.
- `Test/NativePromotionsFeatureReview.py`: independent XML/census/icon checks and
  production C++ extracts for radius and paired battlefield awards. Compile and
  run its generated `Build/NativePromotionsTests/NativePromotionsFeatureReview.cpp`
  with the project compiler.
- `Build/NativePromotionsImplementation_2026-10-30`: shared-workspace staging,
  no-save in-game hook, logs, manifests, recovery and forum packaging records.

The split Codex census predicts 74 of 91 cities with at least one effect,
35 with multiple effects, and 119 total effects at the four-tile threshold.

## Forest/jungle split (2026-10-30)

Forests and jungle/bamboo count independently toward four tiles. Three of each
do not pool into an origin; four of each can grant both. Woodsman I-III retains
all forest values and its existing first strikes/animal modifiers. Jungle I-III
receives the previous jungle/bamboo feature attack (+10 each rank) and defense
(+15, +15, +20), keeping the same tech/rank requirements. Jungle III requires
Combat II. The new chain has no forest effects. This XML specialization split
also applies with Native origins disabled, when ordinary eligibility is used.

New origin and rank icons have rounded corners, transparent exterior and zero to
three stars. Source artwork/prompt metadata and safe gameplay verification are
retained in `Build/NativeJungle_2026-10-30`. Older combined-Woodsman saves should
accept modifier recalculation; existing promotions stay assigned, with the new
feature-specific values. Birthplaces are never inferred from current positions.
