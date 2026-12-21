"""Actual choke before/after with current attack/preflight bodies (VC2003)."""
import ast
import subprocess
from NativeRegression import ROOT, function, compile_and_run

source = (ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
baseline = subprocess.check_output(
    ['git', 'show', '34855499a:Sources/CvUnitAI.cpp'], cwd=ROOT).decode('latin1')
tree = ast.parse((ROOT/'Test/DefensiveAttackPreflightRegression.py').read_text())
fixture = next(ast.literal_eval(n.value) for n in tree.body
               if isinstance(n, ast.Assign) and isinstance(n.value, ast.Constant)
               and any(isinstance(t, ast.Name) and t.id == 'fixture' for t in n.targets))
fixture = fixture.replace('struct CvCity {int getOwner()const{return 0;}};', '''
struct CvPlot;
static int strengthQueries=0,defenseQueries=0,dangerQueries=0;
struct CvCity {
 int owner,needed;bool defended;
 int getOwner()const{return owner;}int AI_neededDefenders()const{return needed;}
 bool AI_isDefended(int){++defenseQueries;return defended;}
 CvPlot* plot()const;
} city;
static bool realCity=true;
enum {UNITVALUE_FLAGS_DEFENSIVE,PUF_canDefendGroupHead,NO_TEAM,PUF_isNotCityAIType};
''')
fixture = fixture.replace('CvCity* getPlotCity()const{return NULL;}',
                        'CvCity* getPlotCity()const{return id==0&&realCity?&::city:NULL;}\n'
                        ' int plotStrength(int,int,int,int,int,int,int)const{++strengthQueries;return 1;}')
fixture = fixture.replace('static std::vector<CvPlot> plots;',
                        'static std::vector<CvPlot> plots;\nCvPlot* CvCity::plot()const{return &plots[0];}\n'
                        'struct Player{int danger;int AI_getPlotDanger(CvPlot*,int){++dangerQueries;return danger;}}player;\n'
                        '#define GET_PLAYER(x) player\n')
fixture = fixture.replace('bool defensive,ambush,ranged;',
                          'bool defensive,ambush,ranged,assassin,rangeCap;')
fixture = fixture.replace('bool canMove(){return true;}',
                        'bool isAssassin()const{return assassin;}bool canRangeStrike()const{return rangeCap;}\n'
                        ' bool legacyChoke();bool updatedChoke();\n bool canMove(){return true;}')
fixture = fixture.replace('bool updated(int,int,int,bool,bool,AssaultAttackPaths* = NULL);',
                        'bool AI_anyAttack(int,int,int=0,bool=true,bool=false,AssaultAttackPaths* = NULL);')
fixture = (ROOT/'Sources/AttackCandidateMemo.h').read_text().replace('#pragma once', '')+fixture
fixture += function(source, 'bool CvUnitAI::AI_hasLocalAttackCandidate(')+'\n'
fixture += function(source, 'CvPlot* CvUnitAI::AI_anyAttackDirectEndTurn(')+'\n'
attack = function(source, 'bool CvUnitAI::AI_anyAttack(')
# Logging is not part of selection; remove the macro block using balanced parentheses.
while 'LOG_UNIT_BLOCK(' in attack:
    a = attack.index('LOG_UNIT_BLOCK(')
    b = attack.index('(', a)+1
    depth = 1
    while depth:
        depth += (attack[b] == '(')-(attack[b] == ')')
        b += 1
    if attack[b:b+1] == ';':
        b += 1
    attack = attack[:a]+attack[b:]
fixture += attack+'\n'
for text, name in ((baseline, 'legacyChoke'), (source, 'updatedChoke')):
    fixture += function(text, 'bool CvUnitAI::AI_chokeDefend(').replace(
        'CvUnitAI::AI_chokeDefend', 'CvUnitAI::'+name)+'\n'

# Verify the current real canHunt contract used by the early rejection.
hunt = function((ROOT/'Sources/CvUnit.cpp').read_text(encoding='latin1'),
                'bool CvUnit::canHunt(')
assert hunt.index('if (pPlot->isCity(false))') < hunt.index('foreach_(')
assert 'return false;' in hunt[hunt.index('if (pPlot->isCity(false))'):hunt.index('foreach_(')]

fixture += r'''
static unsigned rng=71;int rnd(int n){rng=rng*1664525U+1013904223U;return (rng>>8)%n;}
int main(){
 GC.infos[0].culture=0;GC.infos[1].culture=1;GC.infos[2].culture=5;
 long oldStrength=0,newStrength=0,oldPaths=0,newPaths=0;int cases=0;
 for(int trial=0;trial<80000;++trial){
  plots.assign(1+rnd(25),CvPlot());
  for(size_t i=0;i<plots.size();++i){CvPlot& p=plots[i];p.id=i;p.owner=rnd(3)-1;p.team=rnd(3)-1;
   p.region=rnd(2);p.improvement=rnd(4)-1;p.odds=rnd(101);p.threshold=65;p.turns=rnd(4);
   p.opaque=rnd(10)==0?-1:0;p.enemy=rnd(6)==0;p.city=rnd(7)==0;p.war=rnd(2)!=0;
   p.claim=rnd(2)!=0;p.allowed=rnd(2)!=0;p.reachable=rnd(2)!=0;p.danger=rnd(5)==0;
   p.avoid=rnd(7)==0;p.knownRoute=rnd(3)==0;}
  plots[0].city=true;plots[0].owner=0;plots[0].team=0;plots[0].enemy=false;plots[0].claim=false;
  city.owner=rnd(5)==0?1:0;city.needed=rnd(4);city.defended=rnd(2)!=0;player.danger=rnd(8);realCity=rnd(9)!=0;
  defaultAttacker.mobile=rnd(3)!=0;defaultAttacker.attack=rnd(3)!=0;defaultAttacker.legal=rnd(3)!=0;
  CvUnit companion;companion.mobile=rnd(2)!=0;companion.attack=rnd(2)!=0;companion.legal=rnd(2)!=0;
  attackers.assign(1,&defaultAttacker);if(rnd(2))attackers.push_back(&companion);
  CvUnitAI u;u.defensive=true;u.domain=DOMAIN_LAND;u.ambush=rnd(12)==0;u.ranged=rnd(12)==0;u.claimCapable=rnd(2)!=0;
  u.assassin=u.ambush||rnd(9)==0;u.rangeCap=u.ranged||rnd(9)==0;
  std::vector<CvPlot> saved=plots;action=-1;strengthQueries=defenseQueries=dangerQueries=floods=paths=0;
  bool before=u.legacyChoke();int oldAction=action,oldPath=paths,oldFlood=floods;
  oldStrength+=strengthQueries;oldPaths+=paths;
  plots=saved;action=-1;strengthQueries=defenseQueries=dangerQueries=floods=paths=0;
  bool after=u.updatedChoke();newStrength+=strengthQueries;newPaths+=paths;
  assert(before==after&&oldAction==action&&oldPath==paths&&oldFlood==floods);++cases;
 }
 // Explicit empty, ambush/ranged, insufficient-garrison and over-danger cases.
 plots.assign(2,CvPlot());plots[0].id=0;plots[0].city=true;plots[1].id=1;
 plots[0].improvement=plots[1].improvement=-1;
 realCity=true;city.owner=0;city.needed=2;city.defended=true;player.danger=0;
 CvUnitAI u;u.defensive=true;u.domain=DOMAIN_LAND;u.ambush=u.ranged=u.assassin=u.rangeCap=false;u.claimCapable=false;
 attackers.assign(1,&defaultAttacker);defaultAttacker.attack=defaultAttacker.mobile=defaultAttacker.legal=true;
 strengthQueries=defenseQueries=0;assert(!u.updatedChoke()&&strengthQueries==0&&defenseQueries==0);
 u.ambush=u.assassin=true;action=-1;assert(u.updatedChoke()&&action==90);
 u.ambush=u.assassin=false;u.ranged=u.rangeCap=true;action=-1;assert(u.updatedChoke()&&action==91);
 city.defended=false;action=-1;assert(!u.updatedChoke()&&action==-1);
 city.defended=true;player.danger=5;assert(!u.updatedChoke()&&action==-1);
 // A fort claim remains possible even for a group without a mobile attacker.
 player.danger=0;u.ranged=u.rangeCap=false;u.claimCapable=true;defaultAttacker.attack=false;
 plots[1].improvement=1;plots[1].war=plots[1].claim=plots[1].reachable=true;
 action=-1;assert(u.updatedChoke()&&action==101);
 u.claimCapable=false;action=-1;assert(!u.updatedChoke()&&action==-1);
 assert(newStrength<oldStrength&&oldPaths==newPaths);
 printf("PASS %d actual choke decisions: identical results, missions, path/flood calls; garrison evaluations %ld -> %ld; mixed/exhausted groups, ranged/ambush, fort claims, stack bound and danger\n",cases,oldStrength,newStrength);
}
'''
compile_and_run(fixture, 'ChokeCounterattackRegression')
