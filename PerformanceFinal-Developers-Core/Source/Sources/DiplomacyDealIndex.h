#pragma once
#include <vector>
#include <cstring>
#include <utility>

// Numeric deal metadata. Valuation and all live state changes stay with the
// simulation owner; this index never consumes RNG or calls the engine.
namespace DiplomacyDealIndex
{
    struct Deal
    {
        int id, first, second, firstTeam, secondTeam;
        bool firstTrades, secondTrades, peace, mature, revoltBlocked;
        bool firstVassal, secondVassal;

        bool cancelable(int observer) const
        {
            return mature && !revoltBlocked
                && !(firstVassal && observer == second)
                && !(secondVassal && observer == first);
        }
    };

    struct Entry
    {
        int id;
        bool first;
    };

    template<int Teams> struct Row
    {
        bool trading[Teams][2];
        unsigned offset[Teams + 1], count[Teams];
        std::vector<Entry> prices;
        std::vector<std::pair<int, int> > partners; // Other player, deal ID; native order.
    };

    template<int Players, int Teams> struct Snapshot
    {
        std::vector<Deal> deals;
        Row<Teams> rows[Players];

        void buildRow(int observer)
        {
                Row<Teams>& row = rows[observer];
                row.partners.clear();
                row.prices.resize(deals.size() * 2);
                std::memset(row.trading, 0, sizeof(row.trading));
                std::memset(row.count, 0, sizeof(row.count));
                for (unsigned i = 0; i < deals.size(); ++i)
                {
                    const Deal& deal = deals[i];
                    if (deal.first == observer) row.partners.push_back(std::make_pair(deal.second, deal.id));
                    else if (deal.second == observer) row.partners.push_back(std::make_pair(deal.first, deal.id));
                    if (deal.peace) continue;
                    const bool cancel = deal.cancelable(observer);
                    if (deal.first == observer && deal.firstTrades)
                    {
                        row.trading[deal.secondTeam][1] = true;
                        if (cancel) row.trading[deal.secondTeam][0] = true;
                    }
                    if (deal.second == observer && deal.secondTrades)
                    {
                        row.trading[deal.firstTeam][1] = true;
                        if (cancel) row.trading[deal.firstTeam][0] = true;
                    }
                    if (cancel)
                    {
                        if (deal.secondTrades) ++row.count[deal.firstTeam];
                        if (deal.firstTrades) ++row.count[deal.secondTeam];
                    }
                }
                row.offset[0] = 0;
                for (int team = 0; team < Teams; ++team)
                {
                    row.offset[team + 1] = row.offset[team] + row.count[team];
                    row.count[team] = 0;
                }
                // Preserve the original deal order and the two independent
                // first/second tests, including two contributions for one team.
                for (unsigned i = 0; i < deals.size(); ++i)
                {
                    const Deal& deal = deals[i];
                    if (deal.peace || !deal.cancelable(observer)) continue;
                    if (deal.secondTrades)
                    {
                        Entry& entry = row.prices[row.offset[deal.firstTeam] + row.count[deal.firstTeam]++];
                        entry.id = deal.id;
                        entry.first = true;
                    }
                    if (deal.firstTrades)
                    {
                        Entry& entry = row.prices[row.offset[deal.secondTeam] + row.count[deal.secondTeam]++];
                        entry.id = deal.id;
                        entry.first = false;
                    }
                }
        }

        void build()
        {
            for (int observer = 0; observer < Players; ++observer) buildRow(observer);
        }
    };
}
