#include <windows.h>
#include "CvTeam.h"
#include "CvInfos.h"

namespace TrainableUnitIndex
{
    namespace
    {
        struct Store
        {
            CRITICAL_SECTION mutex;
            volatile long epoch;
            boost155::shared_ptr<const std::vector<UnitTypes> > teams[MAX_TEAMS];
            Store() : epoch(0) { InitializeCriticalSection(&mutex); }
        };
        // Initialized on main by team reset, before city/AI worker queries.
        // Retain the store through static teardown; reset releases XML rows.
        Store& store() { static Store* value = new Store; return *value; }
        struct Lock
        {
            Store& value;
            explicit Lock(Store& index) : value(index) { EnterCriticalSection(&value.mutex); }
            ~Lock() { LeaveCriticalSection(&value.mutex); }
        private:
            Lock(const Lock&);
            Lock& operator=(const Lock&);
        };
    }

    Snapshot candidates(TeamTypes team)
    {
        Snapshot result;
        if (team < 0 || team >= MAX_TEAMS) return result;
        Store& index = store(); Lock lock(index);
        if (!index.teams[team])
        {
            boost155::shared_ptr<std::vector<UnitTypes> > units(new std::vector<UnitTypes>);
            const CvTeam& owner = GET_TEAM(team);
            for (int i = 0; i < GC.getNumUnitInfos(); ++i)
            {
                const UnitTypes unit = static_cast<UnitTypes>(i);
                const CvUnitInfo& info = GC.getUnitInfo(unit);
                if (info.getProductionCost() == -1
                    || !owner.isHasTech(static_cast<TechTypes>(info.getPrereqAndTech()))
                    || (info.getObsoleteTech() != NO_TECH && owner.isHasTech(static_cast<TechTypes>(info.getObsoleteTech()))))
                    continue;
                bool valid = true;
                foreach_(const TechTypes tech, info.getPrereqAndTechs())
                {
                    if (!owner.isHasTech(tech)) { valid = false; break; }
                }
                if (valid) units->push_back(unit);
            }
            index.teams[team] = units;
        }
        result.units = index.teams[team];
        result.team = team;
        result.epoch = &index.epoch;
        result.version = index.epoch;
        return result;
    }

    void invalidate(TeamTypes team)
    {
        if (team < 0 || team >= MAX_TEAMS) return;
        Store& index = store(); Lock lock(index);
        index.teams[team].reset();
        // Other teams keep their rows. In-flight readers conservatively fall
        // back to the native scan if any technology changes in a callback.
        InterlockedIncrement(&index.epoch);
    }

    void reset()
    {
        Store& index = store(); Lock lock(index);
        for (int team = 0; team < MAX_TEAMS; ++team) index.teams[team].reset();
        InterlockedIncrement(&index.epoch);
    }
}
