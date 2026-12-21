// Included by CvGameCoreUtils.cpp after the engine bridge.
namespace WorldPlotRefresh
{
	void beforeSymbolRead()
	{
		if (!WorldTurn::onWorker()) return;
		const Queue& q = WorldTurn::active->plots;
		for (int i = 0; i < q.count; ++i)
		{
			const Layer layer = q.items[i].layer;
			if (layer == MINIMAP || layer == FOG || layer == TERRAIN) continue;
			struct Drain : WorldTurn::Call { void execute() {} } drain;
			WorldTurn::dispatch(drain, "plot::beforeSymbolRead");
			break;
		}
	}

	bool symbol(Layer layer, int x, int y, bool adjacent)
	{
		return WorldTurn::queuePlotWrite(layer, x, y, 0, adjacent, 0, "plot::symbol");
	}
}
namespace WorldTurn
{
	void flushPlotWrites()
	{
		using namespace WorldPlotRefresh;
		Queue& q = active->plots;
		const int count = q.count;
		q.count = 0;
		if (!count || active->cancel) return;
		// No worker writes while the main thread owns the simulation. Never
		// call updateFog here: it also advances gameplay visibility decay.
		CvDLLEngineIFaceBase* engine = originalDll()->getEngineIFace();
		for (int i = 0; i < count; ++i)
		{
			const Write& w = q.items[i];
			switch (w.layer)
			{
			case MINIMAP:
				originalDll()->getInterfaceIFace()->setMinimapColor((MinimapModeTypes)w.mode,
					w.x, w.y, (ColorTypes)w.value, w.alpha);
				break;
			case FOG:
				if (w.value == 0) engine->LightenVisibility((uint)w.x);
				else if (w.value == 1) engine->DarkenVisibility((uint)w.x);
				else engine->BlackenVisibility((uint)w.x);
				break;
			case TERRAIN:
				engine->RebuildPlot(w.x, w.y, (w.value & 1) != 0, (w.value & 2) != 0);
				break;
			default:
				CvPlot* plot = GC.getMap().plot(w.x, w.y);
				if (!plot) break;
				if (w.layer == FLAG) plot->updateFlagSymbol();
				else if (w.layer == FEATURE) plot->updateFeatureSymbol();
				else if (w.layer == SYMBOLS) plot->updateSymbols();
				else if (w.layer == RIVER) plot->updateRiverSymbol(false, w.value != 0);
				else if (w.layer == ROUTE) plot->updateRouteSymbol(false, w.value != 0);
				break;
			}
		}
	}
}
