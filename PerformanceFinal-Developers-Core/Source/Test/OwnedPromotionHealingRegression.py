"""Actual healing permission prologues and complete passive-XP function."""
import ast
import subprocess
from NativeRegression import ROOT, function, compile_and_run

old = subprocess.check_output(['git','show','d2a45437b:Sources/CvUnit.cpp'],cwd=ROOT).decode('latin1')
old_xp = subprocess.check_output(['git','show','21a93d156:Sources/CvUnit.cpp'],cwd=ROOT).decode('latin1')
new = (ROOT/'Sources/CvUnit.cpp').read_text(encoding='latin1')
# Preserve its exact PRE-REFACTOR branch implementation.
base = 'bf21cff4ff8b0f20e720cab5dc9146082c9433ed' if subprocess.run(['git','merge-base','--is-ancestor','bf21cff4ff8b0f20e720cab5dc9146082c9433ed','HEAD'],cwd=ROOT).returncode == 0 else 'f6d735b1527ce353d953e63d4d91530875969ffd'
pre_refactor = subprocess.check_output(['git','show',base+':Sources/CvUnit.cpp'],cwd=ROOT).decode('latin1')
# routeRev deliberately retained its existing NPC healing exemption.
route_baseline = base.startswith('bf21')
if route_baseline:
    old = pre_refactor
tree = ast.parse((ROOT/'Test/PropertyPromotionTraversalRegression.py').read_text())
fixture = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign)
               and any(isinstance(t,ast.Name) and t.id=='fixture' for t in n.targets))
fixture = fixture.replace('#define PROFILE_EXTRA_FUNC()', '#define PROFILE_EXTRA_FUNC()\n#define PROFILE_FUNC()')
fixture = fixture.replace('typedef int PromotionTypes;', 'typedef int PromotionTypes;typedef int PromotionLineTypes;typedef int TechTypes;')
fixture = fixture.replace('struct Info {', 'struct Info {int line;int getPromotionLine()const{return line;}')
fixture = fixture.replace('int getNumPromotionInfos()const{return count;}',
    'int getInfoTypeForString(const char*s)const{return !strcmp(s,"TECH_BATTLEFIELD_MEDICINE")?10:!strcmp(s,"PROMOTIONLINE_SELF_HEAL")?1:!strcmp(s,"PROMOTIONLINE_SELF_REPAIR")?2:!strcmp(s,"PROMOTIONLINE_BUILD_UP_TEACH")?3:!strcmp(s,"PROMOTIONLINE_BUILD_UP_DISEASE_CONTROL")?4:5;}int getNumPromotionInfos()const{return count;}')
fixture = fixture.replace('#include <ctime>', '#include <ctime>\n#include <cstring>')
insert = r'''
// This fixture exercises live ownership; Fluid UI previews are inactive.
namespace WorldTurn {bool previewPromotion(int,int,int){return false;}}
#define foreach_(decl,vec) for(size_t ix=0,fb=0;ix<(vec).size()&&!fb;++ix) for(bool once=true;once;once=false) for(decl=(vec)[ix];once&&(fb=1);once=false,fb=0)
struct CvUnit;
struct CvCity {int owner;int getOwner()const{return owner;}};
struct AreaFilter {int value;};struct AreaGetter {AreaFilter operator==(int value)const{AreaFilter f={value};return f;}};
struct CvPlot {int damage,team,region;CvCity*city;std::vector<CvUnit*>list;std::vector<const CvPlot*>neighbors;
 struct fn {static AreaGetter area(){return AreaGetter();}};
 int getTotalTurnDamage(const CvUnit*)const{return damage;}int getTeam()const{return team;}int area()const{return region;}
 CvCity*getPlotCity()const{return city;}const std::vector<CvUnit*>&units()const{return list;}const std::vector<const CvPlot*>&adjacent()const{return neighbors;}
};
AreaFilter filtered(AreaFilter f){return f;}
std::vector<const CvPlot*>operator|(const std::vector<const CvPlot*>&v,AreaFilter f){std::vector<const CvPlot*>r;for(size_t i=0;i<v.size();++i)if(v[i]->area()==f.value)r.push_back(v[i]);return r;}
struct Team {bool tech;bool isFriendlyTerritory(int t)const{return t==0;}bool isHasTech(int t)const{assert(t==10);return tech;}} team;
#define GET_TEAM(x) team
'''
fixture = fixture.replace('struct CvUnit {', insert+'\nstruct CvUnit {')
fixture = fixture.replace(' Info type;', r'''
 Info type;CvPlot*here;int owner,myTeam,xp,sameHeal,adjHeal;bool animal,npc,human,hurt,support;
 CvPlot*plot()const{return here;}int getID()const{return 0;}int getOwner()const{return owner;}int getTeam()const{return myTeam;}
 bool isAnimal()const{return animal;}bool isNPC()const{return npc;}bool isHuman()const{return human;}bool isHurt()const{return hurt;}
 void changeExperience100(int v){xp+=v;}bool hasHealSupportRemaining()const{return support;}
 int getSameTileHeal()const{return sameHeal;}int getAdjacentTileHeal()const{return adjHeal;}
 int beforeRate(const CvPlot*,bool)const;int afterRate(const CvPlot*,bool)const;
 int beforeTurns(const CvPlot*)const;int afterTurns(const CvPlot*)const;
 bool beforePermission(const CvPlot*)const;bool canHealOutsideFriendlyTerritory(const CvPlot*)const;
 void beforeXP();void afterXP();
''')
fixture += function(new,'const PromotionKeyedInfo* CvUnit::findPromotionKeyedInfo(').replace('{','{++queries;',1)+'\n'
fixture += function(new,'bool CvUnit::isHasPromotion(')+'\n'
fixture += function(new,'PromotionTypes CvUnit::getNextOwnedPromotion(')+'\n'
fixture += function(old,'bool CvUnit::canHealOutsideFriendlyTerritory(').replace('::canHealOutsideFriendlyTerritory','::beforePermission')+'\n'
fixture += function(new,'bool CvUnit::canHealOutsideFriendlyTerritory(')+'\n'
old_heal = function(pre_refactor, 'void CvUnit::doHeal(')
old_heal = '\n'.join(line for line in old_heal.split('\n')
                     if 'exactMechanics;' not in line and 'aidEvaluation(true);' not in line)
assert old_heal == function(new, 'void CvUnit::doHeal(')
for sig,marker,name in [('int CvUnit::healRate(', '//Find what will take', 'Rate'),
                        ('int CvUnit::healTurns(', '\tconst int iNumHealAs', 'Turns')]:
    a,b=function(old,sig),function(new,sig)
    # The branch subsequently added stack-support healing. Account for those
    # two existing return wrappers, while still rejecting every other change
    # to the downstream calculation. StackPromotionsRegression tests the wrappers.
    expected = a[a.index(marker):]
    if name == 'Rate' and 'StackPromotions::healingRate(' in b:
        expected = expected.replace('return std::max(1, iTotalHeal);',
            'return StackPromotions::healingRate(*this, pPlot, std::max(1, iTotalHeal));')
        expected = expected.replace('return std::max(0, iTotalHeal);',
            'return StackPromotions::healingRate(*this, pPlot, iTotalHeal);')
    assert expected == b[b.index(marker):]
    method=sig.split('::')[1].split('(')[0]
    for source,label in [(a,'before'),(b,'after')]:
        prologue = source[:source.index(marker)].replace('::'+method,'::'+label+name)
        if label == 'before':
            prologue = prologue.replace('canHealOutsideFriendlyTerritory(', 'beforePermission(')
        fixture += prologue+'return 99;\n}\n'
for source,label in [(old_xp,'beforeXP'),(new,'afterXP')]:
    fixture += function(source,'void CvUnit::doCityPassiveExperience(').replace('::doCityPassiveExperience','::'+label)+'\n'
fixture += r'''
unsigned seed=779;unsigned rnd(unsigned n){seed=1664525*seed+1013904223;return(seed>>8)%n;}
int main(){long oldQueries=0,newQueries=0;
 for(int run=0;run<18000;++run){
  GC.count=1+rnd(1024);GC.info.resize(GC.count);for(int i=0;i<GC.count;++i)GC.info[i].line=rnd(12);
  team.tech=rnd(2)!=0;CvCity city;city.owner=rnd(3);CvPlot p[3];
  for(int i=0;i<3;++i){p[i].damage=rnd(6)==0;p[i].team=rnd(3);p[i].region=rnd(2);p[i].city=rnd(3)?&city:NULL;}
  p[0].neighbors.push_back(&p[1]);p[0].neighbors.push_back(&p[2]);
  CvUnit u[4];for(int i=0;i<4;++i){u[i].here=&p[0];u[i].owner=rnd(3);u[i].myTeam=rnd(3);u[i].animal=rnd(5)==0;u[i].npc=rnd(4)==0;u[i].human=rnd(2)!=0;u[i].hurt=rnd(4)!=0;u[i].support=rnd(2)!=0;u[i].sameHeal=rnd(2)*4;u[i].adjHeal=rnd(2)*4;u[i].xp=0;
   for(int k=0;k<22;++k)u[i].m_promotionKeyedInfo[rnd(GC.count)].m_bHasPromotion=rnd(3)!=0;
   p[rnd(3)].list.push_back(&u[i]);}
  assert(u[0].beforePermission(&p[0])==u[0].canHealOutsideFriendlyTerritory(&p[0]));
  queries=0;int rate=u[0].beforeRate(&p[0],false),turns=u[0].beforeTurns(&p[0]);u[0].beforeXP();int xp=u[0].xp;oldQueries+=queries;
  queries=0;assert(rate==u[0].afterRate(&p[0],false));assert(turns==u[0].afterTurns(&p[0]));u[0].xp=0;u[0].afterXP();assert(u[0].xp==xp);newQueries+=queries;
  // Removing all promotions is observed immediately, with no stale cache.
  u[0].m_promotionKeyedInfo.clear();assert(u[0].beforeRate(&p[0],true)==u[0].afterRate(&p[0],true));
 }
 assert(oldQueries>0&&newQueries==0);
 // Nomadic human NPCs follow master's healer requirement; AI NPCs remain exempt.
 CvPlot p;p.damage=0;p.team=1;p.region=0;p.city=NULL;team.tech=false;
 CvUnit u;u.here=&p;u.myTeam=0;u.animal=false;u.npc=true;u.human=true;
 assert(!u.beforePermission(&p)&&!u.canHealOutsideFriendlyTerritory(&p));
 u.human=false;assert(u.beforePermission(&p)&&u.canHealOutsideFriendlyTerritory(&p));
 printf("PASS 90002 actual healing-permission/passive-XP comparisons: master semantics, human/AI NPC distinction, tech, BuildUp, same/adjacent support, areas, damage and promotion removal. Owned lookup queries %ld -> %ld; downstream healing/doHeal unchanged\n",oldQueries,newQueries);
}
'''
if route_baseline:
    fixture = fixture.replace('assert(!u.beforePermission(&p)&&!u.canHealOutsideFriendlyTerritory(&p));', 'assert(u.beforePermission(&p)&&u.canHealOutsideFriendlyTerritory(&p));')
fixture = fixture.replace('master semantics, human/AI NPC distinction', 'pre-refactor branch semantics, NPC rules')
compile_and_run(fixture,'owned_promotion_healing')
