// plotGroup.cpp


#include "FProfiler.h"

#include "CvGameCoreDLL.h"
#include "CvPlotGroup.h"
#include "CvGlobals.h"
#include "CvMap.h"
#include "CvTaggedSaveFormatWrapper.h"
#include "TradeNetworkViews.h"

// Logical groups are stable compatibility handles into TradeNetworkViews.
// Legacy records retain their old read/write layout for save compatibility;
// their labels and counts no longer drive gameplay connectivity.

bool CvPlotGroup::hasLandConnectionAtTier(const CvPlot& source,const CvPlot& target,int tier) const
{
    return TradeNetworkViews::landConnectionAtTier(getOwner(), source, target, tier);
}
int CvPlotGroup::getLandConnectionTier(const CvPlot& source,const CvPlot& target,int maxTier) const
{
    return TradeNetworkViews::connectionTier(getOwner(), source, target, maxTier);
}

const std::vector<RouteTypes>& CvPlotGroup::getExistingLandRouteTypes()
{
    return TradeNetworkViews::existingLandRouteTypes();
}
const CvPlot* CvPlotGroup::getLandConnectionCity(const CvPlot& source,int tier) const
{
    return TradeNetworkViews::connectedCity(getOwner(), source, tier);
}
void CvPlotGroup::invalidateLocalTransportCache(int firstTier,int lastTier)
{
    if (TradeNetworkViews::isLogicalGroup(this)) TradeNetworkViews::invalidateGroup(this);
}

// Public Functions...

CvPlotGroup::CvPlotGroup()
	: m_iID(0)
	, m_eOwner(NO_PLAYER)
	, m_paiNumBonuses(NULL)
	, m_seedPlotX(0)
	, m_seedPlotY(0)
	, m_numPlots(0)
	, m_numCities(-1)
{
	reset(0, NO_PLAYER, true);
}


CvPlotGroup::~CvPlotGroup()
{
	uninit();
}


void CvPlotGroup::init(int iID, PlayerTypes eOwner, CvPlot* pPlot, bool bRecalculateBonuses)
{
	//--------------------------------
	// Init saved data
	reset(iID, eOwner);

	//--------------------------------
	// Init other game data
	addPlot(pPlot, bRecalculateBonuses);
}


void CvPlotGroup::uninit()
{
	SAFE_DELETE_ARRAY(m_paiNumBonuses);
}

// FUNCTION: reset()
// Initializes data members that are serialized.
void CvPlotGroup::reset(int iID, PlayerTypes eOwner, bool bConstructorCall)
{
	//--------------------------------
	// Uninit class
	uninit();

	m_iID = iID;
	m_eOwner = eOwner;
	m_numCities = -1;
	m_numPlots = 0;

	if (!bConstructorCall)
	{
		SAFE_DELETE_ARRAY(m_paiNumBonuses);
	}
}


void CvPlotGroup::addPlot(CvPlot* pPlot, bool bRecalculateBonuses)
{
    if (TradeNetworkViews::isLogicalGroup(this))
    {
        TradeNetworkViews::invalidateGroup(this);
        TradeNetworkViews::refreshEconomicViews(getOwner());
    }
    // Serialized legacy groups are retained only for save compatibility.
    // Their plot labels and counts are not authoritative gameplay state.
}


void CvPlotGroup::removePlot(CvPlot* pPlot, bool bRecalculateBonuses)
{
    if (TradeNetworkViews::isLogicalGroup(this))
    {
        TradeNetworkViews::invalidateGroup(this);
        TradeNetworkViews::refreshEconomicViews(getOwner());
    }
    // Serialized legacy groups are retained only for save compatibility.
    // Their plot labels and counts are not authoritative gameplay state.
}

void CvPlotGroup::Validate()
{
    // Connectivity is validated by the lazy component regression fixture.
}

void CvPlotGroup::recalculatePlots()
{
    if (TradeNetworkViews::isLogicalGroup(this))
    {
        TradeNetworkViews::invalidateGroup(this);
        TradeNetworkViews::refreshEconomicViews(getOwner());
    }
    // Serialized legacy groups are retained only for save compatibility.
    // Their plot labels and counts are not authoritative gameplay state.
}

int CvPlotGroup::getID() const
{
	return m_iID;
}


void CvPlotGroup::setID(int iID)
{
	m_iID = iID;
}


int CvPlotGroup::getNumBonuses(const BonusTypes eBonus) const
{
    FASSERT_BOUNDS(0, GC.getNumBonusInfos(), eBonus);
    return TradeNetworkViews::isLogicalGroup(this) ? TradeNetworkViews::logicalBonus(this, eBonus)
        : (m_paiNumBonuses == NULL ? 0 : m_paiNumBonuses[eBonus]);
}


bool CvPlotGroup::hasBonus(const BonusTypes eBonus) const
{
	return getNumBonuses(eBonus) > 0;
}


void CvPlotGroup::changeNumBonuses(const BonusTypes eBonus, const int iChange)
{
    if (iChange != 0 && TradeNetworkViews::isLogicalGroup(this))
    {
        TradeNetworkViews::invalidateBonuses(GC.getMap().getType());
        TradeNetworkViews::refreshEconomicViews(getOwner());
    }
}

int CvPlotGroup::getNumCities()
{
    return TradeNetworkViews::isLogicalGroup(this) ? TradeNetworkViews::logicalNumCities(this) : m_numCities;
}

int CvPlotGroup::getLengthPlots()
{
    return TradeNetworkViews::isLogicalGroup(this) ? TradeNetworkViews::logicalNumPlots(this) : m_numPlots;
}

void CvPlotGroup::read(FDataStreamBase* pStream)
{
	PROFILE_EXTRA_FUNC();
	CvTaggedSaveFormatWrapper&	wrapper = CvTaggedSaveFormatWrapper::getSaveFormatWrapper();

	wrapper.AttachToStream(pStream);

	WRAPPER_READ_OBJECT_START(wrapper);

	// Init saved data
	reset();

	WRAPPER_READ(wrapper, "CvPlotGroup", &m_iID);

	WRAPPER_READ(wrapper, "CvPlotGroup", (int*)&m_eOwner);

	bool arrayPresent = true;
	WRAPPER_READ_DECORATED(wrapper, "CvPlotGroup", &arrayPresent, "bonusesPresent");
	if ( arrayPresent )
	{
		if ( m_paiNumBonuses == NULL )
		{
			m_paiNumBonuses = new int[GC.getNumBonusInfos()];
		}
		WRAPPER_READ_CLASS_ARRAY(wrapper, "CvPlotGroup", REMAPPED_CLASS_TYPE_BONUSES, GC.getNumBonusInfos(), m_paiNumBonuses);
	}
	else
	{
		SAFE_DELETE_ARRAY(m_paiNumBonuses);
	}
	WRAPPER_READ(wrapper, "CvPlotGroup", &m_numPlots);

	if ( m_paiNumBonuses != NULL )
	{
		int iI = 0;
		for (; iI < GC.getNumBonusInfos(); iI++)
		{
			if ( m_paiNumBonuses[iI] != 0 )
			{
				break;
			}
		}

		if ( iI == GC.getNumBonusInfos() )
		{
			SAFE_DELETE_ARRAY(m_paiNumBonuses);
		}
	}

	WRAPPER_READ(wrapper, "CvPlotGroup", &m_seedPlotX);
	WRAPPER_READ(wrapper, "CvPlotGroup", &m_seedPlotY);

	WRAPPER_READ_OBJECT_END(wrapper);
}


void CvPlotGroup::write(FDataStreamBase* pStream)
{
	CvTaggedSaveFormatWrapper&	wrapper = CvTaggedSaveFormatWrapper::getSaveFormatWrapper();

	wrapper.AttachToStream(pStream);

	WRAPPER_WRITE_OBJECT_START(wrapper);

	WRAPPER_WRITE(wrapper, "CvPlotGroup", m_iID);
	WRAPPER_WRITE(wrapper, "CvPlotGroup", m_eOwner);

	WRAPPER_WRITE_DECORATED(wrapper, "CvPlotGroup", (bool)(m_paiNumBonuses != NULL), "bonusesPresent");

	if (m_paiNumBonuses != NULL)
	{
		WRAPPER_WRITE_CLASS_ARRAY(wrapper, "CvPlotGroup", REMAPPED_CLASS_TYPE_BONUSES, GC.getNumBonusInfos(), m_paiNumBonuses);
	}

	WRAPPER_WRITE(wrapper, "CvPlotGroup", m_numPlots);
	WRAPPER_WRITE(wrapper, "CvPlotGroup", m_seedPlotX);
	WRAPPER_WRITE(wrapper, "CvPlotGroup", m_seedPlotY);

	WRAPPER_WRITE_OBJECT_END(wrapper);
}


//	Calculate the hashes after a fresh game load
void CvPlotGroup::RecalculateHashes()
{
    // Old saved groups are not used to establish logical connectivity.
    // Lazy views have complete member lists and require no map-wide hash pass.
}

void CvPlotGroup::mergeIn(CvPlotGroup* from, bool bRecalculateBonuses)
{
    if (TradeNetworkViews::isLogicalGroup(this))
    {
        TradeNetworkViews::invalidateGroup(this);
        if (from != this) TradeNetworkViews::invalidateGroup(from);
        TradeNetworkViews::refreshEconomicViews(getOwner());
    }
}

void CvPlotGroup::colorRegion(CvPlot* pStartPlot, PlayerTypes eOwner, bool bRecalculateBonuses)
{
    if (pStartPlot == NULL || eOwner == NO_PLAYER) return;
    // Building the exact lazy view replaces the old relabel/merge flood fill.
    TradeNetworkViews::logicalGroup(eOwner, pStartPlot);
    if (bRecalculateBonuses) TradeNetworkViews::refreshEconomicViews(eOwner);
}

void CvPlotGroup::startBulkRecalculate()
{
    // The caller owns deferral; lazy views need no native relabeling session.
}

void CvPlotGroup::endBulkRecalculate()
{
}
