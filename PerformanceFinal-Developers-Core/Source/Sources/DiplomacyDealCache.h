#pragma once
#include <vector>

namespace DiplomacyDealCache
{
    // All calls belong to the serialized simulation owner, including when
    // Fluid End Turn runs that simulation on its existing world worker.
    class Evaluation
    {
        unsigned m_generation;
        Evaluation(const Evaluation&);
        Evaluation& operator=(const Evaluation&);
    public:
        Evaluation();
        ~Evaluation();
    };

    void shutdown();
    bool trading(int player, int team, bool includeCancelable, bool& result);
    bool price(int observer, int otherTeam, int& result);
    bool between(int player, int otherPlayer, std::vector<int>& deals);
}
