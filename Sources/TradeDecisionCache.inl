#include <stdio.h>
#include <stdlib.h>
#include <limits.h>

namespace TradeDecisionCache
{
    namespace
    {
        struct Runtime
        {
            TradeDecisionStore::EvaluationMemo memo;
            TradeDecisionStore::PoliticalMemo<MAX_TEAMS> politics;
            TradeDecisionStore::TechIndex index;
            bool thresholdsReady[MAX_TEAMS], knownReady[MAX_TEAMS], indexReady;
            int thresholds[MAX_TEAMS], counts[8], referenceDepth, databaseDepth, membersDepth;
            std::vector<int> known[MAX_TEAMS];
            Runtime() : indexReady(false), referenceDepth(0), databaseDepth(0), membersDepth(0)
            { for(int t=0;t<MAX_TEAMS;++t) thresholdsReady[t]=knownReady[t]=false; }
        };
        Runtime* runtime = NULL;
        Runtime& state() { if (!runtime) runtime=new Runtime; return *runtime; }
        bool valid(int team) { return team>=0 && team<MAX_TEAMS; }
        bool supported(int item)
        {
            switch(item)
            {
            case TRADE_TECHNOLOGIES: case TRADE_RESOURCES: case TRADE_GOLD:
            case TRADE_GOLD_PER_TURN: case TRADE_MAPS: case TRADE_OPEN_BORDERS:
            case TRADE_DEFENSIVE_PACT: case TRADE_EMBASSY: case TRADE_RITE_OF_PASSAGE:
            case TRADE_FREE_TRADE_ZONE: return true;
            default: return false;
            }
        }
        bool appendList(TradeDecisionStore::Key& key,const CLinkList<TradeData>* list)
        {
            key.push_back(list ? list->getLength() : -1);
            if (list) for (CLLNode<TradeData>* n=list->head();n;n=list->next(n))
            {
                const TradeData& d=n->m_data;
                if (!supported(d.m_eItemType)) return false;
                TradeDecisionStore::appendItem(key,d.m_eItemType,d.m_iData,d.m_bOffering,d.m_bHidden);
            }
            return true;
        }
        void error(int kind,int source,int target,int got,int expected,bool rng)
        {
            const char* path=getenv("C2C_TRADE_CACHE_ERROR");
            if (!path || !*path) return;
            FILE* f=fopen(path,"a");if (!f) return;
            fprintf(f,"turn=%d kind=%d source=%d target=%d actual=%d expected=%d rngChanged=%d\n",
                GC.getGame().getGameTurn(),kind,source,target,got,expected,(int)rng);fclose(f);
        }
        struct Reference
        {
            Reference(){++state().referenceDepth;}
            ~Reference(){--state().referenceDepth;}
        };
        void ensureIndex()
        {
            Runtime& s=state();
            int counts[8]={GC.getNumTechInfos(),GC.getNumUnitInfos(),GC.getNumBuildingInfos(),GC.getNumProjectInfos(),GC.getNumSpecialBuildingInfos(),GC.getNumBonusInfos(),GC.getNumFeatureInfos(),GC.getNumBuildInfos()};
            bool same=s.indexReady;
            for(int i=0;i<8;++i) if(!s.indexReady || counts[i]!=s.counts[i]) same=false;
            if(same)return;
            DiplomacyCostProfile::Scope cost(DiplomacyCostProfile::TradeIndexBuild,-1);
            s.index.begin(counts[0],counts[5]);
            for(int i=0;i<counts[1];++i)
            {
                const CvUnitInfo& info=GC.getUnitInfo((UnitTypes)i);
                s.index.unit(info.getPrereqAndTech(),i);
                const std::vector<TechTypes>& techs=info.getPrereqAndTechs();
                for(size_t j=0;j<techs.size();++j)s.index.unit(techs[j],i);
                s.index.bonusUnit(info.getPrereqAndBonus(),i);
                const std::vector<BonusTypes>& bonuses=info.getPrereqOrBonuses();
                for(size_t j=0;j<bonuses.size();++j)s.index.bonusUnit(bonuses[j],i);
                // Production modifiers contribute to AI_baseBonusVal even
                // when this bonus is not a training prerequisite.
                for(int bonus=0;bonus<counts[5];++bonus)
                    if(info.getBonusProductionModifier((BonusTypes)bonus)!=0)s.index.bonusUnit(bonus,i);
            }
            for(int i=0;i<counts[2];++i)
            {
                const CvBuildingInfo& info=GC.getBuildingInfo((BuildingTypes)i);
                s.index.building(info.getPrereqAndTech(),i);
                const std::vector<TechTypes>& techs=info.getPrereqAndTechs();
                for(size_t j=0;j<techs.size();++j)s.index.building(techs[j],i);
                if(info.getSpecialBuilding()!=NO_SPECIALBUILDING)
                    s.index.building(GC.getSpecialBuildingInfo(info.getSpecialBuilding()).getTechPrereq(),i);
                // Research also values changes to existing buildings. Keep the trade list prerequisite-only.
                foreach_(const TechTypes t, info.getTechYieldChanges100() | map_keys) s.index.buildingValue(t,i);
                foreach_(const TechTypes t, info.getTechYieldModifiers() | map_keys) s.index.buildingValue(t,i);
                foreach_(const TechTypes t, info.getTechCommerceChanges100() | map_keys) s.index.buildingValue(t,i);
                foreach_(const TechTypes t, info.getTechCommerceModifiers() | map_keys) s.index.buildingValue(t,i);
                if(info.isAnyTechSpecialistChanges())
                    for(int t=0;t<counts[0];++t)
                        if(info.getTechSpecialistChangeArray(t))s.index.buildingValue(t,i);
            }
            for(int i=0;i<counts[3];++i)s.index.project(GC.getProjectInfo((ProjectTypes)i).getTechPrereq(),i);
            // Several worker actions may remove the same feature. complete() keeps one entry.
            for(int f=0;f<counts[6];++f)
                for(int b=0;b<counts[7];++b)
                    s.index.feature(GC.getBuildInfo((BuildTypes)b).getFeatureTech((FeatureTypes)f),f);
            s.index.complete();s.indexReady=true;
            for(int i=0;i<8;++i)s.counts[i]=counts[i];
            cost.work(counts[1]+counts[2]+counts[3]);
#ifdef C2C_VERIFY_TRADE_CACHE
            const char* verify=getenv("C2C_TRADE_BONUS_INDEX_VERIFY");
            if(verify && atoi(verify)!=0)
            {
                DiplomacyCostProfile::Scope audit(DiplomacyCostProfile::TradeBonusIndexReference,-1);
                for(int bonus=0;bonus<counts[5];++bonus)
                {
                    std::vector<int> expected;
                    for(int i=0;i<counts[1];++i)
                    {
                        const CvUnitInfo& info=GC.getUnitInfo((UnitTypes)i);
                        const std::vector<BonusTypes>& choices=info.getPrereqOrBonuses();
                        if(info.getPrereqAndBonus()==bonus || info.getBonusProductionModifier((BonusTypes)bonus)!=0
                            || std::find(choices.begin(),choices.end(),(BonusTypes)bonus)!=choices.end())expected.push_back(i);
                    }
                    audit.work(counts[1]);
                    if(expected!=s.index.bonusUnits(bonus)){audit.mismatch();error(-2,-1,-1,bonus,-1,false);}
                }
            }
#endif
        }
    }

    bool enabled(){static int use=-1;if(use<0){const char*p=getenv("C2C_TRADE_CACHE_MODE");use=!p||atoi(p)!=0;}return use!=0;}
    bool original(){return runtime && runtime->referenceDepth;}
    bool indexed(){return enabled() && GC.getGame().isFinalInitialized() && !original() && (!runtime || !runtime->databaseDepth);}
    bool indexedBonusUnits()
    {
        static int use=-1;
        if(use<0){const char* setting=getenv("C2C_BONUS_UNIT_INDEX");use=!setting||atoi(setting)!=0;}
        return use!=0 && indexed();
    }
    const std::vector<int>& techUnits(int tech){ensureIndex();return state().index.units(tech);}
    const std::vector<int>& techBuildings(int tech){ensureIndex();return state().index.buildings(tech);}
    const std::vector<int>& techBuildingValues(int tech){ensureIndex();return state().index.buildingValues(tech);}
    const std::vector<int>& techFeatures(int tech){ensureIndex();return state().index.features(tech);}
    const std::vector<int>& techProjects(int tech){ensureIndex();return state().index.projects(tech);}
    const std::vector<int>& bonusUnits(int bonus){ensureIndex();return state().index.bonusUnits(bonus);}
    const std::vector<int>& knownTechnologies(int team)
    {
        Runtime& s=state();
        if(!s.knownReady[team])
        {
            DiplomacyCostProfile::Scope cost(DiplomacyCostProfile::TradeKnownBuild,team);
            s.known[team].clear();
            for(int i=0;i<GC.getNumTechInfos();++i)if(GET_TEAM((TeamTypes)team).isHasTech((TechTypes)i))s.known[team].push_back(i);
            s.knownReady[team]=true;cost.work(GC.getNumTechInfos());
        }
        return s.known[team];
    }
    void technologyChanged(int team)
    {
        if(!runtime)return;
        if(valid(team))runtime->knownReady[team]=false;
        runtime->memo.invalidate();
    }
    void membersChanged()
    {
        if(!runtime)return;
        for(int i=0;i<MAX_TEAMS;++i)runtime->thresholdsReady[i]=false;
        runtime->memo.invalidate();
    }
    void reset()
    {
        if(!runtime)return;
        runtime->memo.invalidate();runtime->politics.clear();runtime->indexReady=false;
        for(int t=0;t<MAX_TEAMS;++t)runtime->thresholdsReady[t]=runtime->knownReady[t]=false;
    }
    bool technologyRefused(int source,int target,int attitude)
    {
        Runtime& s=state();
        if(!s.thresholdsReady[source] || s.membersDepth)
        {
            s.thresholds[source]=INT_MIN;
            for(int p=0;p<MAX_PC_PLAYERS;++p)if(GET_PLAYER((PlayerTypes)p).isAliveAndTeam((TeamTypes)source))
                s.thresholds[source]=std::max(s.thresholds[source],(int)GC.getLeaderHeadInfo(GET_PLAYER((PlayerTypes)p).getPersonalityType()).getTechRefuseAttitudeThreshold());
            s.thresholdsReady[source]=!s.membersDepth;
        }
        bool refused;int created;
        if(s.politics.lookup(source,target,attitude,s.thresholds[source],created,refused))
        {
            DiplomacyCostProfile::Scope hit(DiplomacyCostProfile::TradePolicyHit,source,target);
            hit.work(std::max(0,GC.getGame().getGameTurn()-created));return hit.result(refused)!=0;
        }
        DiplomacyCostProfile::Scope miss(DiplomacyCostProfile::TradePolicyMiss,source,target);
        refused=attitude<=s.thresholds[source];
        s.politics.store(source,target,attitude,s.thresholds[source],GC.getGame().getGameTurn(),refused);
        return miss.result(refused)!=0;
    }
    bool snapshotEpoch(unsigned int& epoch)
    {
        if (!runtime || !runtime->memo.active() || runtime->membersDepth || runtime->databaseDepth) return false;
        epoch = runtime->memo.epoch();
        return true;
    }

    Evaluation::Evaluation():active(indexed()) {if(active)state().memo.begin();}
    Evaluation::~Evaluation(){if(active)state().memo.end();}
    Mutation::Mutation(){state().memo.beginMutation();DiplomacyCostProfile::Scope c(DiplomacyCostProfile::TradeEpochChange,-1);}
    Mutation::~Mutation(){state().memo.endMutation();}
    MemberChange::MemberChange(){membersChanged();++state().membersDepth;state().memo.beginMutation();}
    MemberChange::~MemberChange(){membersChanged();--state().membersDepth;state().memo.endMutation();}
    DatabaseChange::DatabaseChange(){reset();++state().databaseDepth;}
    DatabaseChange::~DatabaseChange(){reset();--state().databaseDepth;}

    Query::Query(int source,int target,int item,int data)
        :m_kind(Denial),m_source(source),m_target(target),m_item(item),m_data(data),m_option(0),m_change(0),
         m_first(NULL),m_second(NULL),m_epoch(0),m_active(false),m_audit(false),
         m_cost(original()?DiplomacyCostProfile::TradeReferenceCheck:DiplomacyCostProfile::TradeDenialQuery,source,target)
    {prepare();}
    Query::Query(Kind kind,int source,int target,const CLinkList<TradeData>* first,const CLinkList<TradeData>* second,int option,int change)
        :m_kind(kind),m_source(source),m_target(target),m_item(0),m_data(0),m_option(option),m_change(change),
         m_first(first),m_second(second),m_epoch(0),m_active(false),m_audit(false),
         m_cost(original()?DiplomacyCostProfile::TradeReferenceCheck:(kind==DealValue?DiplomacyCostProfile::TradeValueQuery:DiplomacyCostProfile::TradeOfferQuery),source,target)
    {prepare();}
    void Query::prepare()
    {
        if(!indexed())return;
        m_active=runtime && runtime->memo.active();
#ifdef C2C_VERIFY_TRADE_CACHE
        const char* audit=getenv("C2C_TRADE_CACHE_VERIFY");m_audit=!audit || atoi(audit)!=0;
#endif
        if(!m_active && !m_audit)return;
        m_key.reserve(16);m_key.push_back(m_kind);m_key.push_back(m_source);m_key.push_back(m_target);
        m_key.push_back(m_option);m_key.push_back(m_change);
        bool safe;
        if(m_kind==Denial){safe=supported(m_item);m_key.push_back(m_item);m_key.push_back(m_data);}
        else safe=appendList(m_key,m_first)&&appendList(m_key,m_second);
        if(!safe){m_active=m_audit=false;return;}
        m_epoch=state().memo.epoch();
    }
    bool Query::lookup(int& value)
    {
        if(!m_active || !state().memo.lookup(m_key,value))return false;
        {DiplomacyCostProfile::Scope hit(DiplomacyCostProfile::TradeMemoHit,m_source,m_target);hit.result(value);}
        m_cost.result(value);m_cost.finish();verify(value);return true;
    }
    int Query::result(int value)
    {
        if(m_active)
        {
            DiplomacyCostProfile::Scope miss(DiplomacyCostProfile::TradeMemoMiss,m_source,m_target);
            state().memo.store(m_key,value,m_epoch);
        }
        m_cost.result(value);m_cost.finish();verify(value);return value;
    }
    void Query::verify(int value)
    {
        if(!m_audit)return;
        DiplomacyCostProfile::Scope check(DiplomacyCostProfile::TradeReferenceCheck,m_source,m_target);
        Reference reference;
        const unsigned int rng=GC.getGame().getSorenRand().getSeed(),mapRng=GC.getGame().getMapRand().getSeed();
        int expected;
        if(m_kind==Denial){TradeData item;setTradeItem(&item,(TradeableItems)m_item,m_data);expected=GET_PLAYER((PlayerTypes)m_source).getTradeDenial((PlayerTypes)m_target,item);}
        else if(m_kind==DealValue)expected=GET_PLAYER((PlayerTypes)m_source).AI_dealVal((PlayerTypes)m_target,m_first,m_option!=0,m_change);
        else expected=GET_PLAYER((PlayerTypes)m_source).AI_considerOffer((PlayerTypes)m_target,m_first,m_second,m_change);
        const bool changed=rng!=GC.getGame().getSorenRand().getSeed()||mapRng!=GC.getGame().getMapRand().getSeed();
        check.result(expected);
        if(value!=expected||changed){check.mismatch();error(m_kind,m_source,m_target,value,expected,changed);}
    }
}
