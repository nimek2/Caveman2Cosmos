// Included once from CvGame.cpp. The nine BUG controls keep the original
// thirteen switch IDs so diagnostic configurations can isolate any subsystem.
namespace PerformanceOptions
{
	static bool mapActive()
	{
		return SmartUnits::enabled || TurnIndexes::units || TurnIndexes::sites || TurnIndexes::mapEnabled
			|| SmartPath::enabled || Garrison::enabled || Rescue::enabled || SmartPlots::enabled || WorkerJobs::enabled;
	}

	void resetMap()
	{
		Staging::reset();
		UnitProgress::reset();
		Refuge::clear();
		UnitWork::clear();
		CvReachablePlotSet::ResetWorld();
		TurnRoster::reset();
		SmartUnits::reset();
		SmartPath::reset();
		Garrison::reset();
		Rescue::reset();
		Assignments::reset();
		Support::reset();
		SmartPlots::reset();
		Dispatch::reset();
		WorkerJobs::reset();
		TurnIndexes::reset();
	}

	// World cycles run before incrementGameTurn. Do not move this sample to
	// the player boundary or change the redraw sample in SceneRedraw::sync.
	static void beginWorld(CvGame& game)
	{
		SmartPython::beginRound(eligible(game) && game.getCurrentMap() == MAP_EARTH
			&& getBugOptionBOOL("MainInterface__SmartPythonProcessing", false), game.getGameTurn());
	}

	class PlayerOptions
	{
		int mask;
	public:
		explicit PlayerOptions(bool allowed) : mask(0)
		{
			// One BUG call for switches 3..12. Older scripts still have the
			// individual getters. A blocked game never enters Python here.
			if (allowed && (!Cy::call_optional(PYGameModule, "performancePlayerMask", mask)
				|| mask < 0 || (mask & ~0xffc) != 0))
				mask = -1;
		}
		bool on(int number, const char* key) const
		{
			return mask < 0 ? getBugOptionBOOL(key, false) : (mask & (1 << (number-1))) != 0;
		}
	};

	static void beginPlayers(CvGame& game)
	{
		// TurnBatch has its own environment override and player eligibility checks.
		TurnBatch::arm(game);
		const PlayerOptions options(eligible(game));
		const bool earth = game.getCurrentMap() == MAP_EARTH;
		AIPlans::beginRound(game.getGameTurn(), options.on(3, "MainInterface__PersistentAIPlans"));
		AdaptiveCities::option.beginRound(options.on(4, "MainInterface__AdaptiveCityManagement"));
		EmpireAI::beginRound(game.getGameTurn(), options.on(5, "MainInterface__AdaptiveEmpireManagement"));

		WorkerJobs::beginRound(earth && options.on(8, "MainInterface__SmartWorkerManagement"));
		Rescue::beginRound(earth && options.on(11, "MainInterface__SmartTransportManagement"));
		Garrison::beginRound(earth && options.on(10, "MainInterface__SmartGarrisonManagement"));
		if (WorkerJobs::enabled || Garrison::enabled || Rescue::enabled) Dispatch::beginRound();
		else Dispatch::reset();
		SmartPath::beginRound(earth && options.on(9, "MainInterface__SmartPathfinding"));
		SmartUnits::beginRound(earth && options.on(6, "MainInterface__SmartUnitProcessing"));
		if (!SmartUnits::enabled) UnitProgress::reset();
		TurnIndexes::beginRound(SmartUnits::enabled, EmpireAI::enabled && earth,
			earth && options.on(7, "MainInterface__SmartMapProcessing"));
		SmartPlots::beginRound(earth && options.on(12, "MainInterface__SmartPlotProcessing"));
		Support::beginRound(WorkerJobs::enabled && Garrison::enabled && Rescue::enabled);
		Assignments::beginRound(Support::enabled);
		Staging::beginRound();
		TurnRoster::beginRound();
		Refuge::clear();
		// Derive shared native rules only after all their consumers have sampled.
		TurnRules::beginRound();
	}
}
