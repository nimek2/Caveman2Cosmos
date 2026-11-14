
#include "FProfiler.h"

#include "CvGameCoreDLL.h"
#include "CvCity.h"
#include "CvDLLEngineIFaceBase.h"
#include "CvDLLInterfaceIFaceBase.h"
#include "CvDLLPythonIFaceBase.h"
#include "CvDLLUtilityIFaceBase.h"
#include "CvGameAI.h"
#include "CvGlobals.h"
#include "CvInfos.h"
#include "CvMap.h"
#include "CvPlayerAI.h"
#include "CvPlot.h"
#include "CvPython.h"
#include "CvUnit.h"
#include "CvViewport.h"

namespace
{
	const int CAMERA_SECTOR_SIZE = 10;
	const int CAMERA_EDGE_MARGIN = 5;

	// The active scene continues to request graphics through the pager after a shift.
	const CvViewport* pagedCameraViewport = NULL;
	DWORD cameraPreloadStart = 0;

	struct PreloadAxis
	{
		int start, end, size;

		PreloadAxis(int length, int center, bool wraps) : size(length)
		{
			const int lengthToLoad = std::min(length, CAMERA_SECTOR_SIZE);
			start = center < 0 || (wraps && lengthToLoad == length)
				? (length - lengthToLoad) / 2 : center - CAMERA_SECTOR_SIZE / 2;
			end = start + lengthToLoad;
			if (!wraps)
			{
				start = std::max(0, start);
				end = std::min(length, end);
			}
		}

		int coordinate(int index) const
		{
			return (index + size) % size;
		}
	};

	struct PreloadArea
	{
		PreloadAxis x, y;

		PreloadArea(const CvViewport& view, int worldX, int worldY) :
			x(view.getGridWidth(), worldX < 0 ? -1 : view.getViewportXFromMapX(worldX), view.isWrapX()),
			y(view.getGridHeight(), worldY < 0 ? -1 : view.getViewportYFromMapY(worldY), view.isWrapY())
		{
		}
	};

	bool canPreloadPlot(const CvPlot& plot, TeamTypes team)
	{
		return plot.isRevealed(team, false) && plot.isVisible(team, false);
	}

	bool cameraAreaReady(const CvViewport& view, int worldX, int worldY)
	{
		const TeamTypes team = GC.getGame().getActiveTeam();
		if (team == NO_TEAM)
		{
			return true;
		}
		const PreloadArea area(view, worldX, worldY);
		for (int y = area.y.start; y < area.y.end; ++y)
		{
			for (int x = area.x.start; x < area.x.end; ++x)
			{
				const CvPlot& plot = *view.plot(area.x.coordinate(x), area.y.coordinate(y));
				if (!canPreloadPlot(plot, team))
				{
					continue;
				}
				if (plot.isLayoutDirty())
				{
					return false;
				}
				for (int layer = 0; layer < ECvPlotGraphics::NUM; ++layer)
				{
					if (!plot.isGraphicsVisible(ECvPlotGraphics::fromIndex(layer)))
					{
						return false;
					}
				}
				const CvCity* const city = plot.getPlotCity();
				if (city && city->isRevealed(team, false) && (!city->getEntity() || city->isLayoutDirty()))
				{
					return false;
				}
				for (const CvUnit* const unit : plot.units())
				{
					if (!unit->isInvisible(team, false) && !unit->isDead())
					{
						const CvUnit* const center = plot.getCenterUnit(false);
						if (!center || !center->getEntity() || center->isUsingDummyEntities())
						{
							return false;
						}
						break;
					}
				}
			}
		}
		return true;
	}

	bool exportsTreeTileArt(const CvPlot& plot)
	{
		const FeatureTypes feature = plot.getFeatureTypeExternal();
		return feature != NO_FEATURE
			&& GC.getFeatureInfo(feature).getArtInfo()->getTileArtType() == TILE_ART_TYPE_TREES;
	}

	int cameraSectorOrigin(int camera, int size, int mapSize, bool wraps)
	{
		if (size >= mapSize)
		{
			return 0;
		}
		const int next = (camera / CAMERA_SECTOR_SIZE - 1) * CAMERA_SECTOR_SIZE;
		return wraps ? (next + mapSize) % mapSize : range(next, 0, mapSize - size);
	}

	int viewportOffsetNearEdge(int camera, int origin, int size, int mapSize, bool wraps)
	{
		if (size >= mapSize || camera < 0)
		{
			return origin;
		}
		int next = origin;
		if (camera < CAMERA_EDGE_MARGIN)
		{
			next -= CAMERA_SECTOR_SIZE;
		}
		else if (camera >= size - CAMERA_EDGE_MARGIN)
		{
			next += CAMERA_SECTOR_SIZE;
		}
		return wraps ? (next + mapSize) % mapSize : range(next, 0, mapSize - size);
	}
}

void CvViewport::preloadCameraArea()
{
	const TeamTypes team = GC.getGame().getActiveTeam();
	if (team == NO_TEAM || !m_pLookatPlot)
	{
		return;
	}
	const PreloadArea area(*this, m_pLookatPlot->getX(), m_pLookatPlot->getY());
	for (int y = area.y.start; y < area.y.end; ++y)
	{
		for (int x = area.x.start; x < area.x.end; ++x)
		{
			CvPlot& target = *plot(area.x.coordinate(x), area.y.coordinate(y));
			if (canPreloadPlot(target, team))
			{
				target.setRequireGraphicsVisible(ECvPlotGraphics::ALL, true);
			}
		}
	}
	cameraPreloadStart = GetTickCount();
}

void CvViewport::clearCameraPaging()
{
	if (pagedCameraViewport == this)
	{
		pagedCameraViewport = NULL;
	}
}

bool isCameraPagedPlot(const CvPlot& plot)
{
	return pagedCameraViewport && GC.isGraphicalPaging() && GC.getCurrentViewport() == pagedCameraViewport
		&& plot.isInViewport() && pagedCameraViewport->plot(plot.getViewportX(), plot.getViewportY()) == &plot;
}

CvViewport::CvViewport(CvMap* pMap)
	: m_pMap(pMap)
	, m_iXOffset(0)
	, m_iYOffset(0)
	, m_iXSize(0)
	, m_iYSize(0)
	, m_transformType(VIEWPORT_TRANSFORM_TYPE_WINDOW)
	, m_pLookatPlot(NULL)
	, m_pendingMinimapX(-1)
	, m_pendingMinimapY(-1)
	, m_sectorSwitch(false)
	, m_sectorOffsetX(0)
	, m_sectorOffsetY(0)
	, m_sectorPreload(false)
	, m_minimapNavigation(false)
	, m_minimapBrowsing(false)
	, m_inhibitSelection(false)
	, m_bDisplayCityScreen(false)
	, m_bSelectCity(false)
	, m_bAddSelectedCity(false)
	, m_state(VIEWPORT_ACTION_STATE_NONE)
//	, m_countdown(0)
	, m_eSpoofHiddenGraphics(VIEWPORT_SPOOF_NONE)
	, m_spoofTransitionStartTickCount(0)
{
	resizeForMap();

	m_mode = VIEWPORT_MODE_UNINITIALIZED;
}

CvViewport::~CvViewport()
{
	clearCameraPaging();
}

void CvViewport::setMapOffset(int iX, int iY)
{
	m_iXOffset = iX;
	m_iYOffset = iY;

	m_mode = VIEWPORT_MODE_INITIALIZED;
}

void CvViewport::getMapOffset(int& iX, int& iY) const
{
	iX = m_iXOffset;
	iY = m_iYOffset;
}

void CvViewport::setOffsetToShow(int iX, int iY)	//	Make this the centre or near as appropiate
{
	if (usesCameraSectors())
	{
		setMapOffset(cameraSectorOrigin(iX, m_iXSize, m_pMap->getGridWidth(), m_pMap->isWrapX()),
			cameraSectorOrigin(iY, m_iYSize, m_pMap->getGridHeight(), m_pMap->isWrapY()));
		return;
	}

	int iNewX = iX - m_iXSize/2;
	int iNewY = iY - m_iYSize/2;

	if ( !m_pMap->isWrapX() )
	{
		iNewX = range(iNewX, 0, m_pMap->getGridWidth() - m_iXSize);
	}

	if ( !m_pMap->isWrapY() )
	{
		iNewY = range(iNewY, 0, m_pMap->getGridHeight() - m_iYSize);
	}

	setMapOffset(iNewX, iNewY);
}

void CvViewport::resizeForMap()
{
	if (m_pMap->getGridWidth() > 0 && !GC.bugInitCalled())
	{
		//	Force-load the main interface BUG module so we can get at the viewport BUG settings
		Cy::call("CvAppInterface", "initBUG");
	}

	m_iXSize = GC.getENABLE_VIEWPORTS() ? GC.getVIEWPORT_SIZE_X() : m_pMap->getGridWidth();
	m_iYSize = GC.getENABLE_VIEWPORTS() ? GC.getVIEWPORT_SIZE_Y() : m_pMap->getGridHeight();

	//	For now we don't allow maps smaller than the viewport size
	if (m_iXSize > m_pMap->getGridWidth())
	{
		m_iXSize = m_pMap->getGridWidth();
	}

	if (m_iYSize > m_pMap->getGridHeight())
	{
		m_iYSize = m_pMap->getGridHeight();
	}
}

void CvViewport::bringIntoView(int iX, int iY, const CvUnit* pSelectionUnit, bool bForceCenter, bool bDisplayCityScreen, bool bSelectCity, bool bAddSelectedCity)
{
	CvPlot* destination = m_pMap->plot(iX, iY);
	if (!destination)
	{
		return;
	}
	m_sectorSwitch = false;
	m_sectorPreload = false;
	m_minimapNavigation = false;
	stopMinimapBrowsing();
	m_minimapSelectedCity.reset();
	m_pLookatPlot = destination;
	//OutputDebugString(CvString::format("bringIntoView: x=%d, y=%d\n", iX, iY).c_str());

	if (pSelectionUnit != NULL && !pSelectionUnit->isDead())
	{
		m_preservedHeadSelectedUnitId = pSelectionUnit->getIDInfo();
	}

	m_bDisplayCityScreen = bDisplayCityScreen;
	m_bSelectCity = bSelectCity;
	m_bAddSelectedCity = bAddSelectedCity;
	if ( m_transformType != VIEWPORT_TRANSFORM_TYPE_WINDOW || !isInViewport(iX, iY, GC.getVIEWPORT_FOCUS_BORDER()) || bForceCenter)
	{
		gDLL->getInterfaceIFace()->clearSelectionList();
		gDLL->getInterfaceIFace()->clearSelectedCities();
		m_inhibitSelection = true;

		setActionState(VIEWPORT_ACTION_STATE_BRING_INTO_VIEW);
	}
	else
	{
		setActionState(VIEWPORT_ACTION_STATE_SET_LOOKAT);
	}
}

bool CvViewport::navigateFromMinimap(int x, int y)
{
	if (!GC.IsGraphicsInitialized() || !GC.viewportsEnabled() || m_mode != VIEWPORT_MODE_INITIALIZED
		|| m_transformType != VIEWPORT_TRANSFORM_TYPE_WINDOW || !m_pMap->isPlot(x, y)
		|| gDLL->GetWorldBuilderMode() || gDLL->getEngineIFace()->isGlobeviewUp()
		|| gDLL->getInterfaceIFace()->isCityScreenUp())
	{
		return false;
	}
	if (hasPendingAction())
	{
		m_pendingMinimapX = x;
		m_pendingMinimapY = y;
		return true;
	}
	m_pendingMinimapX = m_pendingMinimapY = -1;
	CvDLLInterfaceIFaceBase* ui = gDLL->getInterfaceIFace();
	if (isInViewport(x, y))
	{
		// The viewport already contains the destination, including its margins.
		m_minimapBrowsing = !ui->getHeadSelectedUnit() && !ui->getHeadSelectedCity();
		ui->lookAt(m_pMap->plot(x, y)->getPoint(), CAMERALOOKAT_NORMAL);
		return true;
	}
	browseToPlot(x, y);
	return true;
}

void CvViewport::browseToPlot(int x, int y)
{
	CvDLLInterfaceIFaceBase* const ui = gDLL->getInterfaceIFace();
	const CvCity* selectedCity = ui->getHeadSelectedCity();
	const IDInfo selectedCityId = selectedCity ? selectedCity->getIDInfo() : IDInfo();
	m_preservedHeadSelectedUnitId.reset();
	bringIntoView(x, y, ui->getHeadSelectedUnit(), true);
	m_minimapSelectedCity = selectedCityId;
	m_minimapNavigation = true;
	m_minimapBrowsing = true;
}

bool CvViewport::usesCameraSectors() const
{
	const int size = 3 * CAMERA_SECTOR_SIZE;
	return GC.viewportsEnabled() && GC.getVIEWPORT_SIZE_X() == size && GC.getVIEWPORT_SIZE_Y() == size;
}

void CvViewport::switchForCameraSector()
{
	if (!usesCameraSectors() || !GC.IsGraphicsInitialized() || m_mode != VIEWPORT_MODE_INITIALIZED
		|| m_transformType != VIEWPORT_TRANSFORM_TYPE_WINDOW || !gDLL->getPythonIFace()->isInitialized())
	{
		return;
	}
	const CvGame& game = GC.getGame();
	const PlayerTypes player = game.getActivePlayer();
	CvDLLInterfaceIFaceBase* const ui = gDLL->getInterfaceIFace();
	if (player == NO_PLAYER || !GET_PLAYER(player).isHumanPlayer() || !GET_PLAYER(player).isTurnActive()
		|| GET_PLAYER(player).isEndTurn() || gDLL->GetAutorun() || game.getAIAutoPlay(player) > 0
		|| gDLL->GetWorldBuilderMode() || gDLL->getEngineIFace()->isGlobeviewUp() || gDLL->getEngineIFace()->isCameraLocked()
		|| ui->isCityScreenUp() || ui->isDiploOrPopupWaiting() || ui->isFocused() || ui->isFocusedWidget()
		|| ui->getInterfaceMode() != INTERFACEMODE_SELECTION)
	{
		return;
	}
	const CvPlot* const camera = ui->getLookAtPlot();
	if (!camera || !isInViewport(camera->getX(), camera->getY()))
	{
		return;
	}
	const int x = viewportOffsetNearEdge(getViewportXFromMapX(camera->getX()), m_iXOffset,
		m_iXSize, m_pMap->getGridWidth(), m_pMap->isWrapX());
	const int y = viewportOffsetNearEdge(getViewportYFromMapY(camera->getY()), m_iYOffset,
		m_iYSize, m_pMap->getGridHeight(), m_pMap->isWrapY());
	if (x != m_iXOffset || y != m_iYOffset)
	{
		browseToPlot(camera->getX(), camera->getY());
		m_sectorOffsetX = x;
		m_sectorOffsetY = y;
		m_sectorSwitch = true;
	}
}

void CvViewport::centerOnSelection()
{
	const CvUnit* pUnit = gDLL->getInterfaceIFace()->getHeadSelectedUnit();

	if ( pUnit != NULL )
	{
		bringIntoView( pUnit->getX(), pUnit->getY(), pUnit, true);
	}
}

void CvViewport::panLeft()
{
	int iNewCenterX = m_iXOffset - m_iXSize/2;

	if ( iNewCenterX < 0 )
	{
		if ( !m_pMap->isWrapX() )
		{
			iNewCenterX = 0;
		}
		else
		{
			iNewCenterX += m_pMap->getGridWidth();
		}
	}

	bringIntoView(iNewCenterX, m_iYOffset + m_iYSize/2, NULL, true);
}

void CvViewport::panRight()
{
	int iNewCenterX = m_iXOffset + (3*m_iXSize)/2;

	if ( iNewCenterX > m_pMap->getGridWidth() )
	{
		if ( !m_pMap->isWrapX() )
		{
			iNewCenterX = m_pMap->getGridWidth() - 1;
		}
		else
		{
			iNewCenterX -= m_pMap->getGridWidth();
		}
	}

	bringIntoView(iNewCenterX, m_iYOffset + m_iYSize/2, NULL, true);
}

void CvViewport::panDown()
{
	int iNewCenterY = m_iYOffset - m_iYSize/2;

	if ( iNewCenterY < 0 )
	{
		if ( !m_pMap->isWrapY() )
		{
			iNewCenterY = 0;
		}
		else
		{
			iNewCenterY += m_pMap->getGridHeight();
		}
	}

	bringIntoView(m_iXOffset + m_iXSize/2, iNewCenterY, NULL, true);
}

void CvViewport::panUp()
{
	int iNewCenterY = m_iYOffset + (3*m_iYSize)/2;

	if ( iNewCenterY > m_pMap->getGridHeight() )
	{
		if ( !m_pMap->isWrapY() )
		{
			iNewCenterY = m_pMap->getGridHeight() - 1;
		}
		else
		{
			iNewCenterY -= m_pMap->getGridHeight();
		}
	}

	bringIntoView(m_iXOffset + m_iXSize/2, iNewCenterY, NULL, true);
}


void CvViewport::init(CvMapInitData* pInitData)
{
	m_pMap->init(pInitData);
}

void CvViewport::setupGraphical()
{
	m_mode = VIEWPORT_MODE_INITIALIZED;

	m_pMap->setupGraphical();
}

void CvViewport::reset(CvMapInitData* pInitData)
{
	clearCameraPaging();
	m_pendingMinimapX = m_pendingMinimapY = -1;
	m_sectorSwitch = false;
	m_sectorPreload = false;
	m_minimapNavigation = false;
	stopMinimapBrowsing();
	m_minimapSelectedCity.reset();
	OutputDebugString("Reseting Viewport: Start\n");
	m_pMap->reset(pInitData);
	OutputDebugString("Reseting Viewport: End\n");
}

void CvViewport::beforeSwitch()
{
	m_pMap->beforeSwitch();
}

void CvViewport::collectSectorTreeSlots(std::vector<int>& slots) const
{
	if (GC.getGame().getActiveTeam() == NO_TEAM)
	{
		return;
	}
	for (int y = 0; y < m_iYSize; ++y)
	{
		for (int x = 0; x < m_iXSize; ++x)
		{
			if (exportsTreeTileArt(*plot(x, y)))
			{
				slots.push_back(y * m_iXSize + x);
			}
		}
	}
}

void CvViewport::rebuildVacatedTreeSlots(const std::vector<int>& slots) const
{
	// The landscape reuses local cells after an offset change. Tile art can
	// outlive the world plot that used to occupy the cell.
	for (const int slot : slots)
	{
		const int x = slot % m_iXSize;
		const int y = slot / m_iXSize;
		if (!exportsTreeTileArt(*plot(x, y)))
		{
			gDLL->getEngineIFace()->RebuildTileArt(x, y);
		}
	}
}

void CvViewport::afterSwitch(const std::vector<int>* previousTreeSlots)
{
	setSpoofHiddenGraphics(m_sectorSwitch ? VIEWPORT_SPOOF_NOT_ADJACENT_TO_REVEALED : VIEWPORT_SPOOF_ALL_UNREVEALED);

	m_pMap->afterSwitch(m_sectorSwitch, previousTreeSlots);
}

void CvViewport::closeAdvisor(int advisorWidth, int iMinimapLeft, int iMinimapRight, int iMinimapTop, int iMinimapBottom)
{
	if ( m_transformType != VIEWPORT_TRANSFORM_TYPE_WINDOW )
	{
		//	Minimap clicks (in the advisor) don't tell us where in the minmap the click occured, so this
		//	routine takes the minimap coordinates (within the advisor screen) and figures out where the mouse
		//	is from first principals
		if ( iMinimapLeft != -1 )
		{
			CURSORINFO cursorInfo;

			cursorInfo.cbSize = sizeof(cursorInfo);
			GetCursorInfo(&cursorInfo);

			HWND hWnd = GetActiveWindow();

			WINDOWINFO windowInfo;

			windowInfo.cbSize = sizeof(windowInfo);
			GetWindowInfo(hWnd, &windowInfo);

			int iAdvisorScreenLeft = ((windowInfo.rcClient.right - windowInfo.rcClient.left) - advisorWidth)/2 + windowInfo.rcClient.left;
			int iAdvisorScreenTop = ((windowInfo.rcClient.bottom - windowInfo.rcClient.top) - 768)/2 + windowInfo.rcClient.top;

			iMinimapTop += iAdvisorScreenTop;
			iMinimapBottom += iAdvisorScreenTop;
			iMinimapLeft += iAdvisorScreenLeft;
			iMinimapRight += iAdvisorScreenLeft;

			//	Calculate what plot was clicked on
			int iMapX = range(((cursorInfo.ptScreenPos.x - iMinimapLeft)*m_pMap->getGridWidth())/(iMinimapRight - iMinimapLeft), 0, m_pMap->getGridWidth()-1);
			int iMapY = range(((iMinimapBottom - cursorInfo.ptScreenPos.y)*m_pMap->getGridHeight())/(iMinimapBottom - iMinimapTop), 0, m_pMap->getGridHeight()-1);

			//	Save the lookatPlot for after the viewport switch so it can be set in the new view
			m_pLookatPlot = m_pMap->plot(iMapX, iMapY);
		}

		bringIntoView(m_pLookatPlot->getX(), m_pLookatPlot->getY(), ::getUnit(m_preservedHeadSelectedUnitId));
	}
}

//	Process the current action state (which may include transitioning to another state)
void CvViewport::processActionState()
{
	PROFILE_EXTRA_FUNC();
	/*
	if (m_countdown > 0)
	{
		m_countdown--;
		return;
	}
	*/
	if (m_spoofTransitionStartTickCount > 0 && GetTickCount() - m_spoofTransitionStartTickCount > 5000)
	{
		setSpoofHiddenGraphics(VIEWPORT_SPOOF_NOT_ADJACENT_TO_REVEALED);

		for (int iI = numPlots() - 1; iI > -1; iI--)
		{
			CvPlot*	pPlot = plotByIndex(iI);

			if (pPlot != NULL && pPlot->isRiverMask()
			&& !pPlot->isRevealed(GC.getGame().getActiveTeam(), true)
			&&  pPlot->isAdjacentRevealed(GC.getGame().getActiveTeam(), true))
			{
				pPlot->updateRiverSymbol(true, false);
			}
		}
	}

	switch(m_state)
	{
	case VIEWPORT_ACTION_STATE_NONE:
		if (m_pendingMinimapX >= 0)
		{
			const int x = m_pendingMinimapX;
			const int y = m_pendingMinimapY;
			m_pendingMinimapX = m_pendingMinimapY = -1;
			navigateFromMinimap(x, y);
		}
		else
		{
			switchForCameraSector();
		}
		break;
	case VIEWPORT_ACTION_STATE_LAUNCH_MILITARY_ADVISOR:
		gDLL->getInterfaceIFace()->clearSelectionList();
		gDLL->getInterfaceIFace()->clearSelectedCities();

		m_pLookatPlot = gDLL->getInterfaceIFace()->getLookAtPlot();

		m_inhibitSelection = true;

		setActionState(VIEWPORT_ACTION_STATE_MILITARY_ADVISOR_LAUNCHING);
		break;
	case VIEWPORT_ACTION_STATE_MILITARY_ADVISOR_LAUNCHING:
		if ( gDLL->getInterfaceIFace()->getHeadSelectedUnit() != NULL )
		{
			m_preservedHeadSelectedUnitId = gDLL->getInterfaceIFace()->getHeadSelectedUnit()->getIDInfo();
		}
		else
		{
			m_preservedHeadSelectedUnitId.reset();
		}

		beforeSwitch();
		m_transformType = VIEWPORT_TRANSFORM_TYPE_SCALE;
		m_inhibitSelection = true;

		afterSwitch();
		gDLL->getPythonIFace()->callFunction(PYScreensModule, "showMilitaryAdvisor");

		setActionState(VIEWPORT_ACTION_STATE_MILITARY_ADVISOR_LAUNCHED);
		break;
	case VIEWPORT_ACTION_STATE_MILITARY_ADVISOR_LAUNCHED:
		break;
	case VIEWPORT_ACTION_STATE_BRING_INTO_VIEW:
	{
		std::vector<int> previousTreeSlots;
		m_sectorPreload = m_sectorSwitch && m_mode == VIEWPORT_MODE_INITIALIZED && GC.isGraphicalPaging();
		if (m_sectorSwitch && m_mode == VIEWPORT_MODE_INITIALIZED)
		{
			collectSectorTreeSlots(previousTreeSlots);
			pagedCameraViewport = m_sectorPreload ? this : NULL;
		}
		if ( m_mode == VIEWPORT_MODE_INITIALIZED )
		{
			beforeSwitch();
		}

		m_transformType = VIEWPORT_TRANSFORM_TYPE_WINDOW;

		if (m_sectorSwitch)
		{
			const float oldX = m_pLookatPlot->getPointX();
			const float oldY = m_pLookatPlot->getPointY();
			setMapOffset(m_sectorOffsetX, m_sectorOffsetY);
			// Keep the camera and the current pan target in the same world coordinates.
			Cy::call("CvAppInterface", "translateViewportCamera",
				Cy::Args() << m_pLookatPlot->getPointX() - oldX << m_pLookatPlot->getPointY() - oldY);
		}
		else if (usesCameraSectors())
		{
			setOffsetToShow(m_pLookatPlot->getX(), m_pLookatPlot->getY());
		}
		else
		{
			setMapOffset(range((m_pLookatPlot->getX() - m_iXSize/2 + (m_pMap->isWrapX() ? m_pMap->getGridWidth() : 0))%m_pMap->getGridWidth(), 0, m_pMap->getGridWidth() - (m_pMap->isWrapX() ? 1 : m_iXSize)),
				range((m_pLookatPlot->getY() - m_iYSize/2 + (m_pMap->isWrapY() ? m_pMap->getGridHeight() : 0))%m_pMap->getGridHeight(), 0, m_pMap->getGridHeight() - (m_pMap->isWrapY() ? 1 : m_iYSize)));
		}

		if ( m_mode == VIEWPORT_MODE_INITIALIZED )
		{
			afterSwitch(&previousTreeSlots);
		}

		m_inhibitSelection = true;
		setActionState(VIEWPORT_ACTION_STATE_BRING_INTO_VIEW_COMPLETE);
		break;
	}
	case VIEWPORT_ACTION_STATE_BRING_INTO_VIEW_COMPLETE:
		{
			CvUnit* pUnit = ::getUnit(m_preservedHeadSelectedUnitId);
			if (pUnit != NULL && !pUnit->isDead() && pUnit->plot()->isInViewport())
			{
				gDLL->getInterfaceIFace()->selectUnit(pUnit, true, true);
			}
			if (m_minimapNavigation)
			{
				CvCity* city = ::getCity(m_minimapSelectedCity);
				if (city && city->getOwner() == GC.getGame().getActivePlayer() && city->isInViewport())
				{
					gDLL->getInterfaceIFace()->addSelectedCity(city, false);
				}
			}

			m_pMap->updateFlagSymbolsInternal(true);

			//m_countdown = 20;
			setActionState(VIEWPORT_ACTION_STATE_SET_SELECTION);
		}
		break;
	case VIEWPORT_ACTION_STATE_SET_LOOKAT:
		// Let the native renderer settle after the centered plots have been requested.
		if (m_sectorPreload && m_pLookatPlot && GetTickCount() - cameraPreloadStart < 5000
			&& !cameraAreaReady(*this, m_pLookatPlot->getX(), m_pLookatPlot->getY()))
		{
			break;
		}
		if (!m_minimapNavigation && ::getUnit(m_preservedHeadSelectedUnitId) == NULL && !m_bDisplayCityScreen && !m_bSelectCity)
		{
			GC.getGame().cycleSelectionGroups(true, true, false, false, false);
		}
		m_preservedHeadSelectedUnitId.reset();
		if ( m_pLookatPlot != NULL && m_pLookatPlot->isInViewport() )
		{
			if ( (m_bDisplayCityScreen || m_bSelectCity) && m_pLookatPlot->getPlotCity() != NULL )
			{
				if ( m_bAddSelectedCity )
				{
					gDLL->getInterfaceIFace()->addSelectedCity(m_pLookatPlot->getPlotCity());
				}
				else
				{
					gDLL->getInterfaceIFace()->selectCity(m_pLookatPlot->getPlotCity(), true);
				}
			}

			if (!m_sectorSwitch && !m_bDisplayCityScreen)
			{
				gDLL->getInterfaceIFace()->lookAt(m_pLookatPlot->getPoint(), CAMERALOOKAT_IMMEDIATE);
			}
		}

		m_bDisplayCityScreen = false;
		m_bSelectCity = false;
		m_bAddSelectedCity = false;
		m_inhibitSelection = false;

		setActionState(VIEWPORT_ACTION_STATE_NONE);
		if (m_minimapBrowsing)
		{
			gDLL->getInterfaceIFace()->updateCursorType();
		}
		break;
	case VIEWPORT_ACTION_STATE_SET_SELECTION:
		m_inhibitSelection = false;

		if (!m_minimapNavigation)
		{
			GC.getGame().updateSelectionListInternal(0, false, false, true);
		}

		//m_countdown = 20;
		setActionState(VIEWPORT_ACTION_STATE_SET_LOOKAT);
		break;
	case VIEWPORT_ACTION_STATE_LOADING:
		{
			CvUnit* pSelectedUnit = gDLL->getInterfaceIFace()->getHeadSelectedUnit();

			setActionState(VIEWPORT_ACTION_STATE_NONE);

			//	At load tim we need to scroll the viewport to look at the selected unit, or if there is
			//	none get one selected
			if ( pSelectedUnit == NULL )
			{
				GC.getGame().updateSelectionListInternal();
				pSelectedUnit = gDLL->getInterfaceIFace()->getHeadSelectedUnit();
			}

			if ( pSelectedUnit != NULL )
			{
				bringIntoView(pSelectedUnit->getX(), pSelectedUnit->getY(), pSelectedUnit, true);
			}

//#if 0
//			//	The above should have set of a new sequence of state transitions,
//			//	but in case no unit was found to select default to a middle-of-map
//			//	viewport
//			if ( m_state == VIEWPORT_ACTION_STATE_NONE && m_state == VIEWPORT_MODE_UNINITIALIZED)
//			{
//				bringIntoView(m_pMap->getGridWidth()/2, m_pMap->getGridHeight()/2, NULL, true);
//			}
//#endif
		}
		break;
	case VIEWPORT_ACTION_STATE_SAVING:
		GC.getGame().processGreatWall(true);

		setActionState(VIEWPORT_ACTION_STATE_NONE);
		break;
	case VIEWPORT_ACTION_STATE_AFTER_SWITCH:
		gDLL->getEngineIFace()->SetDirty(MinimapTexture_DIRTY_BIT, true);
		gDLL->getInterfaceIFace()->setDirty(MinimapSection_DIRTY_BIT, true);
		gDLL->getInterfaceIFace()->setDirty(Fog_DIRTY_BIT, true);
		Cy::call("CvAppInterface", "resetCameraZoom");
		setActionState(VIEWPORT_ACTION_STATE_NONE);
		break;
	}
}

//	Transition to a new action state
void CvViewport::setActionState(ViewportDeferredActionState newState, bool bProcessImmediately)
{
	m_state = newState;
	if (newState == VIEWPORT_ACTION_STATE_NONE)
	{
		m_sectorSwitch = false;
		m_sectorPreload = false;
		m_minimapNavigation = false;
		m_minimapSelectedCity.reset();
	}
	if ( bProcessImmediately )
	{
		processActionState();
	}
}

void CvViewport::erasePlots()
{
	m_pMap->erasePlots();
}

void CvViewport::updateFlagSymbols()
{
	m_pMap->updateFlagSymbols();
}

void CvViewport::updateFog(const bool bApplyDecay)
{
	m_pMap->updateFog(bApplyDecay);
}

void CvViewport::updateSymbolVisibility()
{
	m_pMap->updateSymbolVisibility();
}

void CvViewport::updateMinimapColor()
{
	m_pMap->updateMinimapColor();
}

void CvViewport::updateCenterUnit()
{
	m_pMap->updateCenterUnit();
}

CvCity* CvViewport::findCity(int iX, int iY, PlayerTypes eOwner, TeamTypes eTeam, bool bSameArea, bool bCoastalOnly, TeamTypes eTeamAtWarWith, DirectionTypes eDirection, const CvCity* pSkipCity) const
{
	return m_pMap->findCity(iX, iY, eOwner, eTeam, bSameArea, bCoastalOnly, eTeamAtWarWith, eDirection, pSkipCity);
}

bool CvViewport::isPlot(int iX, int iY) const
{
	return m_pMap->isPlot(getMapXFromViewportX(iX), getMapYFromViewportY(iY));
}

int CvViewport::numPlots() const
{
	return m_iXSize * m_iYSize;
}

int CvViewport::plotNum(int iX, int iY) const
{
	return iY*m_iXSize + iX;
}
/*
int CvViewport::plotX(int iIndex) const
{
	return iIndex % m_iXSize;
}

int CvViewport::plotY(int iIndex) const
{
	return iIndex/m_iXSize;
}
*/

int CvViewport::pointXToPlotX(float fX) const
{
	float fWidth, fHeight;
	gDLL->getEngineIFace()->GetLandscapeGameDimensions(fWidth, fHeight);

	const float fNormalizedX = fX + (fWidth/2.0f);
	return fNormalizedX >= 0 ? (int)((fNormalizedX / fWidth) * getGridWidth()) : INVALID_PLOT_COORD;
}

float CvViewport::plotXToPointX(int iX) const
{
	float fWidth, fHeight;
	gDLL->getEngineIFace()->GetLandscapeGameDimensions(fWidth, fHeight);
	return ((iX * fWidth) / ((float)getGridWidth())) - (fWidth / 2.0f) + (GC.getPLOT_SIZE() / 2.0f);
}

int CvViewport::pointYToPlotY(float fY) const
{
	float fWidth, fHeight;
	gDLL->getEngineIFace()->GetLandscapeGameDimensions(fWidth, fHeight);

	const float fNormalizedY = fY + (fHeight/2.0f);
	return fNormalizedY >= 0 ? (int)((fNormalizedY / fHeight) * getGridHeight()) : INVALID_PLOT_COORD;
}

float CvViewport::plotYToPointY(int iY) const
{
	float fWidth, fHeight;
	gDLL->getEngineIFace()->GetLandscapeGameDimensions(fWidth, fHeight);
	return ((iY * fHeight) / ((float)getGridHeight())) - (fHeight / 2.0f) + (GC.getPLOT_SIZE() / 2.0f);
}
/*
float CvViewport::getWidthCoords() const
{
	return (GC.getPLOT_SIZE() * ((float)getGridWidth()));
}

float CvViewport::getHeightCoords() const
{
	return (GC.getPLOT_SIZE() * ((float)getGridHeight()));
}
*/
int CvViewport::getGridWidth() const
{
	return m_iXSize;
}

int CvViewport::getGridHeight() const
{
	return m_iYSize;
}

bool CvViewport::isWrapX() const
{
	//	Viewports never map unles they cover the entire map and the map wraps
	return (getGridWidth() == m_pMap->getGridWidth() ? m_pMap->isWrapX() : false);
}

bool CvViewport::isWrapY() const
{
	//	Viewports never map unles they cover the entire map and the map wraps
	return (getGridHeight() == m_pMap->getGridHeight() ? m_pMap->isWrapY() : false);
}

bool CvViewport::isWrap() const
{
	return isWrapX() || isWrapY();
}

CvPlot* CvViewport::plotByIndex(int iIndex) const
{
	return plot(iIndex % m_iXSize, iIndex/m_iXSize);
}

CvPlot* CvViewport::plot(int iX, int iY) const
{
	return m_pMap->plot(getMapXFromViewportX(iX), getMapYFromViewportY(iY));
}

CvPlot* CvViewport::pointToPlot(float fX, float fY) const
{
	return plot(pointXToPlotX(fX), pointYToPlotY(fY));
}

void CvViewport::setSpoofHiddenGraphics(ViewportGraphicalSpoofingState eValue)
{
	m_eSpoofHiddenGraphics = eValue;

	if (eValue == VIEWPORT_SPOOF_ALL_UNREVEALED)
	{
		m_spoofTransitionStartTickCount = GetTickCount();
	}
	else m_spoofTransitionStartTickCount = 0;
}
