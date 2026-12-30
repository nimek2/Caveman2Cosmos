#ifdef C2C_PERFORMANCE_PORT_TEST
namespace MarchSight { void report(const char*, int); }
#endif
#include "CvDiploParameters.h"
// Included by CvGame.cpp. Keep bookkeeping outside the exported classes.
namespace Multitask
{
    static int ready[MAX_PLAYERS];
    static int level;
    static bool armed;
    static Phase current;
    static unsigned counts[METRICS];
    static __int64 ticks[CLOCKS];
    static const char* logPath;
    bool enabled() { return level && GC.getGame().getCurrentMap() == MAP_EARTH; }
    Phase phase() { return current; }
#ifdef C2C_PERFORMANCE_PORT_TEST
    void count(int metric, int amount) { if (logPath) counts[metric] += amount; }
#endif

    static __int64 now()
    {
        LARGE_INTEGER time;
        QueryPerformanceCounter(&time);
        return time.QuadPart;
    }

#ifdef C2C_PERFORMANCE_PORT_TEST
    static Counter* counters;
    Counter::Counter(const char* label) : name(label), calls(0), ticks(0), next(counters) { counters = this; }
    Scope::Scope(Counter& entry) : counter(entry), start(logPath ? now() : 0) {}
    Scope::~Scope()
    {
        if (start) { counter.ticks += now()-start; ++counter.calls; }
    }
    // Cumulative counters. Taking a difference at activation and at the
    // actual UI boundary also accounts for time outside AI_unitUpdate.
    static void checkpoint(int player, int urgent)
    {
        if (!logPath || !getenv("C2C_MT_HANDOFF")) return;
        const __int64 stamp=now();
        FILE* f=fopen((std::string(logPath)+".ledger").c_str(),"a");
        if (!f) return;
        fprintf(f,"%d %d %d %I64d paths:%u:%I64d moving:%u:%I64d",
            GC.getGame().getGameTurn(),player,urgent,stamp,counts[PATHS],ticks[SEARCH],
            counts[UNIT_MOVES],ticks[MOVEMENT]);
        for (Counter* p=counters;p;p=p->next)
            if (p->calls) fprintf(f," %s:%I64d:%I64d",p->name,p->calls,p->ticks);
        fprintf(f,"\n");
        fclose(f);
    }
    static void writeCounters(int turn)
    {
        FILE* f = fopen((std::string(logPath)+".detail").c_str(),"a");
        LARGE_INTEGER hz;
        QueryPerformanceFrequency(&hz);
        for (Counter* p = counters; p; p = p->next)
        {
            if (f && p->calls) fprintf(f,"%d\t%s\t%I64d\t%.5f\n",turn,p->name,p->calls,p->ticks*1000.0/hz.QuadPart);
            p->ticks = p->calls = 0;
        }
        if (f) fclose(f);
    }
    Measure::Measure(Clock id) : clock(id), start(logPath ? now() : 0) {}
    Measure::~Measure() { if (start) ticks[clock] += now() - start; }
#endif
    bool atLeast(int stage) { return level >= stage && enabled(); }
    bool fluidStage(int step)
    {
        // Keep the Fluid-off simulation path. Only worker log batching is presentation-specific.
        if (step != 5 || !atLeast(9) || !WorldTurn::continuous() || !WorldTurn::enabled()) return false;
#ifdef C2C_PERFORMANCE_PORT_TEST
        static const char* test=getenv("C2C_MT_FLUID_STEP");
        if (test && *test) return step<=atoi(test);
#endif
        return true;
    }
}
#include "MultitaskPool.inl"
#include "MultitaskStrength.inl"
#include "MultitaskTrade.inl"
#include "MultitaskPlan.inl"
#include "MultitaskMotion.inl"
#include "MultitaskConstruction.inl"
#include "MultitaskCulture.inl"
namespace Multitask
{
    // Production is paid at the end of the outgoing human turn. Only
    // the corresponding city tick after incrementGameTurn may consume it.
    // The stock city ID includes its generation. Never tag a replacement
    // city that happens to have the same location or a different owner.
    static int productionOwner=-1, productionTurn=-1;
    static std::set<int> produced;
    static bool incomePaid = false;

    bool takeIncome(int owner)
    {
        if (!incomePaid || owner != productionOwner || productionTurn != GC.getGame().getGameTurn()
            || GC.getGame().getCurrentMap() != MAP_EARTH) return false;
        incomePaid = false;
        MT_ADD(settledIncome,1);
        return true;
    }

    // A review is valid for just the incoming economic phase. Keep IDs
    // only, as ending a trade can also remove other deals.
    static int reviewTurn = -1;
    static std::set<int> reviewed;
    static std::bitset<MAX_PLAYERS> notified;
    bool reviewedDeal(int id) { return reviewTurn == GC.getGame().getGameTurn() && reviewed.count(id); }
    bool cancellationSent(int ai)
    {
        return reviewTurn == GC.getGame().getGameTurn() && notified.test(ai)
            && productionOwner == GC.getGame().getActivePlayer();
    }

    static bool simpleTerms(const CLinkList<TradeData>* terms, bool peace)
    {
        for (CLLNode<TradeData>* p = terms->head(); p; p = terms->next(p))
        {
            const TradeableItems item = p->m_data.m_eItemType;
            if (peace ? item != TRADE_PEACE_TREATY : item != TRADE_RESOURCES && item != TRADE_GOLD_PER_TURN)
                return false;
        }
        return true;
    }

    static void reviewHumanDeals(CvPlayer& player)
    {
        MT_SCOPE(earlyDealReview);
        CvGame& game = GC.getGame();
        const PlayerTypes human = player.getID();
        reviewTurn = game.getGameTurn() + 1;
        reviewed.clear();
        notified.reset();
        // The AI pair index lives only inside an AI_doDiplo evaluation.
        // Filter once for the human instead of rebuilding it per partner.
        std::vector<int> ids;
        foreach_(const CvDeal& deal, game.deals())
        {
            MT_ADD(earlyDealVisits,1);
            if (deal.getFirstPlayer() == human || deal.getSecondPlayer() == human)
                ids.push_back(deal.getID());
        }
        MT_ADD(earlyHumanDeals,ids.size());
        for (size_t i = 0; i < ids.size(); ++i)
        {
            CvDeal* deal = game.getDeal(ids[i]);
            if (!deal) continue;
            const bool first = deal->getFirstPlayer() == human;
            const PlayerTypes other = first ? deal->getSecondPlayer() : deal->getFirstPlayer();
            CvPlayerAI& ai = GET_PLAYER(other);
            if (ai.isHumanPlayer() || !ai.canContact(human) || ai.getTeam() == player.getTeam()) continue;
            const bool peace = deal->isPeaceDeal();
            if (!simpleTerms(deal->getFirstTrades(),peace) || !simpleTerms(deal->getSecondTrades(),peace)) continue;
            // Fluid presents the incoming round while the engine is still
            // on the old turn. Announce a pure treaty due on activation,
            // but leave forced peace intact throughout the remaining moves.
            const bool dueOnActivation = peace && deal->turnsToCancel() == 1;
            if (peace)
            {
                if (!dueOnActivation && !deal->isCancelable(NO_PLAYER)) continue;
            }
            else
            {
                EmpireAI::Plan* plan = EmpireAI::plan(ai);
                if (plan && !plan->reviewTrade(reviewTurn,GET_TEAM(ai.getTeam()).isAtWar(true),ai.AI_isFinancialTrouble())) continue;
                if (reviewTurn - deal->getInitialGameTurn() < getTreatyLength()*2 || !deal->isCancelable(other)) continue;
                MT_ADD(earlyDealValuations,1);
                reviewed.insert(ids[i]);
                if (ai.AI_considerOffer(human, first ? deal->getFirstTrades() : deal->getSecondTrades(),
                                              first ? deal->getSecondTrades() : deal->getFirstTrades(), -1)) continue;
                deal = game.getDeal(ids[i]);
                if (!deal) continue;
            }
            const bool notify = !ai.isDoNotBotherStatus(human) && (peace || ai.AI_isWillingToTalk(human));
            if (!peace)
            {
                // Copy terms from the recipient's perspective before kill()
                // invalidates the deal. Use the same contact as AI_doDiplo.
                std::auto_ptr<CvDiploParameters> contact;
                if (notify)
                {
                    contact.reset(new CvDiploParameters(other));
                    contact->setDiploComment((DiploCommentTypes)GC.getInfoTypeForString("AI_DIPLOCOMMENT_CANCEL_DEAL"));
                    contact->setAIContact(true);
                    contact->setOurOfferList(*(first ? deal->getFirstTrades() : deal->getSecondTrades()));
                    contact->setTheirOfferList(*(first ? deal->getSecondTrades() : deal->getFirstTrades()));
                }
                deal->kill();
                if (!notify || game.getDeal(ids[i])) continue;
                notified.set(other);
                if (!WorldTurn::bufferDiplomacy(contact.get(),human))
                    gDLL->beginDiplomacy(contact.release(),human);
                else contact.release();
            }
            else
            {
                CvWStringBuffer body;
                if (notify) GAMETEXT.getDealString(body,*deal,human);
                if (!dueOnActivation)
                {
                    deal->verify();
                    if (game.getDeal(ids[i])) continue;
                }
                if (!notify) continue;
                CvPopupInfo* popup = new CvPopupInfo(BUTTONPOPUP_TEXT);
                CvWString text = worldTurnText(dueOnActivation ? "TXT_KEY_FLUID_TREATY_DUE" : "TXT_KEY_POPUP_DEAL_CANCEL");
                text += L"\n";
                text += body.getCString();
                popup->setText(text);
                player.addPopup(popup);
            }
            MT_ADD(earlyDealNotices,1);
        }
    }

    int settleHumanCities(int owner)
    {
        if (!planningRequested || owner!=GC.getGame().getActivePlayer()
            || GC.getGame().getCurrentMap()!=MAP_EARTH) return -1;
        const int next=GC.getGame().getGameTurn()+1;
        if (productionOwner==owner && productionTurn==next) return -1;
        productionTurn=next;
        productionOwner=owner;
        produced.clear();
        CvPlayer& player=GET_PLAYER((PlayerTypes)owner);
        int choice=-1;
        std::vector<int> cities;
        // Freeze this round's income before a new build or a slider edit
        // can change it. Use the normal tech, overflow and strike paths.
        {
            MT_SCOPE(earlyIncome);
            incomePaid = true;
            player.settleTurnIncome();
        }
        reviewHumanDeals(player);
        MT_SCOPE(earlyProduction);
        foreach_(const CvCity* city,player.cities()) cities.push_back(city->getID());
        for (size_t i=0;i<cities.size();++i)
        {
            CvCity* city=player.getCity(cities[i]);
            if (!city || city->getOwner()!=owner) continue;
            const bool hadOrder=city->isProduction();
            city->doEndRoundProduction();
            city=player.getCity(cities[i]);
            if (choice<0 && hadOrder && city && !city->isProduction() && !city->isProductionAutomated()
                && !city->isDisorder()) choice=cities[i];
            produced.insert(cities[i]);
            MT_ADD(earlyCities,1);
        }
        return choice;
    }

#ifdef C2C_PERFORMANCE_PORT_TEST
    int unpaidCityTicks() { return (int)produced.size(); }
#endif

    bool takeProduction(const CvCity& city)
    {
        if (productionOwner!=city.getOwner() || productionTurn!=GC.getGame().getGameTurn()
            || GC.getGame().getCurrentMap()!=MAP_EARTH || !produced.erase(city.getID())) return false;
        MT_ADD(settledCities,1);
        return true;
    }

    static void reset()
    {
        reviewTurn=-1;
        productionOwner=productionTurn=-1;
        incomePaid=false;
        produced.clear();
        stopPlanning();
        pool.shutdown();
        pressurePending=false;
        motion.reset();
        culture.ready = false;
        grid.links.clear();
        dynamicOrder = 0;
        loadedOrder = false;
        clearUnits();
        clearAuto();
        planningRequested=false;
        attempted=yieldRequested=false;
        suspended.reset();
        planningRound = priorityRound = -1;
        fronts.blocks.clear();
        strength.clear();
        construction.clear();
        level = 0;
        current = IDLE;
        armed = false;
        std::fill(ready, ready + MAX_PLAYERS, 0);
        std::fill(counts, counts + METRICS, 0);
        std::fill(ticks, ticks + CLOCKS, 0);
#ifdef C2C_PERFORMANCE_PORT_TEST
        logPath = getenv("C2C_MT_LOG");
#endif
    }

    static void report(int turn)
    {
        if (!logPath) return;
#ifdef C2C_PERFORMANCE_PORT_TEST
        MarchSight::report(logPath,turn);
        writeCounters(turn);
#endif
        count(WORKER_TASKS, pool.completed(false));
        count(OWNER_TASKS, pool.completed(true));
        FILE* f = fopen(logPath, "a");
        if (f)
        {
            LARGE_INTEGER hz;
            QueryPerformanceFrequency(&hz);
            fprintf(f, "%d\t%d", turn, level);
            for (int i = 0; i < METRICS; ++i) fprintf(f, "\t%u", counts[i]);
            for (int i = 0; i < CLOCKS; ++i) fprintf(f, "\t%.4f", ticks[i]*1000.0/hz.QuadPart);
            fprintf(f, "\n");
            fclose(f);
        }
        std::fill(counts, counts + METRICS, 0);
        std::fill(ticks, ticks + CLOCKS, 0);
    }

    static void arm(const CvGame& game, bool allowed)
    {
        std::fill(ready, ready + MAX_PLAYERS, 0);
        level = 0;
        if (allowed && game.getCurrentMap() == MAP_EARTH && game.getElapsedGameTurns() > 0
            && getBugOptionBOOL("MainInterface__Multitask", true))
        {
            level = 9;
#ifdef C2C_PERFORMANCE_PORT_TEST
            const char* stage = getenv("C2C_MT_STAGE");
            if (stage && *stage)
            {
                // Optional per-round sequence for in-engine stage measurements.
                static int first = GC.getGame().getGameTurn();
                const int k = std::max(0, GC.getGame().getGameTurn() - first);
                const char code = stage[std::min(k, (int)strlen(stage)-1)];
                if (code >= '0' && code <= '9') level = code - '0';
            }
#endif
        }
        clearUnits();
        clearAuto();
        planningRequested=false;
        attempted=yieldRequested=false;
        suspended.reset();
        planningRound = priorityRound = -1;
        loadedOrder = false;
        armed = level > 0;
        dynamicOrder = level >= 8 && game.getActivePlayer() >= 0 && game.getActivePlayer() < MAX_PC_PLAYERS;
        // Preserve the human boundary even in scenarios with a nonzero human slot.
        for (int i = 0; dynamicOrder && i < game.getActivePlayer(); ++i)
            if (GET_PLAYER((PlayerTypes)i).isAlive()) dynamicOrder = 0;
    }

    void forget(int id)
    {
        ready[id]=0;
        if (id==unitOwner) clearUnits();
        if (id>=0 && id<MAX_PLAYERS) suspended.reset(id);
    }
    bool consume(int id)
    {
        if (!ready[id]) return false;
        count(ACTIVATIONS);
        forget(id);
        return !loadedOrder && id<MAX_PC_PLAYERS;
    }

    // Same settlement order as TurnBatch::Round. Deferred NPCs are already
    // settled by FaunaMultitask::finishRound and must never be ticked twice.
    void activate()
    {
        if (!armed || current != IDLE) return;
        armed = false;
        CvGame& game = GC.getGame();
        for (int i = 0; i < MAX_PLAYERS; ++i)
        {
            const CvPlayer& player = GET_PLAYER((PlayerTypes)i);
            ready[i] = player.isAlive() && !player.isNPC();
        }
        const bool overlap=fluidStage(6);
        {
            MT_SCOPE(prepareEconomy);
            beginPlans();
            if (!overlap) finishPressure();
            culture.prepare();
            finishPressure(); // Also covers disabled / unavailable culture.
            strength.prepare();
            construction.prepare();
            if (!overlap) construction.finish();
            game.settleDeals();
            construction.finish();
        }
        for (int step = ECONOMY; step <= FINALIZE; ++step)
        {
            current = (Phase)step;
            // New roads, policy switches and treaties can all dirty the same
            // partners. Only the assignment can wait. Access and resources
            // are authoritative throughout, including during deal checks.
            if (level >= 4 && (current == ECONOMY || current == POLICY)) TradeNetworkViews::beginRouteBatch();
            const __int64 start = logPath ? now() : 0;
            for (int i = 0; i < MAX_PLAYERS; ++i)
            {
                if (!ready[i]) continue;
                WorldTurn::checkpoint();
                CvPlayerAI& player = GET_PLAYER((PlayerTypes)i);
                if (!player.isAlive()) { forget(i); continue; }
                switch (current)
                {
                case ECONOMY:
                    player.getContractBroker().cleanup();
                    player.doTurn();
                    break;
                case POLICY: player.AI_reviewTurnPolicy(); break;
                case DIPLOMACY: player.AI_doTurnPost(); break;
                case FINALIZE: player.finishEconomicTurn(); break;
                default: break;
                }
            }
            if (current == POLICY || current == DIPLOMACY) game.settleDeals();
            if (level >= 4 && (current == ECONOMY || current == DIPLOMACY)) TradeNetworkViews::reconcileRoutes();
            if (logPath) ticks[step] += now() - start;
        }
        current = IDLE;
        if (dynamicOrder) fronts.build();
        motion.begin();
        duringHumanTurn();
    }
}
