# Economic validation outside AI scopes

The city bonus cache already checks local availability, access revision and a
validated economic-view revision before returning a cached count. Previously,
successful validation only recorded its proof inside EconomicReadScope. Outside
that scope a current observer could repeatedly validate the same unchanged
view, and the city fast path could remain ineligible.

Successful checks now record readRevision even outside a scope. Direct refresh
calls can also reuse this proof for the same map object, observer and current
global economic revision. Inside a scope, the existing scope-ID check remains.
Publication callbacks retain their original order. If a callback advances the
revision, the publisher does not certify its stale input revision. City raw and
corporation changes still invalidate cached availability; access changes retain
their independent revision checks. There is no new serialized field or turn TTL.

EconomicValidationRegression compiles the actual baseline/candidate publisher
and CvCity::getNumBonuses against the same model. In 100,000 stable bonus reads,
validation/guard calls fall from 100,000 to one, with one actual publication in
both versions. The same reduction applies to explicit refresh requests after a
foreign-only change, with no publication in either version. It checks resource
values, maps/observer isolation, local/access edits, blocked refreshes, callbacks,
nested scopes and map object replacement. Related publication, local-cache and
network regressions cover the existing native mutation paths.

Game comparison uses the retained performanceFinal e876dc8b4 control at
Build/ForumVsCurrent_2026-11-28/current-timing-01; it must not be rerun for this
experiment. Candidate and full results are retained under the common workspace's
Build/EconomicValidation_2026-11-28, including Report.md and results.json. Internal
operation counts are not a claim of seconds saved; use the completed game report.

The candidate completed 2 warm-up plus 10 measured Sunlight turns with all 13
recorded state/RNG boundaries, detailed snapshots and events matching control.
Mean time was 18.646275 vs retained 18.811591 s/turn: 0.165315 s (0.879%) shorter.
Candidate mean OS clock was 3780 vs 3876 MHz. One candidate versus the retained
control does not establish this small difference beyond run-to-run noise, and
does not confirm the targeted saving of at least 0.5 s/turn. The control was not
rerun.
