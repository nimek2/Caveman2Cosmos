#include "DiplomacyDealCache.h"
#include "DiplomacyDealIndex.h"
#include "TradeDecisionCache.h"
#include "CvDeal.h"

namespace DiplomacyDealCache
{
    namespace
    {
        struct Runtime
        {
            DiplomacyDealIndex::Snapshot<MAX_PLAYERS, MAX_TEAMS> snapshot;
            bool valid, building;
            unsigned depth, epoch, generation;
            int cached[MAX_PLAYERS][MAX_TEAMS];
            bool cachedReady[MAX_PLAYERS][MAX_TEAMS];
            int cachedTarget[MAX_PLAYERS][MAX_TEAMS];
            bool rowReady[MAX_PLAYERS];

            explicit Runtime(unsigned generation)
                : valid(false), building(false), depth(0), epoch(0), generation(generation) {}
        };

        Runtime* runtime = NULL;
        unsigned generation = 0;

        void capture(unsigned epoch)
        {
            Runtime& state = *runtime;
            state.building = true;
            state.snapshot.deals.clear();
            foreach_(CvDeal& deal, GC.getGame().deals())
            {
                DiplomacyDealIndex::Deal input;
                input.id = deal.getID();
                input.first = deal.getFirstPlayer();
                input.second = deal.getSecondPlayer();
                input.firstTeam = GET_PLAYER((PlayerTypes)input.first).getTeam();
                input.secondTeam = GET_PLAYER((PlayerTypes)input.second).getTeam();
                input.firstTrades = deal.getLengthFirstTrades() > 0;
                input.secondTrades = deal.getLengthSecondTrades() > 0;
                input.peace = deal.isPeaceDeal();
                input.mature = deal.turnsToCancel() <= 0;
                // NO_PLAYER has neither participant's master-only veto.
                // The remaining surrender/revolt conditions are read-only.
                input.revoltBlocked = deal.isUncancelableVassalDeal(NO_PLAYER, NULL);
                input.firstVassal = input.secondVassal = false;
                for (CLLNode<TradeData>* node = deal.headFirstTradesNode(); node; node = deal.nextFirstTradesNode(node))
                    if (CvDeal::isVassal(node->m_data.m_eItemType)) input.firstVassal = true;
                for (CLLNode<TradeData>* node = deal.headSecondTradesNode(); node; node = deal.nextSecondTradesNode(node))
                    if (CvDeal::isVassal(node->m_data.m_eItemType)) input.secondVassal = true;
                state.snapshot.deals.push_back(input);
            }
            std::memset(state.rowReady, 0, sizeof(state.rowReady));
            std::memset(state.cachedReady, 0, sizeof(state.cachedReady));
            state.epoch = epoch;
            state.valid = true;
            state.building = false;
        }

        bool ready()
        {
            if (!runtime || !runtime->depth || runtime->building) return false;
            unsigned epoch;
            // Reuse the existing trade cache's mutation/member/database fences
            // and technology/reset invalidations instead of a second epoch.
            if (!TradeDecisionCache::snapshotEpoch(epoch)) return false;
            if (!runtime->valid || runtime->epoch != epoch) capture(epoch);
            return true;
        }
    }

    Evaluation::Evaluation()
    {
        if (!runtime)
        {
            if (++generation == 0) ++generation;
            runtime = new Runtime(generation);
        }
        m_generation = runtime->generation;
        if (runtime->depth++ == 0)
        {
            runtime->valid = false;
            // Capture metadata and build observer rows only when queried.
        }
    }

    Evaluation::~Evaluation()
    {
        // A load/reset may have replaced the runtime during an engine callback.
        if (runtime && runtime->generation == m_generation && runtime->depth
            && --runtime->depth == 0) runtime->valid = false;
    }

    void shutdown()
    {
        delete runtime;
        runtime = NULL;
    }

    bool trading(int player, int team, bool includeCancelable, bool& result)
    {
        if (player < 0 || player >= MAX_PLAYERS || team < 0 || team >= MAX_TEAMS || !ready()) return false;
        if (!runtime->rowReady[player])
        {
            runtime->snapshot.buildRow(player);
            runtime->rowReady[player] = true;
        }
        result = runtime->snapshot.rows[player].trading[team][includeCancelable ? 1 : 0];
        return true;
    }

    bool between(int player, int otherPlayer, std::vector<int>& deals)
    {
        if (player < 0 || player >= MAX_PLAYERS || otherPlayer < 0 || otherPlayer >= MAX_PLAYERS || !ready()) return false;
        Runtime& state = *runtime;
        if (!state.rowReady[player])
        {
            state.snapshot.buildRow(player);
            state.rowReady[player] = true;
        }
        deals.clear();
        const std::vector<std::pair<int, int> >& partners = state.snapshot.rows[player].partners;
        for (size_t i = 0; i < partners.size(); ++i)
            if (partners[i].first == otherPlayer) deals.push_back(partners[i].second);
        return true;
    }

    bool price(int observer, int otherTeam, int& result, int targetTeam)
    {
        if (observer < 0 || observer >= MAX_PLAYERS || otherTeam < 0 || otherTeam >= MAX_TEAMS || !ready()) return false;
        Runtime& state = *runtime;
        if (!state.rowReady[observer])
        {
            state.snapshot.buildRow(observer);
            state.rowReady[observer] = true;
        }
        if (state.cachedReady[observer][otherTeam] && state.cachedTarget[observer][otherTeam] == targetTeam)
        {
            result = state.cached[observer][otherTeam];
            return true;
        }
        const unsigned epoch = state.epoch;
        int value = 0;
        const DiplomacyDealIndex::Row<MAX_TEAMS>& row = state.snapshot.rows[observer];
        for (unsigned i = row.offset[otherTeam]; i < row.offset[otherTeam + 1]; ++i)
        {
            const DiplomacyDealIndex::Entry& entry = row.prices[i];
            CvDeal* deal = GC.getGame().getDeal(entry.id);
            if (!deal) continue;
            if (targetTeam >= 0 && GET_PLAYER(entry.first ? deal->getSecondPlayer() : deal->getFirstPlayer()).getTeam() != targetTeam) continue;
            // Original lazy valuations run in their original contribution order.
            if (entry.first)
                value += GET_PLAYER(deal->getFirstPlayer()).AI_dealVal(deal->getSecondPlayer(), deal->getSecondTrades()) * (deal->getLengthFirstTrades() == 0 ? 2 : 1);
            else
                value += GET_PLAYER(deal->getSecondPlayer()).AI_dealVal(deal->getFirstPlayer(), deal->getFirstTrades()) * (deal->getLengthSecondTrades() == 0 ? 2 : 1);
        }
        unsigned currentEpoch;
        if (TradeDecisionCache::snapshotEpoch(currentEpoch) && currentEpoch == epoch)
        {
            state.cachedTarget[observer][otherTeam] = targetTeam;
            state.cached[observer][otherTeam] = value;
            state.cachedReady[observer][otherTeam] = true;
        }
        result = value;
        return true;
    }
}
