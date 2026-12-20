//	Class representing a set of plots reachable in a fixed number of tiles with given flags

#include "FProfiler.h"

#include "CvGameCoreDLL.h"
#include "CvCity.h"
#include "CvGameAI.h"
#include "CvGlobals.h"
#include "CvMap.h"
#include "CvPlot.h"
#include "CvReachablePlotSet.h"
#include "CvSelectionGroup.h"
#include "CvInfos.h"
#include "CvUnit.h"
#include "SmartMap.h"
#include "SmartPath.h"
#include "SmartUnitProcessing.h"
#include "TravelCache.h"
#include "UnitWork.h"
#include <cstdlib>

CvReachablePlotSet::const_iterator::const_iterator(const CvReachablePlotSet* parent, stdext::hash_map<CvPlot*,CvReachablePlotInfo>::const_iterator& itr) : m_parent(parent)
{
	m_itr = itr;
}

CvReachablePlotSet::const_iterator& CvReachablePlotSet::const_iterator::operator++()
{
	PROFILE_EXTRA_FUNC();
	do
	{
		++m_itr;
	} while( m_itr != m_parent->end().m_itr && m_itr->second.iStepDistance > m_parent->m_iRange );

	return (*this);
}

bool CvReachablePlotSet::const_iterator::operator==(const const_iterator& other) const
{
	return other.m_itr == m_itr;
}

bool CvReachablePlotSet::const_iterator::operator!=(const const_iterator& other) const
{
	return other.m_itr != m_itr;
}

CvReachablePlotSet::const_iterator& CvReachablePlotSet::const_iterator::operator=(const const_iterator& other)
{
	m_itr = other.m_itr;
	m_parent = other.m_parent;

	return (*this);
}

CvPlot*	CvReachablePlotSet::const_iterator::plot() const
{
	if ( m_itr == m_parent->end().m_itr )
	{
		return NULL;
	}
	return m_itr->first;
}

int CvReachablePlotSet::const_iterator::stepDistance() const
{
	if ( m_itr == m_parent->end().m_itr )
	{
		return MAX_INT;
	}
	return m_itr->second.iStepDistance;
}

int CvReachablePlotSet::const_iterator::outsideBorderDistance() const
{
	if (m_itr == m_parent->end().m_itr)
	{
		return MAX_INT;
	}
	return m_itr->second.iOutsideOwnedDistance;
}

int CvReachablePlotSet::const_iterator::getOpaqueInfo(int iActivityId) const
{
	if (m_itr == m_parent->end().m_itr)
	{
		return 0;
	}
	return m_itr->second.iOpaqueInfo[iActivityId];
}

void CvReachablePlotSet::const_iterator::setOpaqueInfo(int iActivityId, int iValue)
{
	if ( m_itr != m_parent->end().m_itr )
	{
		*(int*)&(m_itr->second.iOpaqueInfo[iActivityId]) = iValue;
	}
}

CvReachablePlotSet::CvReachablePlotSet(const CvSelectionGroup * group, int iFlags, int iRange, bool bCachable, int iOutsideOwnedRange)
{
	m_group = group;
	m_origin = group ? group->plot() : NULL;
	//	Always include move-through-enemy flag when constructing reachable sets
	//	because otherwise any flagless move that tries to target a tile to attack
	//	(so has an enemy in its terminal node) will register as unreachable
	m_iFlags = iFlags | MOVE_THROUGH_ENEMY;

	m_iRange = -1;
	m_iOutsideOwnedRange = iOutsideOwnedRange;
	m_bCachable = bCachable;
	m_reachablePlots = NULL;

	if ( iRange != -1 )
	{
		Populate(iRange);
	}
}

CvReachablePlotSet::~CvReachablePlotSet()
{
	SAFE_DELETE(m_reachablePlots);
}

CvReachablePlotSet::const_iterator CvReachablePlotSet::begin() const
{
	PROFILE_EXTRA_FUNC();
	CvReachablePlotSet::const_iterator result = CvReachablePlotSet::const_iterator(this, (!m_proxyTo ? m_reachablePlots->begin() : m_proxyTo->m_reachablePlots->begin()));

	while (result != end() && result.stepDistance() > m_iRange)
	{
		++result;
	}
	return result;
}

CvReachablePlotSet::const_iterator CvReachablePlotSet::end() const
{
	return CvReachablePlotSet::const_iterator(this, (!m_proxyTo ? m_reachablePlots->end() : m_proxyTo->m_reachablePlots->end()));
}

CvReachablePlotSet::const_iterator CvReachablePlotSet::find(CvPlot* plot) const
{
	if ( !m_proxyTo )
	{
		return CvReachablePlotSet::const_iterator(this, m_reachablePlots->find(plot));
	}
	CvReachablePlotSet::const_iterator result = m_proxyTo->find(plot);

	if (result.stepDistance() <= m_iRange)
	{
		return result;
	}
	return end();
}

int CvReachablePlotSet::getRange() const
{
	return !m_proxyTo ? m_iRange : m_proxyTo->m_iRange;
}

void CvReachablePlotSet::setRange(int iRange)
{
	if (!m_proxyTo)
	{
		m_iRange = iRange;
	}
	else m_proxyTo->m_iRange = iRange;
}

#include "ReachReuse.inl"

// The LRU owns one reference. Live callers retain their backing maps across
// nested AI decisions, explicit clears and replacement of stale entries.
struct CvReachablePlotSetCacheEntry
{
	bst::shared_ptr<CvReachablePlotSet> plotSet;
	const CvUnit* head;
	ReachReuse::Profile profile;
	ReachReuse::Stamp revision, tactical, used;
	int members, options;
};

enum { PLOT_SET_CACHE_SIZE = 16 };
static CvReachablePlotSetCacheEntry CachedPlotSets[PLOT_SET_CACHE_SIZE];
static ReachReuse::Stamp nextLRU = 0;

void CvReachablePlotSet::ClearCache()
{
	PROFILE_EXTRA_FUNC();
	for (int i = 0; i < PLOT_SET_CACHE_SIZE; ++i)
		CachedPlotSets[i].plotSet.reset();
}

void CvReachablePlotSet::selectBackingSet(int iRange)
{
	PROFILE_EXTRA_FUNC();
	// The local lookup precedes shared trace validation and also handles
	// unbounded ranges. Invalidate it conservatively on any world change.
	m_proxyTo.reset();
	const CvUnit* head = m_group->getHeadUnit();
	const int members = m_group->getNumUnits();
	const int options = SmartUnits::enabled | (TurnIndexes::mapEnabled << 1) | (SmartPath::enabled << 2);
	const CvPlot* origin = m_group->plot();
	// Lazy sector initialization advances the clock. Do it before stamping
	// the first entry so an immediate repeat keeps its activity notes.
	if (SmartUnits::enabled && TurnIndexes::mapEnabled && SmartPath::enabled
		&& !TurnIndexes::sectors.width && origin)
		TurnIndexes::localChange(*origin);
	ReachReuse::Profile profile = {};
	if (head)
		profile = ReachReuse::profile(head, m_group->getTeam(), 0, m_iFlags, m_iOutsideOwnedRange, 0);

	CvReachablePlotSetCacheEntry* slot = CachedPlotSets;
	for (int i = 0; i < PLOT_SET_CACHE_SIZE; ++i)
	{
		CvReachablePlotSetCacheEntry& entry = CachedPlotSets[i];
		const CvReachablePlotSet* set = entry.plotSet.get();
		if (!set) { slot = &entry; break; }
		if (set->m_group == m_group && set->m_origin == origin
			&& set->m_iFlags == m_iFlags && set->m_iOutsideOwnedRange == m_iOutsideOwnedRange)
		{
			slot = &entry;
			if (entry.revision == UnitWork::reachRevision() && entry.tactical == TurnIndexes::sectors.clock
				&& entry.options == options && entry.members == members && entry.head == head && entry.profile == profile)
			{
				// Extending a shared hash map could invalidate an outer iterator.
				if (iRange > set->m_iRange && !entry.plotSet.unique())
				{
					bst::shared_ptr<CvReachablePlotSet> copy(new CvReachablePlotSet(m_group, m_iFlags, -1, false, m_iOutsideOwnedRange));
					copy->m_reachablePlots = new ReachReuse::Plots(*set->m_reachablePlots);
					copy->m_iRange = set->m_iRange;
					entry.plotSet.swap(copy);
				}
				entry.used = ++nextLRU;
				m_proxyTo = entry.plotSet;
				return;
			}
			break;
		}
		if (entry.used < slot->used) slot = &entry;
	}

	m_proxyTo.reset(new CvReachablePlotSet(m_group, m_iFlags, -1, false, m_iOutsideOwnedRange));
	m_proxyTo->m_reachablePlots = new ReachReuse::Plots();
	slot->head = head;
	slot->members = members;
	slot->profile = profile;
	slot->options = options;
	slot->revision = UnitWork::reachRevision();
	slot->tactical = TurnIndexes::sectors.clock;
	slot->used = ++nextLRU;
	slot->plotSet = m_proxyTo;
}

void CvReachablePlotSet::Populate(int iRange)
{
	PROFILE_FUNC();

	if (m_bCachable)
	{
		selectBackingSet(iRange);
	}
	else if ( m_reachablePlots == NULL )
	{
		m_reachablePlots = new stdext::hash_map<CvPlot*,CvReachablePlotInfo>();
	}
	else
	{
		m_reachablePlots->clear();
		m_iRange = -1;
	}
	m_iRange = getRange();

	if (m_iRange < iRange)
	{
		std::vector<std::pair<CvPlot*,int> > seedPlots;
		ReachReuse::Record record;

		if ( m_iRange == -1 )
		{
			stdext::hash_map<CvPlot*, CvReachablePlotInfo>* reachablePlots = (!m_proxyTo ? m_reachablePlots : m_proxyTo->m_reachablePlots);

			CvReachablePlotInfo	info;

			memset(&info, 0, sizeof(info));
			info.bCanExpand = true;

			(*reachablePlots)[m_group->plot()] = info;
			// Extensions depend on the order of an existing frontier. Only
			// fresh searches are shared, with an exact range and border key.
			if (m_bCachable && record.prepare(*m_group, m_iFlags, iRange, m_iOutsideOwnedRange, *reachablePlots))
			{
				if (ReachReuse::verify())
				{
					CvReachablePlotSet fresh(m_group, m_iFlags, iRange, false, m_iOutsideOwnedRange);
					if (UnitWork::totals()) ++UnitWork::totals()->reachVerified;
					if (!ReachReuse::equal(*reachablePlots, *fresh.m_reachablePlots))
					{
						if (UnitWork::totals()) ++UnitWork::totals()->reachMismatch;
						gDLL->logMsg("UnitWork.log", "Reachable set mismatch, using fresh expansion.\n", false, false);
					}
					reachablePlots->swap(*fresh.m_reachablePlots);
				}
				setRange(iRange);
				m_iRange = iRange;
				return;
			}
			seedPlots.push_back(std::make_pair(m_group->plot(),0));

			m_iRange = 0;
			setRange(0);
		}
		else
		{
			for(CvReachablePlotSet::const_iterator itr = begin(), itrend = end(); itr != itrend; ++itr)
			{
				// A valid destination need not be a valid step to another plot.
				if (itr.stepDistance() == m_iRange && itr.m_itr->second.bCanExpand)
				{
					seedPlots.push_back(std::make_pair(itr.plot(), itr.outsideBorderDistance()));
				}
			}
		}
		enumerateReachablePlotsInternal(iRange - getRange(), getRange()+1, seedPlots, record.slot ? &record : NULL);
		record.finish();
		setRange(iRange);
	}

	m_iRange = iRange;
}

bool CvReachablePlotSet::canMoveBetweenWithFlags(const CvSelectionGroup* group, const CvPlot* pFromPlot, const CvPlot* pToPlot, int iFlags)
{
	if (group->getDomainType() == DOMAIN_SEA)
	{
		// Can't cross diagonally across 'land'
		if (pFromPlot->isWater() && pToPlot->isWater()
		&& !GC.getMap().plot(pFromPlot->getX(), pToPlot->getY())->isWater() && !GC.getMap().plot(pToPlot->getX(), pFromPlot->getY())->isWater()
		&& !group->canMoveAllTerrain())
		{
			return false;
		}

		// If told to allow adjacent coasts to be included in the generated set, do so now.
		if ((MOVE_ALLOW_ADJACENT_COASTAL & iFlags) != 0)
		{
			if (pFromPlot->isWater() && pToPlot->isCoastalLand())
			{
				return true;
			}
			if (!pFromPlot->isWater() && !pFromPlot->isFriendlyCity(*group->getHeadUnit(), true))
			{
				return false;
			}
		}
	}

	if (GC.getGame().isOption(GAMEOPTION_UNSUPPORTED_ZONE_OF_CONTROL))
	{
		const TeamTypes eTeam = group->getTeam();
		const PlayerTypes eOwner = group->getHeadOwner();

		// ZoC don't apply into cities of the unit owner
		if (pToPlot->getPlotCity() == NULL || pToPlot->getPlotCity()->getTeam() != eTeam)
		{
			// Fort ZoC
			const PlayerTypes eDefender = pFromPlot->controlsAdjacentZOCSource(eTeam);
			if (eDefender != NO_PLAYER)
			{
				const CvPlot* pZoneOfControl = pFromPlot->isInFortControl(true, eDefender, eOwner);
				const CvPlot* pForwardZoneOfControl = pToPlot->isInFortControl(true, eDefender, eOwner);
				if (pZoneOfControl != NULL && pForwardZoneOfControl != NULL
				&& pZoneOfControl == pToPlot->isInFortControl(true, eDefender, eOwner, pZoneOfControl)
				&& !group->canIgnoreZoneofControl())
				{
					return false;
				}
			}
			// City ZoC
			if (pFromPlot->isInCityZoneOfControl(eOwner) && pToPlot->isInCityZoneOfControl(eOwner) && !group->canIgnoreZoneofControl())
			{
				return false;
			}
		}
		// Promotion ZoC
		if (GC.getGame().isAnyoneHasUnitZoneOfControl() && !group->canIgnoreZoneofControl()
		&& pFromPlot->isInUnitZoneOfControl(eOwner) && pToPlot->isInUnitZoneOfControl(eOwner))
		{
			return false;
		}
	}
	return moveToValid(group, pToPlot, iFlags);
}

void CvReachablePlotSet::enumerateReachablePlotsInternal(int iRange, int iDepth, std::vector< std::pair<CvPlot*,int> >& prevRing, ReachReuse::Record* record)
{
	PROFILE_EXTRA_FUNC();
	if (iRange > 0 && !prevRing.empty())
	{
		std::vector<std::pair<CvPlot*,int> >	nextRing;

		stdext::hash_map<CvPlot*, CvReachablePlotInfo>* reachablePlots = (!m_proxyTo ? m_reachablePlots : m_proxyTo->m_reachablePlots);

		for (std::vector<std::pair<CvPlot*,int> >::const_iterator itr = prevRing.begin(), itrend = prevRing.end(); itr != itrend; ++itr)
		{
			foreach_(CvPlot* pAdjacentPlot, (*itr).first->adjacent())
			{
				if (reachablePlots->find(pAdjacentPlot) == reachablePlots->end())
				{
					const ReachReuse::Result result = ReachReuse::evaluate(m_group, *itr->first, *pAdjacentPlot, m_iFlags);
					const int outside = result != ReachReuse::BLOCKED && itr->first->getTeam() != m_group->getTeam()
						? itr->second + 1 : 0;
					if (record && record->slot) record->add(*itr->first, *pAdjacentPlot, iDepth, outside, result);
					if (result != ReachReuse::BLOCKED)
					{
						CvReachablePlotInfo info = {};
						info.iStepDistance = iDepth;
						info.iOutsideOwnedDistance = outside;
						info.bCanExpand = result == ReachReuse::THROUGH
							&& (!outside || m_iOutsideOwnedRange == -1 || outside < m_iOutsideOwnedRange);
						(*reachablePlots)[pAdjacentPlot] = info;

						if (info.bCanExpand)
						{
							nextRing.push_back(std::make_pair(pAdjacentPlot, info.iOutsideOwnedDistance));
						}
					}
				}
			}
		}
		enumerateReachablePlotsInternal(iRange - 1, iDepth + 1, nextRing, record);
	}
}
