#pragma once

// Only disposable benchmark DLLs expose this entry point. The caller waits for
// the complete rebuild before starting autoplay or any measured turn interval.
#ifdef C2C_RECALCULATED_BENCHMARK
#include "CvGameAI.h"
#include "CvInitCore.h"

inline bool recalculateModifiersForBenchmark(CyGame&)
{
	CvGame& game = GC.getGame();
	const CvString marker = GC.getInitCore().getDLLPath() + "\\AIPerfBenchmark.active";
	if (GetFileAttributesA(marker.c_str()) == INVALID_FILE_ATTRIBUTES ||
		game.isNetworkMultiPlayer() || !game.isFinalInitialized() || game.isRecalculatingModifiers())
	{
		return false;
	}
	gDLL->logMsg("BenchmarkRecalculation.log", "START full CvGame::recalculateModifiers");
	// The popup's Yes action (CvNetRecalculateModifiers::Execute) calls this
	// exact method. No partial rebuild or replacement economy path is used.
	game.recalculateModifiers();
	gDLL->logMsg("BenchmarkRecalculation.log", "COMPLETE full CvGame::recalculateModifiers");
	return true;
}
#endif
