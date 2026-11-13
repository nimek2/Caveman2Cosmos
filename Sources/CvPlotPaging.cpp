

#include "FProfiler.h"

#include "CvGameCoreDLL.h"
#include "CvCity.h"
#include "CvDLLInterfaceIFaceBase.h"
#include "CvDLLEngineIFaceBase.h"
#include "CvDLLPythonIFaceBase.h"
#include "CvGame.h"
#include "CvGlobals.h"
#include "CvImprovementInfo.h"
#include "CvMap.h"
#include "CvPlayerAI.h"
#include "CvPlotPaging.h"
#include "CvPython.h"
#include "CvViewport.h"
#include "GraphicsPagingWindow.h"

#include <psapi.h>

namespace {

	struct GraphicsPagingInfo
	{
		CvPlot* pPlot;
		unsigned int iSeq;
		GraphicsPagingInfo () : pPlot(NULL), iSeq(0U) {}
	};

	unsigned int g_iNumPagedInPlots = 0;
	unsigned int g_iCurrentSeq = 0;
	unsigned int g_iOldestSearchSeqHint = 0;
	std::vector<GraphicsPagingInfo> g_pagingTable;

	int g_iLastLookatX = -1;
	int g_iLastLookatY = -1;
	bool g_bWasGraphicsPagingEnabled = true;

	int findFreePagingTableSlot()
	{
		static size_t iSearchStartHintIndex = 0;

		for (size_t iI = 0; iI < g_pagingTable.size(); iI++)
		{
			int iIndex = iSearchStartHintIndex++;

			if (iSearchStartHintIndex >= g_pagingTable.size())
			{
				iSearchStartHintIndex = 0;
			}

			if (g_pagingTable[iIndex].pPlot == NULL)
			{
				return iIndex;
			}
		}
		return -1;
	}

	int allocateNewPagingEntry()
	{
		if (g_pagingTable.size() <= g_iNumPagedInPlots++)
		{
			g_pagingTable.push_back(GraphicsPagingInfo());
			return g_pagingTable.size() - 1;
		}
		return findFreePagingTableSlot();
	}

	int findOldestEvictablePagingEntry()
	{
		unsigned int iOldest = MAX_INT;
		int iResult = -1;

		for (int iI = 0; iI < static_cast<int>(g_pagingTable.size()); iI++)
		{
			if (g_pagingTable[iI].pPlot != NULL && g_pagingTable[iI].pPlot->getNonRequiredGraphicsMask() != ECvPlotGraphics::NONE)
			{
				if (g_pagingTable[iI].iSeq < iOldest)
				{
					iOldest = g_pagingTable[iI].iSeq;
					iResult = iI;
				}
			}
		}
		return iResult;
	}

	static const unsigned int DEFAULT_MAX_WORKING_SET_THRESHOLD_BEFORE_EVICTION = 1024U * 1024U * 1024U * 2U; // 2 GB
	static const unsigned int DEFAULT_OS_MEMORY_ALLOWANCE = 1024U * 1024U * 512U; // 512 MB

	struct PagingCounts
	{
		unsigned int processed;
		unsigned int demoted;
		unsigned int evicted;
		PagingCounts() : processed(0), demoted(0), evicted(0) {}
	};

#if defined(_WIN32) && !defined(_WIN64)
	bool readPagingSwitch(const char* name, bool fallback)
	{
		char value[2];
		return GetEnvironmentVariableA(name, value, sizeof(value)) == 1 && (value[0] == '0' || value[0] == '1')
			? value[0] == '1' : fallback;
	}

	bool adaptivePagingEnabled()
	{
		static const bool adaptive = readPagingSwitch("C2C_PAGING_WINDOW_V2",
			GC.getDefineINT("ADAPTIVE_GRAPHICS_PAGING", 1) != 0);
		return adaptive;
	}

	bool isGraphicsAutoplay(const CvGame& game)
	{
		const PlayerTypes player = game.getActivePlayer();
		return gDLL->GetAutorun() || (player != NO_PLAYER && game.getAIAutoPlay(player) > 0);
	}

	bool shouldPausePagingLoads(const CvGame& game)
	{
		if (isGraphicsAutoplay(game))
		{
			return true;
		}
		const PlayerTypes player = game.getActivePlayer();
		if (player == NO_PLAYER || !game.isFinalInitialized() || game.isGameMultiPlayer())
		{
			return false;
		}
		const CvPlayer& active = GET_PLAYER(player);
		// The End Turn flag stays set until the player regains control. Automated
		// moves during the player's turn do not set it.
		return active.isAlive() && active.isEndTurn()
			&& getBugOptionBOOL("MainInterface__MinimizeAITurnSlices", false);
	}

	struct MemorySample
	{
		unsigned long long workingSet, privateBytes;
		unsigned long long freeAddressSpace, largestFreeRegion;
		bool addressSpaceKnown;
		MemorySample() : workingSet(0), privateBytes(0), freeAddressSpace(0), largestFreeRegion(0),
			addressSpaceKnown(false) {}
	};

	class PagingMemory
	{
	public:
		PagingMemory() : m_hasProcessSample(false), m_lastProcessSample(0), m_workingSetLimit(0),
			m_pressure(false), m_scanning(false), m_lastScan(0), m_address(0), m_free(0), m_largest(0) {}

		void update(DWORD now, const win32::Stopwatch& timer)
		{
			if (!m_hasProcessSample || now - m_lastProcessSample >= 250)
			{
				PROCESS_MEMORY_COUNTERS_EX counters;
				if (GetProcessMemoryInfo(GetCurrentProcess(), reinterpret_cast<PROCESS_MEMORY_COUNTERS*>(&counters), sizeof(counters)))
				{
					sample.workingSet = counters.WorkingSetSize;
					sample.privateBytes = counters.PrivateUsage;
				}
				if (!m_hasProcessSample)
				{
					const int desiredKiB = GC.getDefineINT("MAX_DESIRED_MEMORY_USED",
						DEFAULT_MAX_WORKING_SET_THRESHOLD_BEFORE_EVICTION / 1024);
					m_workingSetLimit = desiredKiB > 0 ? static_cast<unsigned long long>(desiredKiB) * 1024
						: DEFAULT_MAX_WORKING_SET_THRESHOLD_BEFORE_EVICTION;
					MEMORYSTATUSEX memory;
					memory.dwLength = sizeof(memory);
					const int allowanceKiB = GC.getDefineINT("OS_MEMORY_ALLOWANCE", DEFAULT_OS_MEMORY_ALLOWANCE / 1024);
					const unsigned long long allowance = allowanceKiB > 0
						? static_cast<unsigned long long>(allowanceKiB) * 1024 : 0;
					if (GlobalMemoryStatusEx(&memory) && memory.ullTotalPhys > allowance)
					{
						m_workingSetLimit = std::min(m_workingSetLimit, memory.ullTotalPhys - allowance);
					}
					m_hasProcessSample = true;
				}
				m_lastProcessSample = now;
			}
			if (!m_scanning && (!sample.addressSpaceKnown || now - m_lastScan >= 2000))
			{
				SYSTEM_INFO systemInfo;
				GetSystemInfo(&systemInfo);
				m_address = reinterpret_cast<ULONG_PTR>(systemInfo.lpMinimumApplicationAddress);
				m_free = m_largest = 0;
				m_scanning = true;
			}
			// Continue a sweep across updates so querying fragmented x86 address space
			// does not cause a single long update. Use only complete sweeps for pressure.
			for (int i = 0; m_scanning && i < 64 && timer.ElapsedMilliseconds() < 0.75; ++i)
			{
				MEMORY_BASIC_INFORMATION region;
				const SIZE_T queried = VirtualQuery(reinterpret_cast<const void*>(m_address), &region, sizeof(region));
				if (queried != 0 && region.State == MEM_FREE)
				{
					m_free += region.RegionSize;
					m_largest = std::max(m_largest, static_cast<unsigned long long>(region.RegionSize));
				}
				const ULONG_PTR next = queried != 0
					? reinterpret_cast<ULONG_PTR>(region.BaseAddress) + region.RegionSize : 0;
				if (next > m_address)
				{
					m_address = next;
				}
				else
				{
					sample.freeAddressSpace = m_free;
					sample.largestFreeRegion = m_largest;
					sample.addressSpaceKnown = true;
					m_lastScan = now;
					m_scanning = false;
				}
			}
			m_pressure = GraphicsPagingWindow::underPressure(m_pressure, sample.workingSet, m_workingSetLimit,
				sample.addressSpaceKnown, sample.freeAddressSpace, sample.largestFreeRegion);
		}

		bool pressure() const { return m_pressure; }
		MemorySample sample;

	private:
		bool m_hasProcessSample;
		DWORD m_lastProcessSample;
		unsigned long long m_workingSetLimit;
		bool m_pressure;
		bool m_scanning;
		DWORD m_lastScan;
		ULONG_PTR m_address;
		unsigned long long m_free, m_largest;
	};

	PagingMemory g_pagingMemory;
	using GraphicsPagingWindow::PlotBounds;

	struct PagingWindow
	{
		MapTypes map;
		const CvViewport* viewport;
		int width, height, offsetX, offsetY, transform;
		int centerX, centerY, backgroundPlot;
		size_t stalePlot;
		bool globe, revisitBackground, prioritizeLandmarks;
		GraphicsPagingWindow::PlotRing nearPlots;
		GraphicsPagingWindow::PlotRing landmarkPlots;
		PagingWindow() : map(NO_MAP), viewport(NULL), width(0), height(0), offsetX(0), offsetY(0),
			transform(0), centerX(-1), centerY(-1), backgroundPlot(0), stalePlot(0), globe(false),
			revisitBackground(false), prioritizeLandmarks(false) {}
	};

	PagingWindow g_pagingWindow;

	enum OpeningViewPhase { OPENING_VIEW_NONE, OPENING_VIEW_WAITING, OPENING_VIEW_PAGING, OPENING_VIEW_FLUSHING };
	struct OpeningView
	{
		OpeningViewPhase phase;
		bool overlayRequested;
		unsigned int idleUpdates;
		DWORD flushStarted;
		bool retriedMissingGraphics;
		int width, height;
		PlotBounds bounds;
		GraphicsPagingWindow::PlotRing plots;
		OpeningView() : phase(OPENING_VIEW_NONE), overlayRequested(false), idleUpdates(0), flushStarted(0),
			retriedMissingGraphics(false),
			width(0), height(0) {}
	};
	OpeningView g_openingView;

	void finishOpeningView()
	{
		const bool hideOverlay = g_openingView.overlayRequested;
		g_openingView = OpeningView();
		if (hideOverlay && gDLL && !gDLL->GetDone() && gDLL->getPythonIFace()->isInitialized())
		{
			Cy::call_optional(PYScreensModule, "hideOpeningViewLoading");
		}
	}

	struct PagingDistances
	{
		int radii[ECvPlotGraphics::NUM];
		ECvPlotGraphics::type managed;
		int nearRadius;

		PagingDistances() : managed(ECvPlotGraphics::NONE), nearRadius(8)
		{
			radii[0] = GC.getDefineINT("PAGE_IN_DIST_SYMBOLS", 100);
			radii[1] = GC.getDefineINT("PAGE_IN_DIST_FEATURES", 7);
			radii[2] = GC.getDefineINT("PAGE_IN_DIST_RIVER", 40);
			radii[3] = GC.getDefineINT("PAGE_IN_DIST_ROUTE", 100);
			radii[4] = GC.getDefineINT("PAGE_IN_DIST_UNIT", 15);
			radii[5] = GC.getDefineINT("PAGE_IN_DIST_CITY", 5);
			for (int i = 0; i < ECvPlotGraphics::NUM; ++i)
			{
				if (radii[i] != -1)
				{
					managed = managed | ECvPlotGraphics::fromIndex(i);
				}
			}
			nearRadius = std::min(32, std::max(nearRadius, std::max(radii[1], std::max(radii[4], radii[5]))));
		}

		ECvPlotGraphics::type demand(const CvMap& map, const CvPlot& plot, int warmBorder) const
		{
			const int dx = GraphicsPagingWindow::axisDistance(g_pagingWindow.centerX, plot.getX(),
				map.getGridWidth(), map.isWrapX());
			const int dy = GraphicsPagingWindow::axisDistance(g_pagingWindow.centerY, plot.getY(),
				map.getGridHeight(), map.isWrapY());
			ECvPlotGraphics::type result = ECvPlotGraphics::NONE;
			for (int i = 0; i < ECvPlotGraphics::NUM; ++i)
			{
				const ECvPlotGraphics::type type = ECvPlotGraphics::fromIndex(i);
				const int extra = (type & (ECvPlotGraphics::FEATURE | ECvPlotGraphics::UNIT | ECvPlotGraphics::CITY))
					? warmBorder : 0;
				if (radii[i] != -1 && GraphicsPagingWindow::withinDistance(dx, dy,
					static_cast<long long>(radii[i]) + extra))
				{
					result = result | type;
				}
			}
			return result;
		}
	};

	CvPlot* plotAtOffset(const CvMap& map, const CvViewport& viewport, int dx, int dy)
	{
		const int width = map.getGridWidth();
		const int height = map.getGridHeight();
		// On wrapping maps each plot has one offset, including at half-map distance.
		if ((map.isWrapX() && (dx < -width / 2 || dx > (width - 1) / 2))
			|| (map.isWrapY() && (dy < -height / 2 || dy > (height - 1) / 2)))
		{
			return NULL;
		}
		const int x = GraphicsPagingWindow::mapCoordinate(g_pagingWindow.centerX + dx, width, map.isWrapX());
		const int y = GraphicsPagingWindow::mapCoordinate(g_pagingWindow.centerY + dy, height, map.isWrapY());
		return x >= 0 && y >= 0 && viewport.isInViewport(x, y) ? map.plot(x, y) : NULL;
	}

	void visitLandmarks(const CvMap& map, const CvViewport& viewport, const PagingDistances& distances,
		const win32::Stopwatch& timer, PagingCounts& counts, const PlotBounds* bounds)
	{
		const int featureRadius = distances.radii[1];
		const int cityRadius = distances.radii[5];
		int radius = std::min(distances.nearRadius, std::max(featureRadius, cityRadius) - 1);
		const bool opening = g_openingView.phase == OPENING_VIEW_PAGING;
		if (bounds)
		{
			radius = std::min(radius, bounds->radius());
		}
		const TeamTypes team = GC.getGame().getActiveTeam();
		if (team == NO_TEAM || radius < 0)
		{
			g_pagingWindow.prioritizeLandmarks = false;
			return;
		}
		for (int i = 0; i < 256 && timer.ElapsedMilliseconds() < 2.0; ++i)
		{
			if (i == 0 && opening)
			{
				g_openingView.idleUpdates = 0;
			}
			int dx, dy;
			if (!g_pagingWindow.landmarkPlots.next(radius, dx, dy))
			{
				g_pagingWindow.prioritizeLandmarks = false;
				return;
			}
			if (bounds && !bounds->contains(dx, dy))
			{
				continue;
			}
			CvPlot* plot = plotAtOffset(map, viewport, dx, dy);
			if (!plot || !plot->isRevealed(team, false))
			{
				continue;
			}
			const CvCity* city = plot->getPlotCity();
			if (city && GraphicsPagingWindow::withinDistance(dx, dy, cityRadius) && city->isRevealed(team, false))
			{
				plot->setRequireGraphicsVisible(ECvPlotGraphics::CITY, true);
				++counts.processed;
			}
			else if (GraphicsPagingWindow::withinDistance(dx, dy, featureRadius))
			{
				const ImprovementTypes improvement = plot->getRevealedImprovementType(team, false);
				if (improvement != NO_IMPROVEMENT)
				{
					const CvImprovementInfo& info = GC.getImprovementInfo(improvement);
					if (info.isActsAsCity() && info.isMilitaryStructure())
					{
						plot->setRequireGraphicsVisible(ECvPlotGraphics::FEATURE, true);
						++counts.processed;
					}
				}
			}
		}
	}

	PlotBounds sampleScreenBounds(const CvMap& map, const CvViewport& viewport,
		int width, int height, int divisions, int& hits)
	{
		PlotBounds bounds;
		hits = 0;
		if (width > 0 && height > 0)
		{
			for (int row = 0; row <= divisions; ++row)
			{
				for (int column = 0; column <= divisions; ++column)
				{
					NiPoint3 point;
					const CvPlot* plot = gDLL->getEngineIFace()->pickPlot(column * (width - 1) / divisions,
						row * (height - 1) / divisions, point);
					if (plot && map.plot(plot->getX(), plot->getY()) == plot && viewport.isInViewport(plot->getX(), plot->getY()))
					{
						bounds.radiusX = std::max(bounds.radiusX, GraphicsPagingWindow::axisDistance(g_pagingWindow.centerX,
							plot->getX(), map.getGridWidth(), map.isWrapX()));
						bounds.radiusY = std::max(bounds.radiusY, GraphicsPagingWindow::axisDistance(g_pagingWindow.centerY,
							plot->getY(), map.getGridHeight(), map.isWrapY()));
						++hits;
					}
				}
			}
		}
		return bounds;
	}

	PlotBounds measureOpeningView(const CvMap& map, const CvViewport& viewport, const PagingDistances& distances)
	{
		// Cover the sampled opening view and a one-tile margin. Use the normal
		// near range if the scene cannot be picked yet.
		int hits;
		const PlotBounds visible = sampleScreenBounds(map, viewport, g_openingView.width, g_openingView.height, 4, hits);
		return PlotBounds(
			hits >= 5 && visible.radiusX > 0 ? visible.radiusX + 1 : distances.nearRadius,
			hits >= 5 && visible.radiusY > 0 ? visible.radiusY + 1 : distances.nearRadius);
	}

	bool visitOpeningView(const CvMap& map, const CvViewport& viewport, const PagingDistances& distances,
		const win32::Stopwatch& timer, PagingCounts& counts)
	{
		const TeamTypes team = GC.getGame().getActiveTeam();
		const int radius = g_openingView.bounds.radius();
		for (int i = 0; i < 256 && timer.ElapsedMilliseconds() < 4.0; ++i)
		{
			if (i == 0)
			{
				g_openingView.idleUpdates = 0;
			}
			int dx, dy;
			if (!g_openingView.plots.next(radius, dx, dy))
			{
				return true;
			}
			if (!g_openingView.bounds.contains(dx, dy))
			{
				continue;
			}
			CvPlot* plot = plotAtOffset(map, viewport, dx, dy);
			if (plot && plot->isRevealed(team, false))
			{
				const ECvPlotGraphics::type required = distances.demand(map, *plot, 0)
					& (plot->isActiveVisible(false) ? ECvPlotGraphics::ALL : ~ECvPlotGraphics::UNIT);
				if (required != ECvPlotGraphics::NONE)
				{
					plot->setRequireGraphicsVisible(required, true);
					++counts.processed;
				}
			}
		}
		return false;
	}

	struct OpeningReadiness
	{
		int missingGraphics, dirtyPlots, dirtyCities;
		OpeningReadiness() : missingGraphics(0), dirtyPlots(0), dirtyCities(0) {}
	};

	OpeningReadiness openingReadiness(const CvMap& map, const CvViewport& viewport,
		const PagingDistances& distances)
	{
		OpeningReadiness readiness;
		const TeamTypes team = GC.getGame().getActiveTeam();
		const PlotBounds& bounds = g_openingView.bounds;
		for (int dy = -bounds.radiusY; dy <= bounds.radiusY; ++dy)
		{
			for (int dx = -bounds.radiusX; dx <= bounds.radiusX; ++dx)
			{
				const CvPlot* plot = plotAtOffset(map, viewport, dx, dy);
				if (!plot || !plot->isRevealed(team, false))
				{
					continue;
				}
				const ECvPlotGraphics::type required = distances.demand(map, *plot, 0)
					& (plot->isActiveVisible(false) ? ECvPlotGraphics::ALL : ~ECvPlotGraphics::UNIT);
				for (int i = 0; i < ECvPlotGraphics::NUM; ++i)
				{
					const ECvPlotGraphics::type layer = ECvPlotGraphics::fromIndex(i);
					readiness.missingGraphics += (required & layer) && !plot->isGraphicsVisible(layer);
				}
				readiness.dirtyPlots += (required & ECvPlotGraphics::FEATURE) && plot->isLayoutDirty();
				const CvCity* city = plot->getPlotCity();
				readiness.dirtyCities += (required & ECvPlotGraphics::CITY) && city
					&& city->isRevealed(team, false) && city->isLayoutDirty();
			}
		}
		return readiness;
	}

	void visitNearPlots(const CvMap& map, const CvViewport& viewport, const PagingDistances& distances,
		const win32::Stopwatch& timer, PagingCounts& counts)
	{
		int dx, dy;
		for (int i = 0; i < 64 && timer.ElapsedMilliseconds() < 2.0
			&& g_pagingWindow.nearPlots.next(distances.nearRadius, dx, dy); ++i)
		{
			if (CvPlot* plot = plotAtOffset(map, viewport, dx, dy))
			{
				const ECvPlotGraphics::type required = distances.demand(map, *plot, 0);
				if (required != ECvPlotGraphics::NONE)
				{
					plot->setRequireGraphicsVisible(required, true);
					++counts.processed;
				}
			}
		}
	}

	void visitStalePlots(const CvMap& map, const CvViewport& viewport, const PagingDistances& distances,
		const win32::Stopwatch& timer, PagingCounts& counts, bool loadsPaused = false)
	{
		const bool pressure = g_pagingMemory.pressure();
		const int warmBorder = pressure ? 2 : 8;
		const size_t limit = std::min(static_cast<size_t>(256), g_pagingTable.size());
		for (size_t i = 0; i < limit && timer.ElapsedMilliseconds() < 3.0; ++i)
		{
			if (g_pagingWindow.stalePlot >= g_pagingTable.size())
			{
				g_pagingWindow.stalePlot = 0;
			}
			CvPlot* plot = g_pagingTable[g_pagingWindow.stalePlot++].pPlot;
			if (!plot || map.plot(plot->getX(), plot->getY()) != plot)
			{
				continue;
			}
			const ECvPlotGraphics::type retained = viewport.isInViewport(plot->getX(), plot->getY())
				? distances.demand(map, *plot, warmBorder) : ECvPlotGraphics::NONE;
			const ECvPlotGraphics::type unneeded = distances.managed & ~retained;
			if (unneeded == ECvPlotGraphics::NONE)
			{
				continue;
			}
			const ECvPlotGraphics::type previouslyUnneeded = plot->getNonRequiredGraphicsMask();
			plot->setRequireGraphicsVisible(unneeded, false, !loadsPaused);
			const ECvPlotGraphics::type nowUnneeded = plot->getNonRequiredGraphicsMask();
			if ((nowUnneeded & ~previouslyUnneeded) != ECvPlotGraphics::NONE)
			{
				++counts.demoted;
			}
			// Outside the warm band, release expensive feature instances before
			// pressure builds. Keep light symbols and routes while they are needed.
			const ECvPlotGraphics::type eviction = nowUnneeded & distances.managed
				& (pressure ? ECvPlotGraphics::ALL : g_pagingWindow.globe ? ECvPlotGraphics::NONE : ECvPlotGraphics::FEATURE);
			if (eviction != ECvPlotGraphics::NONE)
			{
				plot->hideGraphics(eviction, !loadsPaused);
				++counts.evicted;
			}
		}
	}

	void updateWindowPaging(const CvMap& map, const CvPlot& lookatPlot, const win32::Stopwatch& timer,
		PagingCounts& counts, bool loadsPaused)
	{
		if (loadsPaused && !g_pagingMemory.pressure())
		{
			return;
		}
		const CvViewport& viewport = *map.getCurrentViewport();
		int offsetX, offsetY;
		viewport.getMapOffset(offsetX, offsetY);
		const bool globe = gDLL->getEngineIFace()->isGlobeviewUp();
		const int transform = viewport.getTransformType();
		const bool newView = g_pagingWindow.map != map.getType() || g_pagingWindow.viewport != &viewport
			|| g_pagingWindow.width != viewport.getGridWidth() || g_pagingWindow.height != viewport.getGridHeight()
			|| g_pagingWindow.offsetX != offsetX || g_pagingWindow.offsetY != offsetY
			|| g_pagingWindow.transform != transform || g_pagingWindow.globe != globe;
		const bool viewChanged = newView || g_pagingWindow.centerX != lookatPlot.getX()
			|| g_pagingWindow.centerY != lookatPlot.getY();
		if (viewChanged)
		{
			// A one-tile pan keeps the ordinary pager fast. Larger jumps and viewport changes get the landmark pass.
			const bool cameraJump = g_pagingWindow.viewport && (newView
					|| GraphicsPagingWindow::axisDistance(g_pagingWindow.centerX, lookatPlot.getX(), map.getGridWidth(), map.isWrapX()) > 1
					|| GraphicsPagingWindow::axisDistance(g_pagingWindow.centerY, lookatPlot.getY(), map.getGridHeight(), map.isWrapY()) > 1);
			g_pagingWindow.prioritizeLandmarks = !globe && transform == VIEWPORT_TRANSFORM_TYPE_WINDOW
				&& (g_pagingWindow.prioritizeLandmarks || cameraJump);
			g_pagingWindow.landmarkPlots.reset();
			g_pagingWindow.nearPlots.reset();
			if (newView || g_pagingWindow.backgroundPlot >= viewport.numPlots())
			{
				g_pagingWindow.backgroundPlot = 0;
				g_pagingWindow.revisitBackground = false;
			}
			else if (g_pagingWindow.backgroundPlot > 0)
			{
				// Finish the current walk before revisiting plots classified from the old center.
				g_pagingWindow.revisitBackground = true;
			}
			g_pagingWindow.map = map.getType();
			g_pagingWindow.viewport = &viewport;
			g_pagingWindow.width = viewport.getGridWidth();
			g_pagingWindow.height = viewport.getGridHeight();
			g_pagingWindow.offsetX = offsetX;
			g_pagingWindow.offsetY = offsetY;
			g_pagingWindow.transform = transform;
			g_pagingWindow.globe = globe;
			g_pagingWindow.centerX = lookatPlot.getX();
			g_pagingWindow.centerY = lookatPlot.getY();
		}

		const PagingDistances distances;
		if (loadsPaused)
		{
			// Free stale graphics under pressure without applying pending requests.
			visitStalePlots(map, viewport, distances, timer, counts, true);
			return;
		}
		if (g_openingView.phase != OPENING_VIEW_NONE)
		{
			if (globe || transform != VIEWPORT_TRANSFORM_TYPE_WINDOW)
			{
				finishOpeningView();
			}
			else if (viewport.hasPendingAction() || viewChanged || !viewport.isInViewport(lookatPlot.getX(), lookatPlot.getY()))
			{
				g_openingView.phase = OPENING_VIEW_WAITING;
				return;
			}
			else if (g_openingView.phase == OPENING_VIEW_FLUSHING)
			{
				// Projection can settle after the first sampling pass. Grow the footprint
				// before uncovering it, and let the engine process queued layouts.
				const PlotBounds visible = measureOpeningView(map, viewport, distances);
				PlotBounds& bounds = g_openingView.bounds;
				const OpeningReadiness readiness = openingReadiness(map, viewport, distances);
				const bool footprintGrew = visible.radiusX > bounds.radiusX || visible.radiusY > bounds.radiusY;
				if (footprintGrew || (readiness.missingGraphics && !g_openingView.retriedMissingGraphics))
				{
					bounds.radiusX = std::max(bounds.radiusX, visible.radiusX);
					bounds.radiusY = std::max(bounds.radiusY, visible.radiusY);
					g_openingView.retriedMissingGraphics = !footprintGrew;
					g_openingView.plots.reset();
					g_openingView.phase = OPENING_VIEW_PAGING;
					return;
				}
				if ((readiness.dirtyPlots || readiness.dirtyCities)
					&& GetTickCount() - g_openingView.flushStarted < 1500)
				{
					return;
				}
				finishOpeningView();
			}
			else
			{
				if (g_openingView.phase == OPENING_VIEW_WAITING)
				{
					g_openingView.bounds = measureOpeningView(map, viewport, distances);
					g_openingView.retriedMissingGraphics = false;
					g_openingView.plots.reset();
					g_openingView.phase = OPENING_VIEW_PAGING;
					g_openingView.idleUpdates = 0;
					g_pagingWindow.landmarkPlots.reset();
					g_pagingWindow.prioritizeLandmarks = true;
				}
				if (g_pagingWindow.prioritizeLandmarks)
				{
					visitLandmarks(map, viewport, distances, timer, counts, &g_openingView.bounds);
				}
				if (!g_pagingWindow.prioritizeLandmarks && visitOpeningView(map, viewport, distances, timer, counts))
				{
					g_openingView.phase = OPENING_VIEW_FLUSHING;
					g_openingView.flushStarted = GetTickCount();
				}
				visitStalePlots(map, viewport, distances, timer, counts);
				return;
			}
		}

		if (g_pagingWindow.prioritizeLandmarks)
		{
			visitLandmarks(map, viewport, distances, timer, counts, NULL);
			if (g_pagingWindow.prioritizeLandmarks)
			{
				visitStalePlots(map, viewport, distances, timer, counts);
				return;
			}
		}
		// At a frame boundary, the immediate camera neighborhood takes priority.
		visitNearPlots(map, viewport, distances, timer, counts);
		visitStalePlots(map, viewport, distances, timer, counts);
		// Small viewport walks retain legacy coverage for light graphics (and for
		// user-defined long ranges) without sorting the active map on every update.
		for (int i = 0; i < 256 && g_pagingWindow.backgroundPlot < viewport.numPlots()
			&& timer.ElapsedMilliseconds() < 4.0; ++i)
		{
			CvPlot* plot = viewport.plotByIndex(g_pagingWindow.backgroundPlot++);
			if (plot && viewport.isInViewport(plot->getX(), plot->getY()))
			{
				const ECvPlotGraphics::type required = distances.demand(map, *plot, 0);
				if (required != ECvPlotGraphics::NONE)
				{
					plot->setRequireGraphicsVisible(required, true);
					++counts.processed;
				}
			}
		}
		if (g_pagingWindow.revisitBackground && g_pagingWindow.backgroundPlot >= viewport.numPlots())
		{
			g_pagingWindow.backgroundPlot = 0;
			g_pagingWindow.revisitBackground = false;
		}
	}

	void logPagingTrace(DWORD now, bool adaptive, const CvMap& map, const CvPlot& lookat,
		const PagingCounts& counts, double elapsedMilliseconds)
	{
		static DWORD intervalStart = now;
		static unsigned int frames = 0;
		static PagingCounts totals;
		static unsigned long long totalMicroseconds = 0;
		static unsigned int maximumMicroseconds = 0;
		static bool wroteHeader = false;

		const unsigned int microseconds = static_cast<unsigned int>(elapsedMilliseconds * 1000.0);
		++frames;
		totalMicroseconds += microseconds;
		maximumMicroseconds = std::max(maximumMicroseconds, microseconds);
		totals.processed += counts.processed;
		totals.demoted += counts.demoted;
		totals.evicted += counts.evicted;
		if (now - intervalStart < 2000)
		{
			return;
		}
		const char* log = "GraphicsPagingWindow.log";
		if (!wroteHeader)
		{
			gDLL->logMsg(log, "tick_ms\tmode\tmap\tcenter_x\tcenter_y\tworking_set_kib\tprivate_kib\t"
				"free_va_kib\tlargest_free_va_kib\tpressure\tframes\ttotal_update_us\tmax_update_us\t"
				"processed\tdemoted\tevicted\tresident", false, false);
			wroteHeader = true;
		}
		const MemorySample& sample = g_pagingMemory.sample;
		gDLL->logMsg(log, CvString::format("%u\t%d\t%d\t%d\t%d\t%I64u\t%I64u\t%I64u\t%I64u\t%d\t"
			"%u\t%I64u\t%u\t%u\t%u\t%u\t%u", static_cast<unsigned int>(now), adaptive ? 1 : 0,
			static_cast<int>(map.getType()), lookat.getX(), lookat.getY(), sample.workingSet / 1024,
			sample.privateBytes / 1024, sample.freeAddressSpace / 1024, sample.largestFreeRegion / 1024,
			g_pagingMemory.pressure() ? 1 : 0, frames, totalMicroseconds, maximumMicroseconds,
			totals.processed, totals.demoted, totals.evicted, g_iNumPagedInPlots).c_str(), false, false);
		intervalStart = now;
		frames = 0;
		totals = PagingCounts();
		totalMicroseconds = 0;
		maximumMicroseconds = 0;
	}
#endif

	bool NeedToFreeMemory()
	{
		PROCESS_MEMORY_COUNTERS pmc;
		static unsigned int uiMaxMem = 0xFFFFFFFF;
		static const unsigned int PAGING_TEST_ALLOC = GC.getDefineINT("PAGING_TEST_ALLOC", 0);
		static const unsigned int PAGING_TEST_ALLOC_NUM = GC.getDefineINT("PAGING_TEST_ALLOC_NUM", 0);

		if (PAGING_TEST_ALLOC != 0 && PAGING_TEST_ALLOC_NUM != 0)
		{
			std::vector<void*> test_allocs;
			for (unsigned int i = 0; i < PAGING_TEST_ALLOC_NUM; ++i)
			{
				void* test_alloc = malloc(PAGING_TEST_ALLOC);

				if (!test_alloc) break;

				test_allocs.push_back(test_alloc);
			}
			for (size_t i = 0; i < test_allocs.size(); ++i)
			{
				free(test_allocs[i]);
			}
			return false;
		}
		if (uiMaxMem == 0xFFFFFFFF)
		{
			MEMORYSTATUSEX memoryStatus;

			memoryStatus.dwLength = sizeof(memoryStatus);
			GlobalMemoryStatusEx(&memoryStatus);

			uiMaxMem = 1024 * GC.getDefineINT("MAX_DESIRED_MEMORY_USED", DEFAULT_MAX_WORKING_SET_THRESHOLD_BEFORE_EVICTION / 1024);

			DWORDLONG usableMemory = memoryStatus.ullTotalPhys - 1024 * (DWORDLONG)GC.getDefineINT("OS_MEMORY_ALLOWANCE", DEFAULT_OS_MEMORY_ALLOWANCE / 1024);
			if (usableMemory < uiMaxMem)
			{
				uiMaxMem = (unsigned int)usableMemory;
			}
		}
		GetProcessMemoryInfo(GetCurrentProcess(), &pmc, sizeof(pmc));

		if (pmc.WorkingSetSize > uiMaxMem)
		{
			OutputDebugString(CvString::format("Found need to free memory: %u used vs %u target\n", pmc.WorkingSetSize, uiMaxMem).c_str());
			return true;
		}
		return false;
	}
}

bool EvictGraphics()
{
	int iEvictionIndex = findOldestEvictablePagingEntry();

	if (iEvictionIndex == -1)
	{
		return false;
	}

	g_pagingTable[iEvictionIndex].pPlot->hideNonRequiredGraphics();
	return true;
}

struct PlotDist
{
	CvPlot* plot;
	int dist2;

	PlotDist(CvPlot* plot, int dist2) : plot(plot), dist2(dist2)
	{
	}

	PlotDist() : plot(NULL), dist2(0) {}

	bool operator<(const PlotDist& other) const
	{
		return dist2 < other.dist2;
	}
};

CvPlotPaging::paging_handle CvPlotPaging::AddPlot(CvPlot* plot)
{
	int newHandle = allocateNewPagingEntry();
	FAssertMsg(newHandle >= 0, "Couldn't allocate plot paging entry!");

	GraphicsPagingInfo* pPagingInfo = &g_pagingTable[newHandle];

	pPagingInfo->iSeq = ++g_iCurrentSeq;
	pPagingInfo->pPlot = plot;

	return newHandle;
}

void CvPlotPaging::RemovePlot(CvPlotPaging::paging_handle handle)
{
	FAssertMsg(handle >= 0 && handle < static_cast<CvPlotPaging::paging_handle>(g_pagingTable.size()), "CvPlot paging handle is not valid");
	FAssertMsg(g_pagingTable[handle].pPlot != NULL, "CvPlot was not paged");
	g_pagingTable[handle].pPlot = NULL;
	--g_iNumPagedInPlots;
}
void CvPlotPaging::ResetPaging()
{
	g_bWasGraphicsPagingEnabled = true;
	g_iLastLookatX = -1;
	g_iLastLookatY = -1;
#if defined(_WIN32) && !defined(_WIN64)
	g_pagingWindow = PagingWindow();
	finishOpeningView();
#endif
}

void CvPlotPaging::RequestOpeningView()
{
#if defined(_WIN32) && !defined(_WIN64)
	finishOpeningView();
	g_openingView.phase = OPENING_VIEW_WAITING;
#endif
}

void CvPlotPaging::ShowOpeningViewLoading()
{
#if defined(_WIN32) && !defined(_WIN64)
	if (g_openingView.phase == OPENING_VIEW_NONE
		|| !GC.isGraphicalPaging() || !adaptivePagingEnabled() || !GC.IsGraphicsInitialized()
		|| !gDLL->getPythonIFace()->isInitialized() || shouldPausePagingLoads(GC.getGame()))
	{
		return;
	}
	// The executable can close this screen while bringing up the HUD. Asking
	// again is safe when it is already visible and restores it when needed.
	std::vector<int> dimensions;
	if (Cy::call_optional(PYScreensModule, "showOpeningViewLoading", dimensions) && dimensions.size() == 2
		&& dimensions[0] > 0 && dimensions[1] > 0)
	{
		g_openingView.width = dimensions[0];
		g_openingView.height = dimensions[1];
		g_openingView.overlayRequested = true;
	}
#endif
}

// Straight line distance squared, wrapped in x and y direction.
// It doesn't really matter that some maps don't wrap, perf of the paging will
// be consistent regardless.
int ToroidalDistanceSq (int x1, int y1, int x2, int y2, int w, int h)
{
	int dx = std::abs(x2 - x1);
	int dy = std::abs(y2 - y1);

	if (dx > w / 2)
		dx = w - dx;

	if (dy > h / 2)
		dy = h - dy;

	return dx * dx + dy * dy;
}


static void updateLegacyPaging(const CvPlot* lookatPlot, PagingCounts* counts)
{
	if (GC.isGraphicalPaging())
	{
		if (!lookatPlot)
		{
			return;
		}
		const int centerX = lookatPlot->getX();
		const int centerY = lookatPlot->getY();

		// Gather and sort all plots by distance to view center
		std::vector<PlotDist> plots;
		const CvMap& map = GC.getMap();
		plots.reserve(map.numPlots());
		for (int i = 0; i < map.numPlots(); i++)
		{
			CvPlot* plot = map.plotByIndex(i);
			if (plot)
			{
				plots.push_back(PlotDist(map.plotByIndex(i), ToroidalDistanceSq(centerX, centerY, plot->getX(), plot->getY(), map.getGridWidth(), map.getGridHeight())));
			}
		}
		algo::sort(plots);

		// How far did the camera move since last frame?
		const int moveDist2 = (centerX - g_iLastLookatX) * (centerX - g_iLastLookatX) + (centerY - g_iLastLookatY) * (centerY - g_iLastLookatY);

		// How much time we can allow for paging this frame, it varies by how fast the camera is moving
		const int pagingFrameTime = 10 + GC.getDefineINT("PAGING_FRAME_TIME_MS", 100) / (1 + 4*moveDist2);

		win32::Stopwatch pageTimer;
		pageTimer.Start();

		// Evict graphics first, allowing at least 1/2 our time budget for it (we definitely want to make sure we don't run out of memory!)
		while (NeedToFreeMemory() && pageTimer.ElapsedMilliseconds() < pagingFrameTime * 0.5)
		{
			if (!EvictGraphics())
			{
				break; // we in trouble now!
			}
			if (counts)
			{
				++counts->evicted;
			}
		}

		// The min distance different plot graphics should be paged in at
		const int pageInDistances[] = {
			GC.getDefineINT("PAGE_IN_DIST_SYMBOLS", 100),
			GC.getDefineINT("PAGE_IN_DIST_FEATURES", 7),
			GC.getDefineINT("PAGE_IN_DIST_RIVER", 40),
			GC.getDefineINT("PAGE_IN_DIST_ROUTE", 100),
			GC.getDefineINT("PAGE_IN_DIST_UNIT", 15),
			GC.getDefineINT("PAGE_IN_DIST_CITY", 5),
		};

		// Loop all plots in order from distance to the view center, toggling the appropriate plot graphics flags
		for (std::vector<PlotDist>::iterator itr = plots.begin(); itr != plots.end() && pageTimer.ElapsedMilliseconds() < pagingFrameTime; ++itr)
		{
			if (counts)
			{
				++counts->processed;
			}
			for (int graphicsType = 0; graphicsType < ECvPlotGraphics::NUM; ++graphicsType)
			{
				if (pageInDistances[graphicsType] != -1)
				{
					itr->plot->setRequireGraphicsVisible(ECvPlotGraphics::fromIndex(graphicsType), itr->dist2 < pageInDistances[graphicsType] * pageInDistances[graphicsType]);
				}
			}
		}
		g_iLastLookatX = centerX;
		g_iLastLookatY = centerY;

		g_bWasGraphicsPagingEnabled = true;
	}
	else if (g_bWasGraphicsPagingEnabled)
	{
		const CvMap& map = GC.getMap();
		for (int i = 0; i < map.numPlots(); i++)
		{
			map.plotByIndex(i)->disableGraphicsPaging();
		}
		g_bWasGraphicsPagingEnabled = false;
#if defined(_WIN32) && !defined(_WIN64)
		g_pagingWindow = PagingWindow();
#endif
	}
}

void CvPlotPaging::UpdatePaging()
{
	PROFILE_EXTRA_FUNC();

	const CvPlot* lookatPlot = GC.isGraphicalPaging() ? gDLL->getInterfaceIFace()->getLookAtPlot() : NULL;
#if defined(_WIN32) && !defined(_WIN64)
	static const bool trace = readPagingSwitch("C2C_PAGING_WINDOW_TRACE", false);
	const bool adaptive = adaptivePagingEnabled();
	const bool loadsPaused = adaptive && GC.isGraphicalPaging() && shouldPausePagingLoads(GC.getGame());
	if (g_openingView.phase != OPENING_VIEW_NONE)
	{
		// The executable can pause updates while it finishes loading. Only
		// count updates that actually reach the DLL without advancing the preload.
		if (!adaptive || !GC.isGraphicalPaging() || loadsPaused || ++g_openingView.idleUpdates >= 120)
		{
			finishOpeningView();
		}
		else
		{
			ShowOpeningViewLoading();
			if (!GC.IsGraphicsInitialized() || GC.getGame().getActiveTeam() == NO_TEAM)
			{
				return;
			}
		}
	}
	if (!lookatPlot || (!adaptive && !trace))
	{
		updateLegacyPaging(lookatPlot, NULL);
		return;
	}

	const CvMap& map = GC.getMap();
	win32::Stopwatch timer;
	timer.Start();
	const DWORD now = GetTickCount();
	g_pagingMemory.update(now, timer);
	PagingCounts counts;
	if (!adaptive)
	{
		updateLegacyPaging(lookatPlot, &counts);
	}
	else if (GC.IsGraphicsInitialized() && map.getGridWidth() > 0 && map.getGridHeight() > 0
		&& map.plot(lookatPlot->getX(), lookatPlot->getY()) == lookatPlot)
	{
		updateWindowPaging(map, *lookatPlot, timer, counts, loadsPaused);
		g_bWasGraphicsPagingEnabled = true;
	}
	if (trace)
	{
		logPagingTrace(now, adaptive, map, *lookatPlot, counts, timer.ElapsedMilliseconds());
	}
#else
	updateLegacyPaging(lookatPlot, NULL);
#endif
}

const int CvPlotPaging::INVALID_HANDLE = -1;
