#pragma once
#include <limits.h>
#include <map>
#include <utility>
#include <windows.h>

// Presentation-only history, never an input to simulation decisions or saves.
// Readers never insert entries or fall back to live AI calculations.
namespace ScoreboardDisplay
{
struct Relation
{
    int attitude, closeBorders, willing;
    Relation() : attitude(INT_MAX), closeBorders(INT_MAX), willing(-1) {}
};
typedef std::pair<int, int> Players;
typedef std::pair<Players, int> WarRequest;
struct Store
{
    CRITICAL_SECTION mutex;
    std::map<Players, Relation> relations;
    std::map<WarRequest, int> warDenials;
    Store() { InitializeCriticalSection(&mutex); }
    ~Store() { DeleteCriticalSection(&mutex); }
private:
    Store(const Store&);
    Store& operator=(const Store&);
};
inline Store& store() { static Store value; return value; }
class Lock
{
    CRITICAL_SECTION& mutex;
    Lock(const Lock&);
    Lock& operator=(const Lock&);
public:
    explicit Lock(Store& value) : mutex(value.mutex) { EnterCriticalSection(&mutex); }
    ~Lock() { LeaveCriticalSection(&mutex); }
};
inline Relation relation(int player, int other)
{
    Store& value = store(); Lock lock(value);
    const std::map<Players, Relation>::const_iterator found = value.relations.find(Players(player, other));
    return found == value.relations.end() ? Relation() : found->second;
}
inline void rememberAttitude(int player, int other, int attitude)
{
    Store& value = store(); Lock lock(value);
    value.relations[Players(player, other)].attitude = attitude;
}
inline void rememberCloseBorders(int player, int other, int attitude)
{
    Store& value = store(); Lock lock(value);
    value.relations[Players(player, other)].closeBorders = attitude;
}
inline void rememberWilling(int player, int other, bool willing)
{
    Store& value = store(); Lock lock(value);
    value.relations[Players(player, other)].willing = willing ? 1 : 0;
}
inline void rememberWarDenial(int player, int other, int targetTeam, int denial)
{
    Store& value = store(); Lock lock(value);
    value.warDenials[WarRequest(Players(player, other), targetTeam)] = denial;
}
inline int warDenial(int player, int other, int targetTeam)
{
    Store& value = store(); Lock lock(value);
    const std::map<WarRequest, int>::const_iterator found = value.warDenials.find(WarRequest(Players(player, other), targetTeam));
    return found == value.warDenials.end() ? -1 : found->second;
}
inline void resetPlayer(int player)
{
    if (player < 0) return;
    Store& value = store(); Lock lock(value);
    for (std::map<Players, Relation>::iterator it = value.relations.begin(); it != value.relations.end();)
    {
        if (it->first.first == player || it->first.second == player) value.relations.erase(it++);
        else ++it;
    }
    for (std::map<WarRequest, int>::iterator it = value.warDenials.begin(); it != value.warDenials.end();)
    {
        if (it->first.first.first == player || it->first.first.second == player) value.warDenials.erase(it++);
        else ++it;
    }
}
}
