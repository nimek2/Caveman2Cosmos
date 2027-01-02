// Keep the text, permission checks and BUG options in the game DLL.
// The bridge owns the sprite batches and projects them for either camera.
namespace MapMarkers
{
	static Bridge send = NULL;
	static YieldBridge sendYields = NULL;
	static std::vector<unsigned char> yieldPlots;
	typedef bool (__cdecl *MarkerHeight)(int, int, float*);
	static MarkerHeight cachedHeight = NULL;
	static std::vector<LONG> pending;
	static volatile LONG changed = 0;
	static int width = 0, height = 0;
	static bool started = false;

	bool enabled() { return send != NULL; }

	void indicators(bool enabled)
	{
		if (send) send(Indicators, NULL, enabled, 0);
	}

	static void configure(HMODULE bridge)
	{
		send = reinterpret_cast<Bridge>(GetProcAddress(bridge, "C2CMapMarkers1"));
		if (send && !send(Prepare, NULL, 0, 0)) send = NULL;
		cachedHeight = send ? reinterpret_cast<MarkerHeight>(GetProcAddress(bridge, "C2CMapMarkerHeight1")) : NULL;
		sendYields = send && NUM_YIELD_TYPES == 3 && GC.getMAX_YIELD_STACK() == 10
			? reinterpret_cast<YieldBridge>(GetProcAddress(bridge, "C2CMapYields1")) : NULL;
	}

	bool yields(const CvPlot& plot, const int* amounts, float scale, float alpha)
	{
		if (!sendYields || !started) return false;
		const int x = plot.getX(), y = plot.getY();
		if (x < 0 || y < 0 || x >= width || y >= height) return false;
		const int i = y*width+x;
		// Paging and visibility passes clear even the plots without icons.
		if ((!amounts && !yieldPlots[i]) || GC.getMap().plotByIndex(i) != &plot) return false;
		if (!sendYields(x, y, amounts, scale, alpha)) return false;
		yieldPlots[i] = scale > 0;
		return true;
	}

	static float markerHeight(const CvPlot& plot)
	{
		float z;
		if (cachedHeight && cachedHeight(plot.getX(), plot.getY(), &z)) return z;
		return plot.getPoint().z;
	}

	static std::vector<int> previousSigns;
	static PlayerTypes player = NO_PLAYER;

	static void reset()
	{
		if (started) send(Reset, NULL, 0, 0);
		started = false;
		player = NO_PLAYER;
		width = height = 0;
		pending.clear();
		yieldPlots.clear();
		previousSigns.clear();
	}

	void dirty(int x, int y)
	{
		if (x >= 0 && x < width && y >= 0 && y < height)
		{
			const int i = x + y*width;
			_InterlockedOr(&pending[i/32], LONG(1u << (i%32)));
			InterlockedExchange(&changed, 1);
		}
	}

	bool click(int x, int y, bool open)
	{
		if (!started || gDLL->getInterfaceIFace()->getInterfaceMode() != INTERFACEMODE_SELECTION) return false;
		const int index = send(Pick, NULL, x, y)-1;
		if (index < 0 || index >= GC.getMap().numPlots()) return false;
		CvCity* c = GC.getMap().plotByIndex(index)->getPlotCity();
		if (!c || !c->isRevealed(GC.getGame().getActiveTeam(), true)) return false;
		if (gDLL->getEngineIFace()->isGlobeviewUp())
		{
			gDLL->getInterfaceIFace()->lookAt(c->plot()->getPoint(), CAMERALOOKAT_NORMAL);
			gDLL->getEngineIFace()->toggleGlobeview();
			return true;
		}
		if (!c->canBeSelected()) return false;
		if (open) gDLL->getInterfaceIFace()->selectCity(c);
		else GC.getGame().selectCity(c, gDLL->ctrlKey(), gDLL->altKey(), gDLL->shiftKey());
		return true;
	}

	static unsigned color(const NiColorA& c)
	{
		return (unsigned(c.a*255)<<24) | (unsigned(c.r*255)<<16) | (unsigned(c.g*255)<<8) | unsigned(c.b*255);
	}

	static void bar(Bar& out, const std::vector<float>& portions, const std::vector<NiColorA>& colors)
	{
		for (int i = 0; i < 3; ++i)
		{
			out.fraction[i] = portions[i];
			out.color[i] = color(colors[i]);
		}
	}

	static void city(const CvPlot& plot, TeamTypes team)
	{
		Item item = {};
		item.x = plot.getX();
		item.y = plot.getY();
		CvCity* c = plot.getPlotCity();
		if (!c || !c->isRevealed(team, true))
		{
			send(City, &item, 0, 0);
			return;
		}
		item.height = markerHeight(plot);
		if (c->isCapital()) item.flags |= Capital;
		NiColorA dot, ink;
		c->getCityBillboardSizeIconColors(dot, ink);
		item.dot = color(dot);
		item.ink = color(ink);
		CvWStringBuffer name, icons, production;
		GAMETEXT.buildCityBillboardCityNameString(name, c);
		GAMETEXT.buildCityBillboardIconString(icons, c);
		const CvWString size = CvWString::format(L"%d", c->getPopulation());
		item.size = size.c_str();
		item.title = name.getCString();
		item.icons = icons.getCString();
		if (c->canBeSelected())
		{
			item.flags |= Production;
			GAMETEXT.buildCityBillboardProductionString(production, c);
			item.production = production.getCString();
			item.button = c->getCityBillboardProductionIcon();
			std::vector<float> portions;
			std::vector<NiColorA> colors;
			if (c->getFoodBarPercentages(portions))
			{
				GAMETEXT.getCityBillboardFoodbarColors(c, colors);
				bar(item.food, portions, colors);
			}
			portions.clear();
			// Processes such as Wealth return true without filling a progress bar.
			if (c->getProductionBarPercentages(portions) && portions.size() >= NUM_INFOBAR_TYPES)
			{
				GAMETEXT.getCityBillboardProductionbarColors(c, colors);
				bar(item.work, portions, colors);
			}
		}
		send(City, &item, 0, 0);
	}

	static bool signs(const CvMap& map, TeamTypes team)
	{
		std::vector<int> values;
		if (!Cy::call_optional("CvAppInterface", "getTerrainSigns", values)) return false;
		if (values == previousSigns) return true;
		send(Signs, NULL, 0, 0);
		for (size_t i = 0; i < values.size(); )
		{
			if (values.size()-i < 4) return false;
			Item item = {};
			item.x = values[i++];
			item.y = values[i++];
			if (values[i++]) item.flags = Landmark;
			const unsigned count = values[i++];
			if (count > values.size()-i) return false;
			const CvPlot* plot = map.plot(item.x, item.y);
			if (count && plot && plot->isRevealed(team, true))
			{
				const std::wstring text(values.begin()+i, values.begin()+i+count);
				item.height = markerHeight(*plot);
				item.title = text.c_str();
				send(Sign, &item, 0, 0);
			}
			i += count;
		}
		previousSigns.swap(values);
		return true;
	}

	static void update(const CvMap& map, bool enabled)
	{
		if (!send) return;
		if (!enabled)
		{
			if (started) send(Frame, NULL, 0, -1);
			return;
		}
		static DWORD lastSigns;
		if (player != GC.getGame().getActivePlayer()) reset();
		const TeamTypes team = GC.getGame().getActiveTeam();
		const bool initial = !started;
		if (initial)
		{
			if (!send(Begin, NULL, map.getGridWidth(), map.getGridHeight())) return;
			started = true;
			player = GC.getGame().getActivePlayer();
			pending.assign((map.numPlots()+31)/32, 0);
			width = map.getGridWidth();
			height = map.getGridHeight();
			if (sendYields)
			{
				yieldPlots.assign(map.numPlots(), 0);
				if (gDLL->getInterfaceIFace()->isShowYields() || gDLL->getInterfaceIFace()->isCityScreenUp())
					GC.getMap().updateSymbolVisibility();
			}
			lastSigns = GetTickCount()-250;
		}
		// The defence text also depends on the current unit selection.
		// BtS can change that selection without dirtying individual cities.
		static bool ignoreWalls;
		static bool detail;
		CvDLLInterfaceIFaceBase* ui = gDLL->getInterfaceIFace();
		const bool check = GetTickCount()-lastSigns >= 250;
		const bool ignore = (check || ui->isDirty(SelectionButtons_DIRTY_BIT))
			? GC.getGame().selectionListIgnoreBuildingDefense() : ignoreWalls;
		const bool showDetail = gDLL->getGraphicOption(GRAPHICOPTION_CITY_DETAIL);
		if (initial || ignore != ignoreWalls || detail != showDetail)
		{
			ignoreWalls = ignore;
			detail = showDetail;
			for (int i = 0; i < MAX_PLAYERS; ++i)
			{
				const CvPlayer& owner = GET_PLAYER((PlayerTypes)i);
				if (!owner.isAlive()) continue;
				foreach_(const CvCity* c, owner.cities()) dirty(c->getX(), c->getY());
			}
		}
		if (InterlockedExchange(&changed, 0))
		{
			for (unsigned i = 0; i < pending.size(); ++i)
			{
				if (!pending[i]) continue;
				unsigned bits = InterlockedExchange(&pending[i], 0);
				for (unsigned j = 0; bits; ++j, bits >>= 1)
					if (bits & 1) city(*map.plotByIndex(i*32+j), team);
			}
		}
		if (check)
		{
			signs(map, team);
			lastSigns = GetTickCount();
		}
		const CvCity* selected = ui->getHeadSelectedCity();
		const int index = selected ? selected->getX() + selected->getY()*width : -1;
		// Bare map hides bars and signs but respects the plot yield toggle.
		const int mode = (ui->isCityScreenUp() || ui->isBareMapMode()) ? (sendYields ? 2 : 0) : 1;
		send(Frame, NULL, mode, index);
	}
}
