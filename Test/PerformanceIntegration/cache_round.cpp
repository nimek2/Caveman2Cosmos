// Appended to the scheduler translation unit by review.py. Use the same
// discovery lists as AI_noteTechChange and the same plots as roundWork.
void checkCaches(int turn, bool cities, bool empire, bool units, bool map, bool changing)
{
    using namespace local::catalogue;
    namespace index = local::catalogue::RuleIndex;
    namespace plots = mapwork::TurnIndexes;
    static std::vector<int> reference[120];
    if (GC.buildings.empty()) {
        initialize(false);
        GC.plots=mapwork::N;
        // Discovery 4 is the neutral discovery in the scheduler scenarios.
        for (auto rows : {&GC.units,&GC.buildings,&GC.misc})
            for (auto& item : *rows) if (item.tech==4) item.tech=-1;
    }
    if (!turn) {
        for (int i=0; i<MAX_TEAMS; ++i) {
            index::resetTeam(i);
            teams[i].id=i;
            teams[i].known.assign(GC.techs,false);
            teams[i].obsolete.assign(GC.getNumBuildingInfos(),false);
        }
        if (changing) mapwork::setup(0);
    }
    if (changing) {
        local::AdaptiveCities::option.beginRound(cities);
        if (turn%17==0 || plots::mapEnabled!=map) plots::dropMap();
        plots::mapEnabled=map;
        plots::units=units;
    }
    assert(local::AdaptiveCities::option.enabled==cities && plots::mapEnabled==map && plots::units==units);
    EmpireAI::enabled=empire;
    const int owner=turn%MAX_TEAMS, tech=(turn/3)%GC.techs;
    CvTeam& team=teams[owner];
    if (turn==61) {
        // Reuse a team slot without changing the option generation.
        index::resetTeam(owner);
        team.known.assign(GC.techs,false);
        team.obsolete.assign(GC.getNumBuildingInfos(),false);
    }
    team.known[tech]=!team.known[tech];
    index::techChanged(owner,tech);
    const int obsolete=(turn*7)%33;
    team.obsolete[obsolete]=!team.obsolete[obsolete];
    index::obsoleteChanged(owner,obsolete);

    // Only a real unlock available to the city may wake deferred production.
    local::CvCityAI probe;
    local::AdaptiveCities::TechUnlocks unlocks(tech);
    probe.m_reviews.production.last=local::GC.turn;
    probe.size=4;
    probe.AI_noteTechChange(unlocks,false);
    assert(probe.m_reviews.production.last==local::GC.turn);
    probe.size=5;
    probe.AI_noteTechChange(unlocks,false);
    assert(probe.m_reviews.production.last==(cities && tech!=4 ? -1 : local::GC.turn));

    // Change the same deposit several times. A shared plot index must never
    // bypass the observing team's tech or leak the previous owner's deposits.
    auto& tile=mapwork::tiles[63+(turn/8)%4];
    const int oldOwner=tile.owner, oldResource=tile.resource;
    tile.owner=owner;
    plots::ownership(tile,oldOwner);
    tile.resource=turn%4==3 ? -1 : 1+turn%2;
    plots::bonus(tile,oldResource);
    const int type=1+turn%2;
    std::vector<int> trace;
    int count=TurnIndexes::knownDeposits(team,type,owner,plots::TECH_ONLY,&trace);
    assert(count==(int)trace.size());
    if (!team.known[type]) assert(!count);
    // Restore the control world before the map scan so the original
    // visit counters stay comparable even when this probe is compiled in.
    const int temporary=tile.resource;
    tile.resource=oldResource;
    plots::bonus(tile,temporary);
    tile.owner=oldOwner;
    plots::ownership(tile,owner);
    trace.push_back(-1);

    // Compare the ordered shortlist, property valuation and unit choices with
    // the all-off pass. Keep the final legality checks in both paths.
    const int state=turn+count;
    const CvCity town={state};
    const CvProperties prop={state%32};
    scale=1+turn%7;
    war=turn%5==0;
    const int focus=turn%4-1;
    index::Buildings options(owner,GC.getNumBuildingInfos(),focus);
    for (int i=options.next(0); i<GC.getNumBuildingInfos(); i=options.next(i+1)) {
        const auto& b=GC.buildings[i];
        if (!index::localRequirements(town,i)) continue;
        if (team.obsolete[i] || !team.isHasTech(b.tech)
            || (b.special>=0 && !team.isHasTech(GC.special[b.special].tech))) continue;
        if (std::any_of(b.extra.begin(),b.extra.end(),[&](int t){return !team.isHasTech(t);})) continue;
        if (focus>=0 && i%13 && i%17 && (!(i%3) || focus>=2)) continue;
        if (town.hasBuilding(i) || town.getPopulation()<std::max(i%7,1+state%3+i%4)
            || !town.hasBonus(i%5) || !prop.valid(i)) continue;
        if (std::any_of(b.requiredBonuses.begin(), b.requiredBonuses.end(),
            [&](int bonus){ return !town.hasBonus(bonus); })) continue;
        trace.push_back(i);
        trace.push_back(index::defense(i));
        trace.push_back(prop.score(i%4,i%11-5));
        int yield=0;
        if (cities) yield=index::specialistYield(i,turn%3,state);
        else for (int s=5;s>=0;--s) yield+=b.getSpecialistYieldChange(s,turn%3)*state/5;
        trace.push_back(yield);
    }
    trace.push_back(-2);
    const int ai=turn%7;
    index::Scan roles(units ? &index::role(ai,ai%3) : NULL,GC.getNumUnitInfos(),true);
    for (int i=roles.next();i>=0;i=roles.next()) {
        const auto& u=GC.units[i];
        if ((ai==UNITAI_ICBM || u.getDomainType()==ai%3) && !u.getNotUnitAIType(ai)
            && (ai==UNITAI_SETTLE || !u.isFound()) && team.isHasTech(u.tech)) {
            // Reference legality is applied even when the index is disabled.
            if (ai!=UNITAI_ICBM && ai!=UNITAI_MISSIONARY && !u.getUnitAIType(ai)) continue;
            if (ai==UNITAI_SETTLE && !u.isFound()) continue;
            trace.push_back(i);
        }
    }
    const int key=turn%11;
    auto buildings=index::candidates(cities,index::BUILDING_UNITS,key,GC.getNumUnitInfos());
    for(int i=buildings.next();i>=0;i=buildings.next())
        if(algo::any_of_equal(GC.units[i].req,key))trace.push_back(i);
    auto planes=index::candidates(empire,index::AIR_POWER,0,GC.getNumUnitInfos());
    for(int i=planes.next();i>=0;i=planes.next())
        if(GC.units[i].getDomainType()==DOMAIN_AIR && GC.units[i].getAirCombat()>0)trace.push_back(i);
    auto spread=index::candidates(cities||units,index::RELIGION_UNITS,key,GC.getNumUnitInfos());
    for(int i=spread.next();i>=0;i=spread.next()){
        if(GC.units[i].getReligionSpreads(key)>0)trace.push_back(i);
    }
    if (!changing && !cities && !empire && !units && !map) reference[turn]=trace;
    else assert(trace==reference[turn]);
    if (changing) mapwork::roundWork(turn);
}
