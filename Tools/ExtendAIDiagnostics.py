"""Apply read-only AI diagnostics to a checkout, preserving native Latin-1."""
from pathlib import Path
import re,sys
root=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else Path(__file__).resolve().parents[1]
def edit(name,fn):
 p=root/'Sources'/name;s=p.read_bytes().decode('latin1');p.write_bytes(fn(s).replace('\r\n','\n').replace('\n','\r\n').encode('latin1'))
def header(s):
 assert 'AI_PERF_ACTOR_SCOPE' not in s
 scopes=['WORKER_MOVE','WORKER_BONUS','WORKER_CITY','WORKER_LOCAL','WORKER_RELOCATE','WORKER_ROUTE','WORKER_CONNECT','WORKER_BUILD_EVAL','WORKER_UPGRADE','UNIT_CONSTRUCT','UNIT_OUTCOME','RETREAT_CITY','CITY_BUILD_VALUE','POPULATION_PREVIEW']
 counters=['UNCHANGED_UNIT_DECISIONS','PATH_LONG_REQUESTS','WORKER_PLOTS_SCANNED','WORKER_BUILD_CANDIDATES','WORKER_PATH_REJECTS','WORKER_MISSION_FAILURES']
 s=s.replace(', NUM_SCOPES',', '+', '.join(scopes)+', NUM_SCOPES',1).replace(', NUM_COUNTERS',', '+', '.join(counters)+', NUM_COUNTERS',1)
 for enum,array in [('Scope','scopeNames'),('Counter','counterNames')]:
  names=re.findall(r'\b[A-Z][A-Z_]+\b',re.search(r'enum '+enum+r'\s*\{([^}]+)\}',s,re.S).group(1))[:-1]
  match=re.search(r'(const char\* '+array+r'\[\]\s*=\s*\{)(.*?)(\s*\};)',s,re.S)
  s=s[:match.start(2)]+'\n\t\t\t'+', '.join('"'+n+'"' for n in names)+s[match.end(2):]
 s=s.replace('double totalMs, selfMs, maxMs;','double totalMs, selfMs, maxMs, cpuMs;').replace('maxMs(0) {}','maxMs(0), cpuMs(0) {}')
 s=s.replace('std::map<UnitKey, int> unitDecisions;','''std::map<UnitKey, int> unitDecisions;
        struct UnitDetail
        {
            RoleStat work; int role,x,y,moves,mission,unchanged;
            UnitDetail():role(-1),x(-1),y(-1),moves(-1),mission(-1),unchanged(0){}
        };
        struct Actor
        {
            Stat scopes[NUM_SCOPES],callers[NUM_SCOPES];
            unsigned __int64 counters[NUM_COUNTERS];
            Actor(){memset(counters,0,sizeof(counters));}
        };
        typedef std::pair<int,int> ActorKey; // Map/player, not just player.
        std::map<ActorKey,Actor> actors;
        std::map<UnitKey,UnitDetail> units;
        Stat callers[NUM_SCOPES];''')
 s=s.replace('Timer* active;','Timer* active;\n        int owner,unit;')
 s=s.replace('active(NULL), activeSafety(NULL)','active(NULL), owner(-1), unit(-1), activeSafety(NULL)')
 pos=s.index('\tinline const char* variant()')
 s=s[:pos]+'''    // Context stores IDs only: profiling never retains game-object pointers.
    class Context
    {
        int owner,unit;
    public:
        Context(int actor,int id=-1):owner(state().owner),unit(state().unit)
        {state().owner=actor;state().unit=id;}
        ~Context(){state().owner=owner;state().unit=unit;}
    private: Context(const Context&);Context& operator=(const Context&);
    };
    inline double threadMilliseconds()
    {
#ifdef C2C_AI_PERF_CPU
        FILETIME created,exited,kernel,user;
        if(GetThreadTimes(GetCurrentThread(),&created,&exited,&kernel,&user))
        {
            ULARGE_INTEGER k,u;k.LowPart=kernel.dwLowDateTime;k.HighPart=kernel.dwHighDateTime;
            u.LowPart=user.dwLowDateTime;u.HighPart=user.dwHighDateTime;
            return (double)(k.QuadPart+u.QuadPart)/10000.0;
        }
#endif
        return 0;
    }
    inline bool expensiveRoot(Scope scope){return scope==UPDATE_MOVES || scope==UNIT_UPDATE;}
    inline void addStat(Stat& stat,double ms,double self,double cpu)
    {++stat.calls;stat.totalMs+=ms;stat.selfMs+=self;stat.cpuMs+=cpu;stat.maxMs=std::max(stat.maxMs,ms);}
'''+s[pos:]
 s=s.replace('round.counters[counter] += amount;','''round.counters[counter] += amount;
        if(state().owner>=0)round.actors[Round::ActorKey(CURRENT_MAP,state().owner)].counters[counter]+=amount;
        if(state().owner>=0 && state().unit>=0 && (counter==PATH_NODES_PROCESSED || counter==PATH_NODES_COSTED))
        {
            Round::RoleStat& work=round.units[Round::UnitKey(CURRENT_MAP,std::make_pair(state().owner,state().unit))].work;
            if(counter==PATH_NODES_PROCESSED)work.nodesProcessed+=amount;else work.nodesCosted+=amount;
        }''')
 s=s.replace('inline void unitDecision(int owner, int unit)','inline void unitDecision(int owner, int unit,int x=-1,int y=-1,int moves=-1,int mission=-1)')
 s=s.replace('if (++round.unitDecisions[key] > 1) ++round.counters[REPEATED_UNIT_DECISIONS];','''const bool repeated=++round.unitDecisions[key]>1;
        if(repeated)++round.counters[REPEATED_UNIT_DECISIONS];
        if(x>=0)
        {
            Round::UnitDetail& detail=round.units[key];
            if(repeated && detail.x==x && detail.y==y && detail.moves==moves && detail.mission==mission)
            {++detail.unchanged;count(UNCHANGED_UNIT_DECISIONS,1);}
            detail.x=x;detail.y=y;detail.moves=moves;detail.mission=mission;
        }''')
 s=s.replace('selfMs=%.3f maxMs=%.3f",','selfMs=%.3f maxMs=%.3f cpuMs=%.3f",')
 s=s.replace('stat.totalMs, stat.selfMs, stat.maxMs).c_str()','stat.totalMs, stat.selfMs, stat.maxMs, stat.cpuMs).c_str()')
 pos=s.index('\n\t\ts.rounds.erase(found);')
 s=s[:pos]+'''\n        for(int i=0;i<NUM_SCOPES;++i)if(round.callers[i].calls)
            gDLL->logMsg(logFile(),CvString::format("AI_PERF_PATH_CALLER turn=%d caller=%s calls=%d pathMs=%.3f",turn,scopeNames[i],round.callers[i].calls,round.callers[i].totalMs).c_str());
        for(std::map<Round::ActorKey,Round::Actor>::const_iterator actor=round.actors.begin();actor!=round.actors.end();++actor)
        {
            for(int i=0;i<NUM_SCOPES;++i)
            {
                const Stat& stat=actor->second.scopes[i];if(!stat.calls)continue;
                gDLL->logMsg(logFile(),CvString::format("AI_PERF_ACTOR_SCOPE turn=%d map=%d player=%d scope=%s calls=%d totalMs=%.3f selfMs=%.3f maxMs=%.3f cpuMs=%.3f",turn,actor->first.first,actor->first.second,scopeNames[i],stat.calls,stat.totalMs,stat.selfMs,stat.maxMs,stat.cpuMs).c_str());
            }
            for(int i=0;i<NUM_SCOPES;++i)if(actor->second.callers[i].calls)
                gDLL->logMsg(logFile(),CvString::format("AI_PERF_ACTOR_CALLER turn=%d map=%d player=%d caller=%s calls=%d pathMs=%.3f",turn,actor->first.first,actor->first.second,scopeNames[i],actor->second.callers[i].calls,actor->second.callers[i].totalMs).c_str());
            for(int i=0;i<NUM_COUNTERS;++i)if(actor->second.counters[i])
                gDLL->logMsg(logFile(),CvString::format("AI_PERF_ACTOR_COUNT turn=%d map=%d player=%d counter=%s value=%I64u",turn,actor->first.first,actor->first.second,counterNames[i],actor->second.counters[i]).c_str());
        }
        // Inclusive decision time already contains its paths: rank by max,
        // not their sum. All units are counted; only the top 25 are written.
        typedef std::pair<double,Round::UnitKey> RankedUnit;
        std::vector<RankedUnit> ranked;
        for(std::map<Round::UnitKey,Round::UnitDetail>::const_iterator u=round.units.begin();u!=round.units.end();++u)
            ranked.push_back(RankedUnit(std::max(u->second.work.decisions.totalMs,u->second.work.paths.totalMs),u->first));
        std::sort(ranked.begin(),ranked.end());
        for(size_t n=0;n<ranked.size() && n<25;++n)
        {
            const Round::UnitKey& key=ranked[ranked.size()-1-n].second;
            const Round::UnitDetail& u=round.units.find(key)->second;
            gDLL->logMsg(logFile(),CvString::format("AI_PERF_UNIT turn=%d map=%d player=%d unit=%d role=%d x=%d y=%d moves=%d mission=%d decisions=%d unchanged=%d decisionMs=%.3f paths=%d pathMs=%.3f nodesProcessed=%I64u nodesCosted=%I64u",turn,key.first,key.second.first,key.second.second,u.role,u.x,u.y,u.moves,u.mission,u.work.decisions.calls,u.unchanged,u.work.decisions.totalMs,u.work.paths.calls,u.work.paths.totalMs,u.work.nodesProcessed,u.work.nodesCosted).c_str());
        }'''+s[pos:]
 s=s.replace('int m_role;','int m_role,m_owner,m_unit,m_map;\n        double m_startCpu;')
 s=s.replace('m_childrenMs(0), m_role(role)','m_childrenMs(0), m_role(role),m_owner(state().owner),m_unit(state().unit),m_map(CURRENT_MAP),m_startCpu(0)')
 s=s.replace('QueryPerformanceCounter(&m_start);','QueryPerformanceCounter(&m_start);\n                if(expensiveRoot(scope))m_startCpu=threadMilliseconds();',1)
 pos=s.index('\n\t\t\tif (m_parent) m_parent->m_childrenMs')
 s=s[:pos]+'''\n            const double cpu=expensiveRoot(m_scope) ? std::max(0.0,threadMilliseconds()-m_startCpu) : 0;
            stat.cpuMs+=cpu;
            if(m_owner>=0)addStat(round.actors[Round::ActorKey(m_map,m_owner)].scopes[m_scope],ms,std::max(0.0,ms-m_childrenMs),cpu);
            if(m_scope==PATH && m_parent)
            {
                addStat(round.callers[m_parent->m_scope],ms,0,0);
                if(m_owner>=0)addStat(round.actors[Round::ActorKey(m_map,m_owner)].callers[m_parent->m_scope],ms,0,0);
            }
            if(m_owner>=0 && m_unit>=0 && (m_scope==UNIT_DECISION || m_scope==PATH))
            {
                Round::UnitDetail& unit=round.units[Round::UnitKey(m_map,std::make_pair(m_owner,m_unit))];
                unit.role=m_role;addStat(m_scope==PATH ? unit.work.paths : unit.work.decisions,ms,std::max(0.0,ms-m_childrenMs),0);
            }'''+s[pos:]
 s=s.replace('#define AI_PERF_UNIT_DECISION(owner, unit) AIPerf::unitDecision(owner, unit)','#define AI_PERF_UNIT_DECISION(owner, unit) AIPerf::unitDecision(owner, unit)\n#define AI_PERF_CONTEXT(owner,unit) AIPerf::Context AI_PERF_CONCAT(aiPerfContext_,__LINE__)(owner,unit)\n#define AI_PERF_UNIT_STATE(owner,unit,x,y,moves,mission) AIPerf::unitDecision(owner,unit,x,y,moves,mission)')
 s=s.replace('#define AI_PERF_UNIT_DECISION(owner, unit)\n','#define AI_PERF_UNIT_DECISION(owner, unit)\n#define AI_PERF_CONTEXT(owner,unit)\n#define AI_PERF_UNIT_STATE(owner,unit,x,y,moves,mission)\n')
 s=s.replace('#include <map>','#include <map>\n#include <vector>\n#include <algorithm>')
 return s
if 'AI_PERF_ACTOR_SCOPE' not in (root/'Sources/AIPerf.h').read_text(encoding='latin1'):edit('AIPerf.h',header)
def disabled_context(s):
 tail=s[s.rindex('#else'):]
 if '#define AI_PERF_CONTEXT' not in tail:
  s=s.replace('#define AI_PERF_UNIT_DECISION(owner, unit)\r\n','#define AI_PERF_UNIT_DECISION(owner, unit)\r\n#define AI_PERF_CONTEXT(owner,unit)\r\n#define AI_PERF_UNIT_STATE(owner,unit,x,y,moves,mission)\r\n')
 return s
edit('AIPerf.h',disabled_context)
def instrument(s,functions):
 if '#include "AIPerf.h"' not in s:s=s.replace('#include "CvGameCoreDLL.h"','#include "CvGameCoreDLL.h"\r\n#include "AIPerf.h"',1)
 for fn,scope in functions:
  pattern=r'('+re.escape(fn)+r'\s*\([^)]*\)\s*(?:const\s*)?\{)'
  s,n=re.subn(pattern,lambda m:m.group(1)+'\r\n\tAI_PERF_SCOPE('+scope+');',s)
  assert n==1,(fn,n)
 return s
unit_targets=[('AI_workerMove','WORKER_MOVE'),('AI_workerSeaMove','WORKER_MOVE'),('AI_upgradeWorker','WORKER_UPGRADE'),('AI_improveBonus','WORKER_BONUS'),('AI_improveCity','WORKER_CITY'),('AI_improveLocalPlot','WORKER_LOCAL'),('AI_nextCityToImprove','WORKER_RELOCATE'),('AI_nextCityToImproveAirlift','WORKER_RELOCATE'),('AI_routeTerritory','WORKER_ROUTE'),('AI_routeCity','WORKER_ROUTE'),('AI_connectCity','WORKER_CONNECT'),('AI_connectBonus','WORKER_CONNECT'),('AI_connectPlot','WORKER_CONNECT'),('AI_bestCityBuild','WORKER_BUILD_EVAL'),('AI_construct','UNIT_CONSTRUCT'),('AI_heritage','UNIT_CONSTRUCT'),('AI_outcomeMission','UNIT_OUTCOME'),('AI_retreatToCity','RETREAT_CITY')]
def units(s):
 s=instrument(s,[('CvUnitAI::'+fn,scope) for fn,scope in unit_targets])
 s=s.replace('AI_PERF_UNIT_SCOPE(AI_getUnitAIType());','AI_PERF_CONTEXT(getOwner(),getID());\r\n\tAI_PERF_UNIT_SCOPE(AI_getUnitAIType());',1)
 s=s.replace('AI_PERF_UNIT_DECISION(getOwner(), getID());','AI_PERF_UNIT_STATE(getOwner(),getID(),getX(),getY(),movesLeft(),getGroup() ? getGroup()->AI_getMissionAIType() : NO_MISSIONAI);',1)
 return s
if 'AI_PERF_CONTEXT(getOwner(),getID())' not in (root/'Sources/CvUnitAI.cpp').read_text(encoding='latin1'):edit('CvUnitAI.cpp',units)
if 'AI_PERF_SCOPE(WORKER_BONUS)' not in (root/'Sources/CvWorkerService.cpp').read_text(encoding='latin1'):edit('CvWorkerService.cpp',lambda s:instrument(s,[('CvWorkerService::ImproveBonus','WORKER_BONUS'),('CvWorkerService::GetFastestBuildForImprovementType','WORKER_BUILD_EVAL')]).replace('CvPlot* loopedPlot = itr.plot();','AI_PERF_COUNT(WORKER_PLOTS_SCANNED,1);\r\n\t\tCvPlot* loopedPlot = itr.plot();').replace('const BuildTypes tempPlotBuild =','AI_PERF_COUNT(WORKER_BUILD_CANDIDATES,1);\r\n\t\t\tconst BuildTypes tempPlotBuild =').replace('if (!unit->atPlot(loopedPlot) && !unit->generatePath(loopedPlot, iBasePathFlags, false, &numberOfMoveTurns)) continue;','if (!unit->atPlot(loopedPlot) && !unit->generatePath(loopedPlot, iBasePathFlags, false, &numberOfMoveTurns)) {AI_PERF_COUNT(WORKER_PATH_REJECTS,1);continue;}').replace('\treturn false;\r\n}\r\n\r\nbool CvWorkerService::IsPlotValid','\tAI_PERF_COUNT(WORKER_MISSION_FAILURES,1);\r\n\treturn false;\r\n}\r\n\r\nbool CvWorkerService::IsPlotValid'))
def players(s):
 for fn in ['AI_unitUpdate','AI_doTurnUnitsPre','AI_doTurnUnitsPost','AI_updateFoundValues']:
  pattern=r'(CvPlayerAI::'+fn+r'\s*\([^)]*\)\s*(?:const\s*)?\{)'
  s,n=re.subn(pattern,lambda m:m.group(1)+'\r\n\tAI_PERF_CONTEXT(getID(),-1);',s);assert n==1,(fn,n)
 return s
edit('CvPlayerAI.cpp',players)
def cities(s):
 s=instrument(s,[('CvCityAI::AI_buildingValue','CITY_BUILD_VALUE')])
 for fn in ['AI_chooseProduction','AI_assignWorkingPlots']:
  pattern=r'(CvCityAI::'+fn+r'\s*\([^)]*\)\s*\{)'
  s,n=re.subn(pattern,lambda m:m.group(1)+'\r\n\tAI_PERF_CONTEXT(getOwner(),-1);',s);assert n==1,(fn,n)
 return s
edit('CvCityAI.cpp',cities)
edit('CvPathGenerator.cpp',lambda s:s.replace('AI_PERF_COUNT(PATH_REQUESTS, 1);','AI_PERF_COUNT(PATH_REQUESTS, 1);\r\n\tif(iMaxTurns>16)AI_PERF_COUNT(PATH_LONG_REQUESTS,1);',1))
print(root)
