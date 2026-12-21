#pragma once
#include <vector>
#include "FaunaMultitaskKernel.h"
class CvUnitAI;
class CvUnit;
class CvPlot;
class CvPlayer;
class CvSpawnInfo;

// BUG defaults to a worker (2); disabling it runs the same kernel inline (1).
// Developer overrides 0/1/2 remain available. Live-world writes stay on main.
namespace FaunaMultitask
{
    // Pending preference; latched before the next round job starts.
    void setUseMultitasking(bool enabled);
    // Drain and stop the worker before releasing a game or loading another save.
    void shutdown();
    void beginRound(int turn);
    bool deferAnimal(CvUnitAI& unit);
    bool deferNpcMoves(CvPlayer& player);
    bool deferPlayerTurn(CvPlayer& player);
    bool frozenAnimalEntry(const CvUnit& unit, const CvPlot& plot);
    bool deferBarbarianCreation();
    bool takeBarbarianCreation();
    void captureClassicBarbarianInputs(FaunaKernel::Packet& packet);
    const std::vector<FaunaKernel::Birth>* classicSpawnPlans();
    bool deferSpawns(int player);
    void finishRound();
    bool takeDeferredSpawn(int player);
    void endRound();
    const std::vector<int>* spawnCandidates(const CvSpawnInfo& rule);
    void flush(int endingTurn);
    void staticPlotChanged();
}
