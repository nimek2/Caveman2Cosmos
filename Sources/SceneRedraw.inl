// Included once from CvGame.cpp. The EXE owns presentation and the message loop.
namespace SceneRedraw
{
	State state;

	void finish()
	{
		// Drop the gate before calling into the engine. A synchronous callback
		// must execute normally, even when it asks for the same layer again.
		const unsigned int work = state.pending;
		state = State();
		if (!work || !GC.IsGraphicsInitialized()) return;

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
