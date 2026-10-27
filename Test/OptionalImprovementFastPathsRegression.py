"""Actual layer getters/yields/upgrades before/after, without starting Civ4."""
from NativeRegression import ROOT, function, compile_and_run
import subprocess
import re
import sys

baseline = sys.argv[1]
path = 'Sources/CvPlotAdditionalImprovements.cpp'
old = subprocess.check_output(['git', 'show', baseline + ':' + path], cwd=ROOT).decode('latin1')
new = (ROOT / path).read_text(encoding='latin1')
capacity = int(re.search(r'CAPACITY\s*=\s*(\d+)', (ROOT/'Sources/CvAdditionalImprovements.h').read_text()).group(1))
names = [('int', 'getNumAdditionalImprovements'), ('ImprovementTypes', 'getAdditionalImprovementType'),
         ('ImprovementTypes', 'getRevealedAdditionalImprovementType'),
         ('int', 'calculateAdditionalImprovementYield'), ('int', 'calculateYieldWithImprovement'),
         ('void', 'doAdditionalImprovementUpgrades')]
cpp = r'''
#include <cassert>
#include <cstdio>
#include <algorithm>
#include <vector>
typedef int ImprovementTypes;typedef int YieldTypes;typedef int PlayerTypes;typedef int TeamTypes;
enum{NO_IMPROVEMENT=-1,NO_TEAM=-1,NO_PLAYER=-1};
bool option=false,debugMode=false,fortified=false;
int flags=0,slotQueries=0,additionalQueries=0;
struct Game{bool isDebugMode()const{return debugMode;}int getImprovementUpgradeTime(int)const{return 1;}};
struct Info{
 int type;bool isSecondaryLayer()const{return type>=3;}
 bool isUpgradeRequiresFortify()const{return type&1;}
 int getImprovementUpgrade()const{return type==5?-1:type+1;}
};
struct Globals{Info infos[6];Game game;const Info&getImprovementInfo(int t)const{assert(t>=0&&t<6);return infos[t];}const Game&getGame()const{return game;}}GC;
struct Player{int getTeam()const{return 0;}int getImprovementUpgradeProgressRate(int)const{return 20;}}mockPlayer;
#define GET_PLAYER(x) mockPlayer
struct CvImprovementInfo:Info{};
struct CvUnit{struct fn{static int getFortifyTurns(){return 1;}static int getTeam(){return 0;}static int canDefend(){return 1;}};};
namespace algo{bool any_of(int,bool){return fortified;}}
struct CvAdditionalImprovements{
 enum{CAPACITY=CAPACITY_VALUE};
 static bool enabled(){++flags;return option;}
 static bool usesSecondaryLayer(int t){return t!=-1&&enabled()&&GC.getImprovementInfo(t).isSecondaryLayer();}
 static bool sameFamily(int a,int b){return a==b||(a>=3&&b>=3&&a/2==b/2);}
 int live[CAPACITY],known[CAPACITY],progress[6];
 int count()const{int n=0;for(int i=0;i<CAPACITY;++i)n+=live[i]!=-1;return n;}
 int get(int i)const{return live[i];}
 int getRevealed(int i,int)const{return known[i];}
 int getProgress(int t)const{return progress[t];}
 void setProgress(int t,int n){progress[t]=n;}
};
struct CvPlot{
 CvAdditionalImprovements m_additionalImprovements;int primary;bool worked,allowed;
 std::vector<int> upgrades;
 int getImprovementType()const{return primary;}int getOwner()const{return 0;}int getTeam()const{return 0;}
 bool isBeingWorked()const{return worked;}int units()const{return 0;}
 bool canHaveImprovement(int,int,bool,bool)const{return allowed;}
 int calculateNatureYield(int y,int,bool=false)const{return 3-y;}
 int calculateImprovementYieldChange(int t,int y,int,bool=false,bool best=false)const{return (t-2)*(y+1)+(best?2:0);}
 void setAdditionalImprovementType(int to,int from){
  upgrades.push_back(from*10+to);
  for(int i=0;i<CvAdditionalImprovements::CAPACITY;++i)
   if(m_additionalImprovements.live[i]==from){m_additionalImprovements.live[i]=to;break;}
  std::sort(m_additionalImprovements.live,m_additionalImprovements.live+CvAdditionalImprovements::CAPACITY);
 }
 DECLARATIONS
};
'''.replace('CAPACITY_VALUE', str(capacity))
# The production upgrade loop binds a CvImprovementInfo reference.
cpp = cpp.replace('struct Info{', 'struct CvImprovementInfo{').replace('Info infos[6]', 'CvImprovementInfo infos[6]').replace('const Info&getImprovementInfo', 'const CvImprovementInfo&getImprovementInfo').replace('struct CvImprovementInfo:Info{};', '')
declarations = ''
methods = ''
for version, source in (('before_', old), ('', new)):
    for ret, name in names:
        method = function(source, ret + ' CvPlot::' + name + '(')
        if name == 'getAdditionalImprovementType':
            method = method.replace('{', '{ ++slotQueries;', 1)
        if name == 'calculateAdditionalImprovementYield':
            method = method.replace('{', '{ ++additionalQueries;', 1)
        header = method[:method.index('{')].replace('CvPlot::', '')
        # Supply defaults present in the real public header, not in definitions.
        if name == 'calculateAdditionalImprovementYield':
            header = header.replace('ImprovementTypes replacement, TeamTypes revealedTeam', 'ImprovementTypes replacement = NO_IMPROVEMENT, TeamTypes revealedTeam = NO_TEAM')
        if name == 'calculateYieldWithImprovement':
            header = header.replace('bool bestRoute', 'bool bestRoute = false')
        if version:
            for _, other in names:
                method = re.sub(r'\b' + other + r'\b', version + other, method)
                header = re.sub(r'\b' + other + r'\b', version + other, header)
        declarations += header + ';\n'
        methods += method + '\n'
cpp = cpp.replace('DECLARATIONS', declarations) + methods + r'''
int main(){for(int i=0;i<6;++i)GC.infos[i].type=i;unsigned checks=0,upgradeChecks=0;
 CvPlot p;p.primary=1;p.worked=true;p.allowed=true;
 const int combinations=CvAdditionalImprovements::CAPACITY==1?4:16;
 for(int on=0;on<2;++on)for(int debug=0;debug<2;++debug)
 for(int live=0;live<combinations;++live)for(int known=0;known<combinations;++known)
 for(int primary=-1;primary<6;++primary)for(int replace=-1;replace<6;++replace)
 for(int team=-1;team<2;++team)for(int y=0;y<3;++y){
  option=on!=0;debugMode=debug!=0;p.primary=primary;
  int l=live,k=known;for(int s=0;s<CvAdditionalImprovements::CAPACITY;++s){p.m_additionalImprovements.live[s]=l%4?l%4+2:-1;l/=4;p.m_additionalImprovements.known[s]=k%4?k%4+2:-1;k/=4;}
  int a=p.before_calculateAdditionalImprovementYield(y,0,replace,team);
  flags=0;int b=p.calculateAdditionalImprovementYield(y,0,replace,team);
  assert(a==b&&flags==1);
  for(int best=0;best<2;++best){
   a=p.before_calculateYieldWithImprovement(replace,y,0,best!=0);
   additionalQueries=0;b=p.calculateYieldWithImprovement(replace,y,0,best!=0);
   assert(a==b);if(!on)assert(additionalQueries==0);
  }
  ++checks;
 }
 // Fog remembers a removed structure; live emptiness must not hide that memory.
 option=true;debugMode=false;for(int s=0;s<CvAdditionalImprovements::CAPACITY;++s){p.m_additionalImprovements.live[s]=-1;p.m_additionalImprovements.known[s]=-1;}
 p.m_additionalImprovements.known[0]=5;assert(p.calculateAdditionalImprovementYield(0,0,-1,0)!=0);
 for(int on=0;on<2;++on)for(int count=0;count<=CvAdditionalImprovements::CAPACITY;++count)
 for(int worked=0;worked<2;++worked)for(int fort=0;fort<2;++fort)
 for(int allowed=0;allowed<2;++allowed)for(int progress=70;progress<=110;progress+=20){
  option=on!=0;fortified=fort!=0;p.worked=worked!=0;p.allowed=allowed!=0;p.upgrades.clear();
  for(int s=0;s<CvAdditionalImprovements::CAPACITY;++s)p.m_additionalImprovements.live[s]=s<count?s+3:-1;
  for(int t=0;t<6;++t)p.m_additionalImprovements.progress[t]=progress;
  CvPlot a=p,b=p;a.before_doAdditionalImprovementUpgrades();slotQueries=0;b.doAdditionalImprovementUpgrades();
  if(!on||!count)assert(slotQueries==0);
  assert(a.upgrades==b.upgrades);
  for(int t=0;t<6;++t)assert(a.m_additionalImprovements.progress[t]==b.m_additionalImprovements.progress[t]);
  for(int s=0;s<CvAdditionalImprovements::CAPACITY;++s)assert(a.m_additionalImprovements.live[s]==b.m_additionalImprovements.live[s]);
  ++upgradeChecks;
 }
 printf("PASS %u yield/state cases (live/remembered/debug/OFF/family replacement), %u upgrade mutations; OFF combined yield bypasses layers; option checked once per additional-yield query.\n",checks,upgradeChecks);
}
'''
compile_and_run(cpp, 'OptionalImprovementFastPathsRegression')
