#include <algorithm>
#include <cassert>
#include <chrono>
#include <climits>
#include <cstdint>
#include <cstdlib>
#include <functional>
#include <iostream>
#include <map>
#include <vector>

#define foreach_(v,c) for (v : c)
#define PROFILE_EXTRA_FUNC()
#define PROFILE_FUNC()
namespace SmartUnits { bool enabled; }
namespace SmartPlots { bool enabled; }
namespace EmpireAI { bool enabled; }
namespace AdaptiveCities { struct {bool enabled;} option; }
namespace TurnIndexes { bool mapEnabled; }
void options(const char* arg) {
    int mask = std::atoi(arg);
    AdaptiveCities::option.enabled = EmpireAI::enabled = mask & 1;
    SmartUnits::enabled = mask & 2;
    TurnIndexes::mapEnabled = SmartPlots::enabled = mask & 4;
}
using Clock = std::chrono::steady_clock;
void trace(int n) { std::cout.write(reinterpret_cast<const char*>(&n), sizeof(n)); }
