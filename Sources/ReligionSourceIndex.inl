#include <algorithm>
#include <map>
#include "FFreeListTrashArray.h"

namespace ReligionSourceIndex
{
    namespace
    {
        struct MapSources
        {
            bool ready;
            std::vector<std::vector<Source> > religions;
            MapSources() : ready(false) {}
        };
        struct Store
        {
            std::map<int, MapSources> maps;
            // Allows uninit during construction/teardown to erase by address
            // without reading not-yet-initialized city fields or the active map.
            std::map<const CvCity*, int> owners;
        };
        Store& store() { static Store* index = new Store; return *index; }
        Source key(const CvCity& city)
        { return Source(&city, city.getOwner(), city.getID() & FLTA_INDEX_MASK); }
        void update(MapSources& map, const CvCity& city, ReligionTypes religion, bool positive)
        {
            std::vector<Source>& row = map.religions[religion];
            const Source value = key(city);
            std::vector<Source>::iterator at = std::lower_bound(row.begin(), row.end(), value);
            const bool present = at != row.end() && at->city == &city;
            if (positive && !present) row.insert(at, value);
            else if (!positive && present) row.erase(at);
        }
    }
    const std::vector<Source>& cities(ReligionTypes religion)
    {
        const int whichMap = GC.getMap().getType();
        MapSources& map = store().maps[whichMap];
        if (!map.ready || map.religions.size() != (size_t)GC.getNumReligionInfos())
        {
            map.religions.clear();
            map.religions.resize(GC.getNumReligionInfos());
            for (int owner = 0; owner < MAX_PLAYERS; ++owner)
            {
                foreach_(const CvCity* city, GET_PLAYER((PlayerTypes)owner).cities())
                {
                    store().owners[city] = whichMap;
                    for (int r = 0; r < GC.getNumReligionInfos(); ++r)
                        if (city->getReligionInfluence((ReligionTypes)r) > 0)
                            map.religions[r].push_back(key(*city));
                }
            }
            map.ready = true;
        }
        return map.religions[religion];
    }
    void changed(const CvCity& city, ReligionTypes religion, bool positive)
    {
        if (city.getOwner() == NO_PLAYER) return;
        std::map<const CvCity*, int>::const_iterator known = store().owners.find(&city);
        const int whichMap = known == store().owners.end() ? GC.getMap().getType() : known->second;
        std::map<int, MapSources>::iterator map = store().maps.find(whichMap);
        if (map == store().maps.end() || !map->second.ready) return;
        if (map->second.religions.size() != (size_t)GC.getNumReligionInfos())
        { map->second.ready = false; return; }
        store().owners[&city] = whichMap;
        update(map->second, city, religion, positive);
    }
    void remove(const CvCity* city)
    {
        std::map<const CvCity*, int>::iterator known = store().owners.find(city);
        if (known == store().owners.end()) return;
        MapSources& map = store().maps[known->second];
        for (size_t r = 0; r < map.religions.size(); ++r)
        {
            std::vector<Source>& row = map.religions[r];
            for (std::vector<Source>::iterator at = row.begin(); at != row.end(); ++at)
                if (at->city == city) { row.erase(at); break; }
        }
        store().owners.erase(known);
    }
    void identityChanged(const CvCity& city)
    {
        std::map<const CvCity*, int>::const_iterator known = store().owners.find(&city);
        if (known == store().owners.end()) return;
        const int whichMap = known->second;
        remove(&city);
        store().owners[&city] = whichMap;
        MapSources& map = store().maps[whichMap];
        if (map.religions.size() != (size_t)GC.getNumReligionInfos())
        { map.ready = false; return; }
        for (int r = 0; r < GC.getNumReligionInfos(); ++r)
            if (city.getReligionInfluence((ReligionTypes)r) > 0)
                update(map, city, (ReligionTypes)r, true);
    }
    void reset()
    {
        store().maps.clear();
        store().owners.clear();
    }
}
