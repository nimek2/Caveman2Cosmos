// Snapshot technology prerequisites only. Local resources, limits, costs
// and canConstruct side effects remain on the simulation thread.
namespace Multitask
{
    struct Construction : Batch
    {
        typedef std::vector<BuildingTypes> List;
        struct Rule { BuildingTypes building; size_t end; };
        struct Row
        {
            TrainableUnitIndex::Snapshot version;
            std::vector<unsigned char> known;
            List allowed[2];
        } rows[MAX_PC_TEAMS];
        std::vector<Rule> rules[2];
        std::vector<int> required, jobs;
        bool pending;

        void clear()
        {
            pending=false;
            rules[0].clear(); rules[1].clear(); required.clear();
            for (int i=0;i<MAX_PC_TEAMS;++i) rows[i]=Row();
        }

        void capture(int n,const List& ids)
        {
            for (size_t i=0;i<ids.size();++i)
            {
                const CvBuildingInfo& info=GC.getBuildingInfo(ids[i]);
                const int first=info.getPrereqAndTech();
                if (first!=NO_TECH) required.push_back(first);
                foreach_(const TechTypes tech,info.getPrereqAndTechs())
                    if (tech!=NO_TECH) required.push_back(tech);
                Rule rule={ids[i],required.size()};
                rules[n].push_back(rule);
            }
        }

        void run(int index,int)
        {
            Row& row=rows[jobs[index]];
            size_t begin=0;
            for (int n=0;n<2;++n)
            {
                List& result=row.allowed[n];
                result.clear();
                for (size_t i=0;i<rules[n].size();++i)
                {
                    const Rule& rule=rules[n][i];
                    size_t k=begin;
                    while (k<rule.end && (size_t)required[k]<row.known.size() && row.known[required[k]]) ++k;
                    if (k==rule.end) result.push_back(rule.building);
                    begin=rule.end;
                }
            }
        }

        void finish()
        {
            if (!pending) return;
            MT_SCOPE(buildingWait);
            pending=false;
            if (!pool.join()) clear();
        }

        void prepare()
        {
            if (!fluidStage(4)) return;
            MT_SCOPE(buildingPrep);
            jobs.clear();
            if (rules[0].empty() && rules[1].empty())
            {
                capture(0,GC.getAIConstructionBuildings());
                capture(1,GC.getAIIndirectBuildings());
            }
            for (int i=0;i<MAX_PC_TEAMS;++i)
            {
                TeamTypes team=(TeamTypes)i;
                if (!GET_TEAM(team).isAlive()) continue;
                const TrainableUnitIndex::Snapshot current=TrainableUnitIndex::candidates(team);
                Row& row=rows[i];
                const bool reuse=current.units==row.version.units;
                row.version=current;
                if (reuse || !current.current(team)) continue;
                // DLL allocation can call the executable. Reserve both lists
                // here so that run() only writes to preallocated storage.
                for (int n=0;n<2;++n) row.allowed[n].reserve(rules[n].size());
                row.known.resize(GC.getNumTechInfos());
                for (int j=0;j<(int)row.known.size();++j)
                    row.known[j]=GET_TEAM(team).isHasTech((TechTypes)j);
                jobs.push_back(i);
            }
            if (jobs.empty()) return;
            MT_ADD(techRows,jobs.size());
            MT_ADD(techRules,jobs.size()*(rules[0].size()+rules[1].size()));
            MT_ADD(techReads,jobs.size()*GC.getNumTechInfos());
            pending=pool.submit(*this,(int)jobs.size());
            if (!pending) clear();
        }
    };
    static Construction construction;

    const std::vector<BuildingTypes>* availableBuildings(TeamTypes team,const std::vector<BuildingTypes>* source)
    {
        if (team<0 || team>=MAX_PC_TEAMS || !fluidStage(4) || current!=ECONOMY || construction.pending) return source;
        const int n=source==&GC.getAIConstructionBuildings()?0:source==&GC.getAIIndirectBuildings()?1:-1;
        if (n<0) return source;
        Construction::Row& row=construction.rows[team];
        if (!row.version.current(team))
        {
            const TrainableUnitIndex::Snapshot latest=TrainableUnitIndex::candidates(team);
            if (!latest.current(team) || latest.units!=row.version.units) return source;
            row.version=latest;
        }
        return &row.allowed[n];
    }
}
