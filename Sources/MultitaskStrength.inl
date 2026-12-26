namespace Multitask
{
    // A team's immutable technology row survives unrelated technology changes.
    // Only scores and role flags are speculative. The first trainable unit in
    // descending score order is the same maximum as the native full scan.
    struct StrengthBatch : Batch
    {
        struct Score
        {
            int value;
            bool attack, guard;
        };
        typedef std::pair<int, int> Candidate;
        struct Row
        {
            TrainableUnitIndex::Snapshot eligible;
            std::vector<Candidate> best[2];
            int normalization;
            Row() : normalization(0) {}
        } rows[MAX_TEAMS];
        std::vector<Score> scores;
        std::vector<int> jobs;
        int normalization;

        void clear()
        {
            for (int i = 0; i < MAX_TEAMS; ++i) rows[i] = Row();
            scores.clear();
            jobs.clear();
        }

        void run(int n, int)
        {
            Row& row = rows[jobs[n]];
            const std::vector<UnitTypes>& units = *row.eligible.units;
            for (size_t i = 0; i < units.size(); ++i)
            {
                const int unit = units[i];
                const Score& s = scores[unit];
                if (s.value <= 0) continue;
                if (s.attack) row.best[0].push_back(Candidate(-s.value, unit));
                if (s.guard) row.best[1].push_back(Candidate(-s.value, unit));
            }
            for (int role = 0; role < 2; ++role)
                std::sort(row.best[role].begin(), row.best[role].end());
            row.normalization = normalization;
        }

        void prepare()
        {
            if (level < 2) return;
            Measure timer(PREPARE_STRENGTH);
            jobs.clear();
            normalization = GC.getGame().getBestLandUnitCombat();
            for (int i = 0; i < MAX_PC_TEAMS; ++i)
            {
                const TeamTypes team = (TeamTypes)i;
                if (!GET_TEAM(team).isAlive()) continue;
                const TrainableUnitIndex::Snapshot available = TrainableUnitIndex::candidates(team);
                if (!available.current(team)) continue;
                Row& row = rows[i];
                if (level >= 3 && row.eligible.units == available.units && row.normalization == normalization)
                {
                    row.eligible = available;
                    continue;
                }
                row.eligible = available;
                row.normalization = 0;
                for (int role = 0; role < 2; ++role)
                {
                    row.best[role].clear();
                    row.best[role].reserve(available.units->size());
                }
                jobs.push_back(i);
                count(RANKED, (int)available.units->size());
            }
            if (jobs.empty()) return;
            scores.resize(GC.getNumUnitInfos());
            for (int i = 0; i < (int)scores.size(); ++i)
            {
                const CvUnitInfo& info = GC.getUnitInfo((UnitTypes)i);
                scores[i].attack = info.getUnitAIType(UNITAI_ATTACK);
                scores[i].guard = info.getUnitAIType(UNITAI_CITY_DEFENSE);
                scores[i].value = GC.getGame().AI_combatValue((UnitTypes)i);
            }
            count(TEAM_JOBS, (int)jobs.size());
            if (!pool.submit(*this, (int)jobs.size()) || !pool.join()) clear();
        }
    };
    static StrengthBatch strength;

    int typical(const CvPlayer& player, UnitAITypes role)
    {
        if (level < 2 || !enabled() || (role != UNITAI_ATTACK && role != UNITAI_CITY_DEFENSE))
            return -1;
        const TeamTypes team = player.getTeam();
        if (team < 0 || team >= MAX_PC_TEAMS) return -1;
        StrengthBatch::Row& row = strength.rows[team];
        if (row.normalization != GC.getGame().getBestLandUnitCombat()) return -1;
        if (!row.eligible.current(team))
        {
            // The index advances a global epoch even for another team's tech.
            // Its immutable row identity tells us whether ours really changed.
            const TrainableUnitIndex::Snapshot latest = TrainableUnitIndex::candidates(team);
            if (!latest.current(team) || latest.units != row.eligible.units) return -1;
            row.eligible = latest;
        }
        const std::vector<StrengthBatch::Candidate>& units = row.best[role != UNITAI_ATTACK];
        for (size_t i = 0; i < units.size(); ++i)
        {
            count(STRENGTH_VISITS);
            count(TRAIN_CHECKS);
            const bool ok = player.canTrain((UnitTypes)units[i].second);
            if (!row.eligible.current(team)) return -1;
            if (ok) return -units[i].first;
        }
        return 0;
    }
}
