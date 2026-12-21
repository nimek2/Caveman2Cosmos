// Included once from CvGame.cpp. The EXE owns presentation and the message loop.
namespace SceneRedraw
{
	State state;

	// Only indices on the active map survive a call. A center read consumes
	// the pending selection early (e.g. a shadow mission needs it now).
	static int index(const CvPlot& plot)
	{
		const int id = GC.getMap().plotNum(plot.getX(), plot.getY());
		if (id < 0 || id >= GC.getMap().numPlots() || GC.getMap().plotByIndex(id) != &plot) return -1;
		return id;
	}
	bool queue(const CvPlot& plot, bool center)
	{
		const int id = index(plot);
		if (id < 0) return false;
		if (state.tiles.empty()) state.tiles.resize(GC.getMap().numPlots(), 0);
		if (!state.tiles[id]) state.dirty.push_back(id);
		state.tiles[id] |= center ? 3 : 1;
		return true;
	}
	bool takeCenter(const CvPlot& plot)
	{
		if (state.tiles.empty()) return false;
		const int id = index(plot);
		if (id < 0 || !(state.tiles[id] & 2)) return false;
		state.tiles[id] = 1;
		return true;
	}

	void finish()
	{
		// Drop the gate before calling into the engine. A synchronous callback
		// must execute normally, even when it asks for the same layer again.
		const unsigned int work = state.pending;
		std::vector<unsigned char> tiles;
		std::vector<int> dirty;
		if(work || !state.dirty.empty())Diagnostics::event("redraw",work,state.dirty.size(),0,0);
		tiles.swap(state.tiles);
		dirty.swap(state.dirty);
		state = State();
		if ((!work && dirty.empty()) || !GC.IsGraphicsInitialized()) return;
		for (size_t i = 0; i < dirty.size(); ++i)
		{
			const int id = dirty[i];
			CvPlot* plot = GC.getMap().plotByIndex(id);
			if (tiles[id] & 2) plot->refreshCenterUnit(false);
			if (!(work & MINIMAP)) plot->updateMinimapColor();
		}

		if (work & LANDSCAPE)
		{
			gDLL->getEngineIFace()->RebuildAllPlots();
			gDLL->getInterfaceIFace()->setDirty(GlobeLayer_DIRTY_BIT, true);
		}
		if (work & FLAGS) GC.getMap().updateFlagSymbols();
		if (work & MINIMAP) GC.getMap().updateMinimapColor();
		if (work & COLORS) gDLL->getInterfaceIFace()->setDirty(ColoredPlots_DIRTY_BIT, true);
		if (work & BLOCKADES) gDLL->getInterfaceIFace()->setDirty(BlockadedPlots_DIRTY_BIT, true);
	}

	void sync()
	{
		if (!gGlobals || !gDLL || !GC.getGamePointer() || !GC.IsGraphicsInitialized() || !gDLL->getInterfaceIFace()
			|| !GC.getGame().isFinalInitialized() || !CvPlayerAI::areStaticsInitialized())
		{
			state = State();
			return;
		}
		const CvGame& game = GC.getGame();
		const PlayerTypes id = game.getActivePlayer();
		if (id < 0 || id >= MAX_PC_PLAYERS || game.getGameState() == GAMESTATE_OVER)
		{
			// No calls into a torn-down scene.
			state = State();
			return;
		}
		const CvPlayerAI& viewer = GET_PLAYER(id);
		const bool automatic = game.getAIAutoPlay(id) > 0 || gDLL->GetAutorun();
		// The EXE activates the first player before synchronous settlement.
		// A pending batch is still between turns, including nested UI callbacks.
		const bool interactive = viewer.isTurnActive() && !TurnBatch::pending();
		if (!viewer.isAlive() || (!automatic && (interactive || !viewer.isHumanPlayer()))
			|| game.isPaused() || game.isGameMultiPlayer() || game.isMPOption(MPOPTION_SIMULTANEOUS_TURNS)
			|| game.isSimultaneousTeamTurns() || viewer.getAdvancedStartPoints() >= 0
			|| gDLL->GetWorldBuilderMode() || gDLL->isDiplomacy()
			|| gDLL->getInterfaceIFace()->isPopupUp() || gDLL->getInterfaceIFace()->isCityScreenUp())
		{
			if (state.sampled) finish();
			return;
		}

		// Cache OFF as well. No BUG/Python calls in the per-plot paths.
		if (!state.sampled)
		{
			state.sampled = true;
			state.active = getBugOptionBOOL("MainInterface__LimitSceneRedraw", true);
		}
	}
}
