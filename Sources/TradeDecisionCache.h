#pragma once
#include "DiplomacyCostProfile.h"
#include "TradeDecisionStore.h"
template<class T> class CLinkList;
struct TradeData;

namespace TradeDecisionCache
{
    enum Kind { Denial, DealValue, ConsiderOffer };
    bool enabled();
    bool original();
    bool indexed();
    bool indexedBonusUnits();
    // False outside an evaluation or while any state/database mutation is active.
    bool snapshotEpoch(unsigned int& epoch);
    bool technologyRefused(int source,int target,int attitude);
    const std::vector<int>& techUnits(int tech);
    const std::vector<int>& techBuildings(int tech);
    const std::vector<int>& techBuildingValues(int tech);
    const std::vector<int>& techFeatures(int tech);
    const std::vector<int>& techProjects(int tech);
    const std::vector<int>& bonusUnits(int bonus);
    const std::vector<int>& knownTechnologies(int team);
    void technologyChanged(int team);
    void reset();
    void membersChanged();
    struct Evaluation { bool active; Evaluation(); ~Evaluation(); };
    struct Mutation { Mutation(); ~Mutation(); };
    struct MemberChange { MemberChange(); ~MemberChange(); };
    struct DatabaseChange { DatabaseChange(); ~DatabaseChange(); };

    class Query
    {
        Kind m_kind;
        int m_source,m_target,m_item,m_data,m_option,m_change;
        const CLinkList<TradeData>* m_first;
        const CLinkList<TradeData>* m_second;
        TradeDecisionStore::Key m_key;
        unsigned int m_epoch;
        bool m_active,m_audit;
        DiplomacyCostProfile::Scope m_cost;
        void prepare();
        void verify(int value);
        Query(const Query&);
        Query& operator=(const Query&);
    public:
        Query(int source,int target,int item,int data);
        Query(Kind kind,int source,int target,const CLinkList<TradeData>* first,
            const CLinkList<TradeData>* second,int option,int change);
        bool lookup(int& value);
        int result(int value);
    };
}
