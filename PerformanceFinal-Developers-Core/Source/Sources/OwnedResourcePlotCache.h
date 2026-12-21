#pragma once

#include "AIPlotCandidateIndex.h"
#include <map>
#include <vector>

// Transient, map-owned results. A shared ascending plot scan initializes every
// player; subsequent notifications touch only the changed plot/player.
class OwnedResourcePlotCache
{
    bool m_ready;
    int m_map;
    std::vector<AIPlotCandidateIndex> m_owned;
    std::vector<std::map<int, BonusTypes> > m_guardable;
    std::vector<std::map<int, BonusTypes> > m_unimproved; // Slot zero is unowned land/water.
    std::map<int, AIPlotCandidateIndex> m_bonusPlots; // Raw global rows, shared by every civilization.
public:
    OwnedResourcePlotCache() : m_ready(false), m_map(-1) {}
    bool ready() const { return m_ready; }
    void clear()
    {
        m_ready = false;
        std::vector<AIPlotCandidateIndex>().swap(m_owned);
        std::vector<std::map<int, BonusTypes> >().swap(m_guardable);
        std::vector<std::map<int, BonusTypes> >().swap(m_unimproved);
        m_bonusPlots.clear();
    }
    void begin(int map, int players)
    {
        m_ready = false;
        m_map = map;
        m_owned.resize(players);
        m_guardable.resize(players);
        m_unimproved.assign(players + 1, std::map<int, BonusTypes>());
        m_bonusPlots.clear();
        for (int player = 0; player < players; ++player)
        {
            m_owned[player].begin(map);
            m_guardable[player].clear();
        }
    }
    void append(int index, int owner, BonusTypes bonus, BonusTypes unimproved = NO_BONUS, BonusTypes rawBonus = NO_BONUS)
    {
        if (rawBonus != NO_BONUS)
        {
            std::map<int, AIPlotCandidateIndex>::iterator row = m_bonusPlots.find(rawBonus);
            if (row == m_bonusPlots.end())
            {
                row = m_bonusPlots.insert(std::make_pair((int)rawBonus, AIPlotCandidateIndex())).first;
                row->second.begin(m_map);
            }
            row->second.append(index);
        }
        if (unimproved != NO_BONUS) m_unimproved[owner + 1][index] = unimproved;
        if (owner == NO_PLAYER) return;
        m_owned[owner].append(index);
        if (bonus != NO_BONUS) m_guardable[owner][index] = bonus;
    }
    void complete()
    {
        for (size_t player = 0; player < m_owned.size(); ++player)
            m_owned[player].complete();
        for (std::map<int, AIPlotCandidateIndex>::iterator row = m_bonusPlots.begin(); row != m_bonusPlots.end(); ++row)
            row->second.complete();
        m_ready = true;
    }
    void updateResource(int index, int owner, BonusTypes bonus, BonusTypes unimproved = NO_BONUS)
    {
        if (!m_ready) return;
        if (unimproved == NO_BONUS) m_unimproved[owner + 1].erase(index);
        else m_unimproved[owner + 1][index] = unimproved;
        if (owner == NO_PLAYER) return;
        if (bonus == NO_BONUS) m_guardable[owner].erase(index);
        else m_guardable[owner][index] = bonus;
    }
    void updateOwner(int index, int oldOwner, int owner, BonusTypes bonus, BonusTypes unimproved = NO_BONUS)
    {
        if (!m_ready) return;
        if (oldOwner != owner)
        {
            m_unimproved[oldOwner + 1].erase(index);
            if (oldOwner != NO_PLAYER)
            {
                m_owned[oldOwner].setMembership(m_map, index, false);
                m_guardable[oldOwner].erase(index);
            }
            if (owner != NO_PLAYER)
                m_owned[owner].setMembership(m_map, index, true);
        }
        updateResource(index, owner, bonus, unimproved);
    }
    const std::vector<int>& owned(int player) const { return m_owned[player].get(); }
    const std::map<int, BonusTypes>& guardable(int player) const { return m_guardable[player]; }
    const std::map<int, BonusTypes>& unimproved(int player) const { return m_unimproved[player + 1]; }
    void updateBonus(int index, BonusTypes previous, BonusTypes current)
    {
        if (!m_ready || previous == current) return;
        std::map<int, AIPlotCandidateIndex>::iterator old = m_bonusPlots.find(previous);
        if (old != m_bonusPlots.end()) old->second.setMembership(m_map, index, false);
        if (current == NO_BONUS) return;
        AIPlotCandidateIndex& row = m_bonusPlots[current];
        if (!row.ready(m_map)) { row.begin(m_map); row.complete(); }
        row.setMembership(m_map, index, true);
    }
    const std::vector<int>& bonusPlots(BonusTypes bonus) const
    {
        static const std::vector<int> empty;
        std::map<int, AIPlotCandidateIndex>::const_iterator row = m_bonusPlots.find(bonus);
        return row == m_bonusPlots.end() ? empty : row->second.get();
    }
};
