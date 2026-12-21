"""Build a second translation unit with the shared order, plot and Python fixtures."""
from pathlib import Path


def fixtures(folder, src, extract, load, inline, section):
    # Namespace each model so the SDK substitutes don't leak between fixtures.
    result = """#include <algorithm>
#include <bitset>
#include <cstddef>
#include <utility>
#include <cstdlib>
#include <cassert>
#include <climits>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <map>
#include <queue>
#include <random>
#include <set>
#include <string>
#include <vector>
namespace land { namespace TurnIndexes { extern bool mapEnabled; } }
"""

    def between(text, first, last):
        start = text.index(first)
        return text[start:text.index(last, start)]

    # Retain the transport fixture's unit and group APIs. Supply the additional
    # queries used by real path filters and job boards on the very same tiles.
    fleet = load('SmartAI', 'transport.cpp')
    guard = load('SmartAI', 'garrison.cpp')
    workers = load('SmartWorkerManagement', 'jobs.cpp')
    paths = load('SmartAI', 'paths.cpp')
    fleet = fleet[:fleet.index('namespace SmartPath {')]
    fleet = fleet.replace('    int id=0;', '').replace('::groups', '::orders::groups')
    fleet = fleet.replace('struct CvPlot {', '''
#include "SmartPath.h"
#include "SmartGarrison.h"
#include "SmartWorkerManagement.h"
typedef int MissionAITypes;
enum { MAX_TEAMS=51, MAX_PLAYERS=51, NO_IMPROVEMENT=-1, NO_PLAYER=-1, NO_BONUS=-1, NO_BUILD=-1,
       MISSIONAI_GUARD_CITY, MISSIONAI_GUARD_BONUS, MISSION_MOVE_TO, PUF_isUnitAIType, PUF_isCityAIType };
''' + between(paths, 'typedef int TeamTypes;', 'struct CvPlot {')
        + 'struct CvCity {\n' + between(workers, '    int score[4]', '} town;')
        + between(guard, '    int need=1;', '    int getX()const'))
    fleet = fleet.replace('bool isCity(bool)const{return false;}', '''
    bool tunnel=false;
    bool isSeaTunnel()const{return tunnel;}
    bool isCanMoveSeaUnits()const{return false;}
    bool isOwned()const{return owner>=0;}
    int getTeam()const{return owner;}
    int getBonusType()const{return -1;}
    int getNonObsoleteBonusType(int)const{return getBonusType();}
    bool isRevealed(int,bool)const{return true;}
    bool isCityRadius()const{return false;}
    CvCity* getWorkingCity()const{return city;}
''' + between(guard, '    int getOwner()const', '    bool isVisibleEnemyUnit') +
        '    int area()const{return 0;}')
    fleet = fleet.replace('    int id,ships', between(guard, '    const CvPlot* target', '} group;')
        .replace('    bool canMoveAllTerrain()const{return false;}','') + '''
    const CvPlot* plot()const;
    int getDomainType()const;
    int getTeam()const{return 1;}
    bool canEnterTerritory(int)const{return false;}
    int id,ships''')
    fleet = fleet.replace('struct Engine {', '''
const CvPlot* CvSelectionGroup::plot()const{return getHeadUnit()->plot();}
int CvSelectionGroup::getDomainType()const{return getHeadUnit()->getDomainType();}
struct Engine {
    CvImprovementInfo imp;
    int getHappyPerMilitaryUnit()const{return 1;}
    CvPlot* plot(int x,int){return p+x;}
''' + between(guard, '    const CvImprovementInfo&', '    int plotNum(')
        + between(guard, '    int AI_getPlotDanger', '} GC;'))
    fleet += between(paths, 'namespace SmartPath { int clears', '// Three equal seas')
    fleet += '''
struct CvUnitAI: CvUnit {
    bool AI_answerRescue(int,int);
    int getTeam()const{return 1;}
''' + between(guard, '    int calls=0;', '#include "SmartGarrison.inl"') + '''
#include "SmartDispatch.inl"
namespace TurnIndexes = land::TurnIndexes;
namespace Diagnostics { void count(int,bool){} }
#include "SmartWorkerManagement.inl"
#include "SmartGarrison.inl"
#include "SmartTransport.inl"
'''
    fleet = fleet.replace("struct CvUnit {", "struct CvUnit { bool isMilitaryHappiness()const{return true;} void joinGroup(CvSelectionGroup*){}")
    fleet = fleet.replace("return p==plots;", "return p==plot();")
    result += section('orders', fleet)
    ctx = extract('SmartPlotProcessing')
    method = ctx['method']
    methods = ''.join(method(key) for key in ('doTurn','doBonusDiscovery','doFeature','findHighestCulturePlayer','doCulture'))
    methods += method('AI_updateCitySites','CvPlayerAI') + method('rebuildSight')
    plots = inline(load('SmartPlotProcessing', 'plots.cpp'), 'methods', methods)
    # Avoid indexing past the end of the short RNG labels used by WorldCycles.
    plots = plots.replace('label[8]*100000+v', 'n*100000+v')
    plots = plots.replace('void setFeatureType(int i){', '''
    int variety=0;
    int getFeatureVariety()const{return variety;}
    bool canHaveFeature(int i)const{return canHaveFeature(i,false);}
    bool canHaveImprovement(int,int,bool)const{return true;}
    void setImprovementType(int i){imp=i;SmartPlots::wake(*this);}
    void setFeatureType(int i,int v=0){variety=v;''')
    plots = plots.replace('    CvPlot* plotByIndex', '''
    CvPlot* plot(int x,int y){return y<0 || y>=H ? NULL : tiles+y*W+(x+W)%W;}
    CvPlot* plotByIndex''')
    result += section('land', plots + '\ntypedef int TerrainTypes;\n#include "WorldCycles.h"\n')

    ctx = extract('SmartPythonProcessing')
    rules = load('SmartPythonProcessing','rules.cpp')
    for key in ('cache','research','messages'):
        rules = inline(rules,key,ctx[key])
    rules = rules.replace('enum { SCORE=4 };', '')
    rules = rules.replace('const char*,int& result){result=63+3*64;',
                          'const char* fn,int& result){result=!strcmp(fn,"turnRuleMask")?15:63+3*64;')
    rules = '#include "TurnRules.h"\n' + rules
    rules += '''
namespace WorkerJobs = orders::WorkerJobs;
namespace TurnBatch {bool active; bool enabled(){return active;}}
namespace AdaptiveCities {struct {bool enabled;} option;}
namespace EmpireAI {bool enabled;}
namespace TurnRules {
    static int minimize;
''' + between((src/'TurnRules.inl').read_text('latin1'), 'void beginRound()', 'bool minimizeSlices()') + '}\n'
    result += section('rules', rules)
    out = folder/'extra.cpp'
    out.write_text(result + Path(__file__).with_name('combined.cpp').read_text())
    return ['-Wno-parentheses', str(out)]
