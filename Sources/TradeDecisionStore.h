#pragma once
#include <algorithm>
#include <map>
#include <vector>

namespace TradeDecisionStore
{
    typedef std::vector<int> Key;
    inline void appendItem(Key& key, int type, int data, bool offering, bool hidden)
    { key.push_back(type); key.push_back(data); key.push_back(offering); key.push_back(hidden); }

    class EvaluationMemo
    {
        std::map<Key, int> m_values;
        unsigned int m_epoch, m_depth, m_suspended;
    public:
        EvaluationMemo() : m_epoch(1), m_depth(0), m_suspended(0) {}
        void invalidate() { m_values.clear(); if (++m_epoch == 0) m_epoch = 1; }
        void begin() { if (!m_depth) invalidate(); ++m_depth; }
        void end() { if (m_depth && !--m_depth) invalidate(); }
        void beginMutation() { invalidate(); ++m_suspended; }
        void endMutation() { invalidate(); if (m_suspended) --m_suspended; }
        bool active() const { return m_depth && !m_suspended; }
        unsigned int epoch() const { return m_epoch; }
        bool lookup(const Key& key, int& value) const
        {
            if (!active()) return false;
            std::map<Key, int>::const_iterator it = m_values.find(key);
            if (it == m_values.end()) return false;
            value = it->second; return true;
        }
        void store(const Key& key, int value, unsigned int epoch)
        { if (active() && epoch == m_epoch) m_values[key] = value; }
    };

    template<int Teams> class PoliticalMemo
    {
        struct Entry { bool valid, refused; int attitude, threshold, turn; Entry() : valid(false) {} };
        Entry m_entries[Teams][Teams];
    public:
        void clear() { for (int a=0;a<Teams;++a) for (int b=0;b<Teams;++b) m_entries[a][b].valid=false; }
        bool lookup(int a, int b, int attitude, int threshold, int& age, bool& refused) const
        {
            const Entry& e=m_entries[a][b];
            if (!e.valid || e.attitude!=attitude || e.threshold!=threshold) return false;
            age=e.turn; refused=e.refused; return true;
        }
        void store(int a,int b,int attitude,int threshold,int turn,bool refused)
        { Entry& e=m_entries[a][b]; e.valid=true;e.attitude=attitude;e.threshold=threshold;e.turn=turn;e.refused=refused; }
    };

    class TechIndex
    {
        std::vector<std::vector<int> > m_units, m_buildings, m_projects, m_bonusUnits;
        std::vector<std::vector<int> > m_valuedBuildings, m_features;
        static void finish(std::vector<std::vector<int> >& groups)
        {
            for (size_t i=0;i<groups.size();++i)
            {
                std::sort(groups[i].begin(),groups[i].end());
                groups[i].erase(std::unique(groups[i].begin(),groups[i].end()),groups[i].end());
            }
        }
        static void add(std::vector<std::vector<int> >& groups,int tech,int object)
        { if (tech>=0 && (size_t)tech<groups.size()) groups[tech].push_back(object); }
    public:
        void begin(int technologies, int bonuses = 0) { m_units.assign(technologies,std::vector<int>());m_buildings=m_units;m_projects=m_units;m_valuedBuildings=m_units;m_features=m_units;m_bonusUnits.assign(bonuses,std::vector<int>()); }
        void unit(int tech,int object) { add(m_units,tech,object); }
        void building(int tech,int object) { add(m_buildings,tech,object); buildingValue(tech,object); }
        void buildingValue(int tech,int object) { add(m_valuedBuildings,tech,object); }
        void feature(int tech,int object) { add(m_features,tech,object); }
        void project(int tech,int object) { add(m_projects,tech,object); }
        void bonusUnit(int bonus,int object) { add(m_bonusUnits,bonus,object); }
        void complete() { finish(m_units);finish(m_buildings);finish(m_projects);finish(m_bonusUnits);finish(m_valuedBuildings);finish(m_features); }
        const std::vector<int>& units(int tech) const { return m_units[tech]; }
        const std::vector<int>& buildings(int tech) const { return m_buildings[tech]; }
        const std::vector<int>& buildingValues(int tech) const { return m_valuedBuildings[tech]; }
        const std::vector<int>& features(int tech) const { return m_features[tech]; }
        const std::vector<int>& projects(int tech) const { return m_projects[tech]; }
        const std::vector<int>& bonusUnits(int bonus) const { return m_bonusUnits[bonus]; }
    };
}
