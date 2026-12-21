#pragma once

namespace CitySupportPolicy
{
    enum { ROUTINE = 4, MINIMUM = 8, EMERGENCY = 10, HAPPINESS = 3,
        PROPERTY = 3, CRISIS = 9, CANDIDATES = 8, SOFT_LIMIT = 10 };

    // Weighted gap is based on the same ten-turn forecast as getPropertyNeed.
    // A projected shortfall of a fifth of the operating range is a crisis.
    template<class Info>
    inline bool significant(const Info& info, int gap, int fraction)
    {
        const long long span = (long long)info.getOperationalRangeMax() - info.getOperationalRangeMin();
        const long long weight = info.getAIWeight() / 50;
        return gap > 0 && span > 0 && weight != 0
            && (long long)gap * fraction >= span * (weight < 0 ? -weight : weight);
    }

    template<class Info>
    inline bool crisis(const Info& info, int gap) { return significant(info, gap, 5); }

    template<class City>
    inline bool needsHappiness(const City& city, int bonus)
    {
        if (bonus<=0) return false;
        const int happy=city.happyLevel();
        if (city.unhappyLevel()>happy) return true;
        // At ten, require actual unrest rather than speculative growth.
        if (city.getMilitaryHappinessUnits()>=SOFT_LIMIT || city.AI_isEmphasizeAvoidGrowth()
            || city.isFoodProduction() || city.foodDifference()<=0) return false;
        return city.getFoodTurnsLeft()<=HAPPINESS && city.unhappyLevel(1)>happy;
    }

    template<class City>
    inline bool canSpareHappiness(const City& city, int cost)
    {
        return cost<=0 || city.happyLevel()-cost>=city.unhappyLevel();
    }

    // Rank before probing. Equal scores retain advertiser order.
    struct Candidates
    {
        int count, index[CANDIDATES], score[CANDIDATES];
        Candidates() : count(0) {}
        void add(int id, int value)
        {
            int n = count;
            while (n && value > score[n-1])
            {
                if (n < CANDIDATES) { score[n] = score[n-1]; index[n] = index[n-1]; }
                --n;
            }
            if (n == CANDIDATES) return;
            if (count < CANDIDATES) ++count;
            index[n] = id;
            score[n] = value;
        }
    };
}
