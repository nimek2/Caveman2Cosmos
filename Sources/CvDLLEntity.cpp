#include "CvGameCoreDLL.h"
#include "CvCity.h"
#include "CvDLLEntity.h"
#include "CvDLLEntityIFaceBase.h"
#include "CvDLLUtilityIFaceBase.h"
#include "CvGlobals.h"
#include "CvPlotPaging.h"
#include "CvUnit.h"
#include "MapUnits.h"

static int g_numEntitiesCreated = 0;
static int g_numEntitiesDestroyed = 0;

CvDLLEntity::CvDLLEntity() : m_pEntity(NULL)
{
}

CvDLLEntity::~CvDLLEntity()
{
}

void CvDLLEntity::removeEntity()
{
	// An entity may be absent during loading or after paging it out.
	// The native engine dereferences this argument without a NULL check.
	if (getEntity())
	{
		gDLL->getEntityIFace()->removeEntity(getEntity());
	}
}

void CvDLLEntity::setup()
{
	gDLL->getEntityIFace()->setup(getEntity());
}

void CvDLLEntity::setVisible(bool bVis)
{
	gDLL->getEntityIFace()->setVisible(getEntity(), bVis);
}

void CvDLLEntity::createCityEntity(CvCity* pCity)
{
	gDLL->getEntityIFace()->createCityEntity(pCity);
}

void CvDLLEntity::createUnitEntity(CvUnit* pUnit)
{
	g_numEntitiesCreated++;

	if ( g_numEntitiesCreated%100 == 0 )
	{
		OutputDebugString(CvString::format("Num unit entities created: %d, destroyed: %d - %d extant\n", g_numEntitiesCreated, g_numEntitiesDestroyed, g_numEntitiesCreated - g_numEntitiesDestroyed).c_str());
	}

	//OutputDebugString(CvString::format("createUnitEntity for %08lx\n", this).c_str());
	gDLL->getEntityIFace()->createUnitEntity(pUnit);
}

void CvDLLEntity::destroyEntity()
{
	if (!m_pEntity) return;
	g_numEntitiesDestroyed++;

	//OutputDebugString(CvString::format("destroyEntity for %08lx\n", this).c_str());
	// BtS can ask a unit indicator for its position during native destruction.
	// Detach first so the callback cannot follow a half-destroyed model.
	CvEntity* retired = m_pEntity;
	m_pEntity = NULL;
	gDLL->getEntityIFace()->destroyEntity(retired);
}

bool CvDLLEntity::IsSelected() const
{
	return CvUnit::isRealEntity(getEntity()) && gDLL->getEntityIFace()->IsSelected(getEntity());
}

void CvDLLEntity::PlayAnimation(AnimationTypes eAnim, float fSpeed, bool bQueue, int iLayer, float fStartPct, float fEndPct)
{
	if (MapUnits::exclusive()) return;
	if (CvUnit::isRealEntity(getEntity()) && !CvPlotPaging::landmarksOnly())
	{
		gDLL->getEntityIFace()->PlayAnimation(getEntity(), eAnim, fSpeed, bQueue, iLayer, fStartPct, fEndPct);
	}
}

void CvDLLEntity::StopAnimation(AnimationTypes eAnim)
{
	if (MapUnits::exclusive()) return;
	if ( CvUnit::isRealEntity(getEntity()) )
	{
		gDLL->getEntityIFace()->StopAnimation(getEntity(), eAnim);
	}
}

void CvDLLEntity::MoveTo( const CvPlot * pkPlot )
{
	if (MapUnits::exclusive()) return;
	if ( CvUnit::isRealEntity(getEntity()) )
	{
		gDLL->getEntityIFace()->MoveTo(getUnitEntity(), pkPlot );
	}
}

void CvDLLEntity::QueueMove( const CvPlot * pkPlot )
{
	if (MapUnits::exclusive()) return;
	if (CvUnit::isRealEntity(getEntity()))
	{
		if (CvPlotPaging::landmarksOnly())
		{
			SetPosition(pkPlot);
		}
		else
		{
			static_cast<CvUnit*>(this)->setPagingGraphicsHidden(false);
			gDLL->getEntityIFace()->QueueMove(getUnitEntity(), pkPlot);
		}
	}
}

void CvDLLEntity::ExecuteMove( float fTimeToExecute, bool bCombat )
{
	if (CvUnit::isRealEntity(getEntity()) && static_cast<CvUnit*>(this)->isInViewport() && !CvPlotPaging::landmarksOnly())
	{
		if (MapUnits::execute(*static_cast<CvUnit*>(this),fTimeToExecute,bCombat) || MapUnits::exclusive()) return;
		gDLL->getEntityIFace()->ExecuteMove(getUnitEntity(), fTimeToExecute, bCombat );
	}
}

void CvDLLEntity::SetPosition( const CvPlot * pkPlot )
{
	if (MapUnits::exclusive()) return;
	if ( CvUnit::isRealEntity(getEntity()) )
	{
		gDLL->getEntityIFace()->SetPosition(getUnitEntity(), pkPlot);
		static_cast<CvUnit*>(this)->setPagingGraphicsHidden(CvPlotPaging::landmarksOnly());
	}
}

void CvDLLEntity::NotifyEntity( MissionTypes eMission )
{
	if (MapUnits::exclusive()) return;
	if (CvUnit::isRealEntity(getEntity()) && !CvPlotPaging::landmarksOnly())
	{
		gDLL->getEntityIFace()->NotifyEntity(getUnitEntity(), eMission);
	}
}

void CvDLLEntity::SetSiegeTower(bool show)
{
	if (MapUnits::exclusive()) return;
	if ( CvUnit::isRealEntity(getEntity()) )
	{
		gDLL->getEntityIFace()->SetSiegeTower( getUnitEntity(), show );
	}
}

bool CvDLLEntity::GetSiegeTower()
{
	if (MapUnits::exclusive()) return false;
	if ( CvUnit::isRealEntity(getEntity()) )
	{
		return gDLL->getEntityIFace()->GetSiegeTower(getUnitEntity());
	}
	else
	{
		return false;
	}
}
