// Included by CvGame.cpp after the existing barbarian eligibility helpers.
// Capture live eligibility on main; placement/selection/RNG run in the packet.
void FaunaMultitask::captureClassicBarbarianInputs(FaunaKernel::Packet& packet)
{
    CvGame& game=GC.getGame();
    if(game.isOption(GAMEOPTION_BARBARIAN_NONE))return;
    const CvHandicapInfo& handicap=GC.getHandicapInfo(game.getHandicapType());
    const int civCities=game.getNumCivCities();
    const int speed=GC.getGameSpeedInfo(game.getGameSpeedType()).getSpeedPercent();
    const bool world=game.isOption(GAMEOPTION_BARBARIAN_WORLD);
    const int threshold=handicap.getUnownedTilesPerBarbarianCity();
    for(int variant=0;variant<2;++variant)
    {
        if(game.getMaxCityElimination()>0 || threshold<=0 || civCities<1)continue;
        if(variant && (!game.isOption(GAMEOPTION_BARBARIAN_NEANDERTHAL_CITIES) || (int)game.getCurrentEra()>0))continue;
        if(!variant && GC.getEraInfo(game.getCurrentEra()).isNoBarbCities())continue;
        if(!world && game.getElapsedGameTurns()<handicap.getBarbarianCityCreationTurnsElapsed()*speed/100)continue;
        const PlayerTypes owner=variant?NEANDERTHAL_PLAYER:BARBARIAN_PLAYER;
        const int cities=GET_PLAYER(owner).getNumCities();
        const int maximum=civCities/2+(game.countCivPlayersAlive()+GC.getWorldInfo(GC.getMap().getWorldSize()).getDefaultPlayers())/2;
        if(world ? maximum+4<cities*2 : maximum<cities*7)continue;
        FaunaKernel::SpawnRequest request;request.owner=owner;request.city=true;request.count=1;
        request.minDistance=std::max(2,GC.getMIN_BARBARIAN_CITY_STARTING_DISTANCE());
        request.rollBound=std::max(1,speed*10);
        if(cities>=civCities/3)request.rollBound*=4;
        else if(cities>=civCities/4)request.rollBound*=3;
        else if(cities>=civCities/5)request.rollBound*=2;
        else if(cities>=civCities/6)request.rollBound=request.rollBound*3/2;
        request.rollLimit=10*handicap.getBarbarianCityCreationProb();
        for(unsigned at=0;at<packet.plots.size();++at)
        {
            const FaunaKernel::Plot& plot=packet.plots[at];
            if(plot.water || plot.owner>=0 || plot.cityOwner>=0 || plot.impassable || plot.visible)continue;
            CvArea* area=GC.getMap().plotByIndex(at)->area();
            const int unowned=area->getNumUnownedTiles()*(area->getNumCities()==area->getCitiesPerPlayer(owner)?3:1);
            if(area->getCitiesPerPlayer(owner)>=unowned/std::max(1,threshold))continue;
            request.plots.push_back(at);
        }
        if(!request.plots.empty())packet.classicRequests.push_back(request);
    }
    if(GC.getEraInfo(game.getCurrentEra()).isNoBarbUnits())return;
    std::vector<FaunaKernel::SpawnUnit> naval;
    bool navalLoaded=false;
    foreach_(CvArea* area,GC.getMap().areas())
    {
        const int needed=getNeededBarbsInArea(&game,area);
        if(needed>0)
        {
            if(!navalLoaded)
            {
                for(int type=0;type<GC.getNumUnitInfos();++type)
                {
                    const CvUnitInfo& info=GC.getUnitInfo((UnitTypes)type);
                    if(isValidBarbarianSpawnUnit(area,info,(UnitTypes)type))
                        naval.push_back(FaunaKernel::SpawnUnit(type,500+(info.getUnitAIType(UNITAI_ATTACK_SEA)?200:0),info.getCargoSpace()));
                }
                navalLoaded=true;
            }
            FaunaKernel::SpawnRequest request;request.owner=BARBARIAN_PLAYER;request.count=needed;
            request.role=UNITAI_ATTACK_SEA;request.minDistance=GC.getMIN_BARBARIAN_STARTING_DISTANCE();request.units=naval;
            for(unsigned at=0;at<packet.plots.size();++at)
            {
                const FaunaKernel::Plot& plot=packet.plots[at];
                if(plot.area==area->getID() && !plot.impassable && !plot.visible && plot.adjacentLand)request.plots.push_back(at);
            }
            if(!request.plots.empty() && !request.units.empty())packet.classicRequests.push_back(request);
        }
    }
    if(game.isOption(GAMEOPTION_BARBARIAN_CIV))
        foreach_(CvCity* city,GET_PLAYER(BARBARIAN_PLAYER).cities())
        {
            CvArea* area=city->area();
            if(area->getNumCities()<=area->getCitiesPerPlayer(BARBARIAN_PLAYER) || city->getOriginalOwner()!=BARBARIAN_PLAYER ||
                city->getNumWorkers()>0 || city->AI_getWorkersNeeded()<=0)continue;
            if(city->getPopulation()<=1 && game.getGameTurn()-city->getGameTurnAcquired()<=
                10*GC.getGameSpeedInfo(game.getGameSpeedType()).getHammerCostPercent()/100)continue;
            FaunaKernel::SpawnRequest request;request.owner=BARBARIAN_PLAYER;request.count=1;
            request.role=UNITAI_WORKER;request.minDistance=-1;request.rollBound=100;request.rollLimit=7*city->getPopulation();
            request.plots.push_back(GC.getMap().plotNum(city->getX(),city->getY()));
            for(int type=0;type<GC.getNumUnitInfos();++type)
            {
                const CvUnitInfo& info=GC.getUnitInfo((UnitTypes)type);
                if(info.getUnitAIType(UNITAI_WORKER) && city->canTrain((UnitTypes)type))
                    request.units.push_back(FaunaKernel::SpawnUnit(type,500,0));
            }
            if(!request.units.empty())packet.classicRequests.push_back(request);
        }
}
