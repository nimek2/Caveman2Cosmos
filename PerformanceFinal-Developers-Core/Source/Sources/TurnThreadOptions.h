#pragma once
// BUG refreshes these requests on main. Active computations keep their mode.
namespace WorldTurn { void setDynamicTurns(bool enabled); }
namespace FaunaMultitask { void setUseMultitasking(bool enabled); }
