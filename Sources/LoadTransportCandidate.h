#pragma once

// canLoadOntoUnit is a read-only capacity/type check. Reject non-transports
// before probing reachability and build the flood only for a real load option.
inline bool reachableLoadTransport(const CvUnit* passenger, const CvUnit* transport,
	CvReachablePlotSet& reachable, int range, bool& ready, UnitAITypes requestedRole)
{
	if (transport->AI_getUnitAIType() != requestedRole) return false;
	if (!passenger->canLoadOntoUnit(transport, transport->plot())) return false;
	if (!ready) { reachable.Populate(range); ready = true; }
	return reachable.find(transport->plot()) != reachable.end();
}
