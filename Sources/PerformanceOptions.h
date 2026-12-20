#pragma once

// Include after the game and DLL interface definitions.
namespace PerformanceOptions
{
	inline bool eligible(const CvGame& game)
	{
		return game.isFinalInitialized() && !game.isGameMultiPlayer()
			&& !game.isMPOption(MPOPTION_SIMULTANEOUS_TURNS) && !game.isSimultaneousTeamTurns()
			&& !gDLL->GetWorldBuilderMode() && !game.isInAdvancedStart();
	}

	void resetMap();
}
