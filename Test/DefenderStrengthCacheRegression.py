"""Run the actual combat formulas with counted, opponent-dependent maximums."""
import subprocess
from NativeRegression import ROOT, compile_and_run, function

unit = (ROOT / 'Sources/CvUnit.cpp').read_text(encoding='latin1')
old = subprocess.check_output(['git', 'show', '7aa8976ac:Sources/CvUnit.cpp'], cwd=ROOT).decode('latin1')
ai = (ROOT / 'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
old_ai = subprocess.check_output(['git', 'show', '7aa8976ac:Sources/CvUnitAI.cpp'], cwd=ROOT).decode('latin1')

source = r'''
#include <algorithm>
#include <vector>
#include <cstdio>
#include <cassert>
#include <climits>
#include "DefenderStrengthCache.h"
#include "CombatDisplayQuery.h"
__declspec(thread) bool CombatDisplayQuery::s_active = false;
namespace StackPromotions {
    bool exact = false;
    bool detailed() {return exact;}
}
#define PROFILE_EXTRA_FUNC()
#define PROFILE_FUNC()
#ifdef NDEBUG
#error This test requires assertions
#endif
#define FAssert(x) assert(x)
#define GET_PLAYER(x) GC
#define foreach_(decl,seq) for(decl : seq)
enum {GAMEOPTION_COMBAT_SURROUND_DESTROY, DOMAIN_AIR=1, NO_UNIT=-1};
const int MAX_INT=INT_MAX;
struct Globals {
    bool surround;
    Globals& getGame(){return *this;}
    bool isOption(int)const{return surround;}
    int getCOMBAT_DAMAGE()const{return 20;}
    int getCOMBAT_DIE_SIDES()const{return 1000;}
    int getWinsVsBarbs()const{return 0;}
    int getHandicapType()const{return 0;}
    Globals& getHandicapInfo(int){return *this;}
    int getFreeWinsVsBarbs()const{return 0;}
    int AI_getAttackOddsChange()const{return 2;}
} GC;
int range(int v,int lo,int hi){return std::max(lo,std::min(hi,v));}
struct CvPlot {int bonus;};
struct CombatDetails {int maximum;};
class CvUnit;
namespace WorldTurn {
    struct CombatPlan {
        struct Side {
            int power;
            int strength(const CvPlot*,const CvUnit*,int&,CombatDetails*)const {
                assert(false); return 0; // This fixture evaluates normal forecasts.
            }
        } a,d;
    };
}
int calls;
bool isWorldUnit(int id){return id==1;}
class CvUnit {
public:
    const CvPlot* tile;
    int hp,base,round,kind;
    const CvPlot* plot()const{return tile;}
    int getHP()const{return hp;}
    int getMaxHP()const{return 120;}
    int currentStrAdjperRndTotal()const{return round;}
    int maxCombatStr(const CvPlot* p,const CvUnit* a,CombatDetails* d=NULL,bool surrounded=true)const {
        ++calls;
        int strength=base+(p?p->bonus:0)+(a?a->kind*23:0)+(StackPromotions::exact?13:0);
        // Positional support is constant while predicted HP changes.
        if(GC.surround && surrounded && a) strength+=17;
        if(d)d->maximum=strength;
        return strength;
    }
    int getDomainType()const{return kind==4?DOMAIN_AIR:0;}
    int airCurrCombatStr(const CvUnit*)const{return base*hp/120;}
    void AI_setPredictedHitPoints(int v){hp=v;}
    int combatLimit(const CvUnit*)const{return 120;}
    int earlyWithdrawTotal()const{return 5;}
    int fortifyRepelModifier()const{return 12;}
    int overrunTotal()const{return 3;}
    int repelTotal()const{return 0;}
    int unyieldingTotal()const{return 0;}
    int knockbackRetriesTotal()const{return 1;}
    int knockbackVSOpponentProbTotal(const CvUnit*)const{return 1;}
    int pursuitVSOpponentProbTotal(const CvUnit*)const{return 5;}
    int withdrawVSOpponentProbTotal(const CvUnit*,const CvPlot*)const{return 15;}
    int AI_attackOddsAtPlotInternal(const CvPlot*,CvUnit*,bool,bool);
    int oldOdds(const CvPlot*,CvUnit*,bool,bool);
    int getDamage()const{return getMaxHP()-hp;}
    int airCombatLimit(const CvUnit*)const{return 100;}
    bool isAnimal()const{return false;}
    bool canCoexistWithAttacker(const CvUnit&)const{return false;}
    bool canAttack(const CvUnit&)const{return true;}
    bool canDefend()const{return true;}
    bool isHurt()const{return hp<getMaxHP();}
    int getUnitType()const{return kind;}
    bool immuneToFirstStrikes()const{return kind==3;}
    int firstStrikes()const{return kind%3;}
    int chanceFirstStrikes()const{return 1;}
    int collateralDamage()const{return 0;}
    int currInterceptionProbability()const{return 0;}
    int assetValueTotal()const{return 100;}
    void getCargoUnits(std::vector<CvUnit*>&)const{}
    int getLeaderUnitType()const{return NO_UNIT;}
    int tauntTotal()const{return kind;}
    bool isTargetOf(const CvUnit&)const{return false;}
    int getCombatPowerShots()const{return kind%2;}
    int powerShotCombatModifierTotal()const{return 10;}
    int powerShotPunctureModifierTotal()const{return 5;}
    int damageModifierTotal()const{return 12;}
    int armorVSOpponentProbTotal(const CvUnit*)const{return 30;}
    int punctureVSOpponentProbTotal(const CvUnit*)const{return 12;}
    bool isNPC()const{return false;}
    int currCombatStrFromMax(int)const;
    int currCombatStr(const CvPlot*,const CvUnit*,CombatDetails* =NULL,bool=true)const;
    int currCombatStrAndFirepower(const CvPlot*,const CvUnit*,int&,CombatDetails* =NULL)const;
    int currFirepower(const CvPlot*,const CvUnit*)const;
    int oldFirepower(const CvPlot*,const CvUnit*)const;
    int defenderValue(const CvUnit*)const;
    int oldValue(const CvUnit*)const;
    void getDefenderCombatValues(const CvUnit&,const CvPlot*,int,int,int&,int&,int&,int&,CombatDetails*,const CvUnit*,const WorldTurn::CombatPlan* = NULL)const;
    void oldValues(const CvUnit&,const CvPlot*,int,int,int&,int&,int&,int&,CombatDetails*,const CvUnit*)const;
};
'''
source += unit[unit.index('__declspec(thread) DefenderStrengthCache*'):unit.index('// this normalizes str by firepower')]
source += 'typedef CvUnit CvUnitAI;\n'
sig = 'int CvUnitAI::AI_attackOddsAtPlotInternal('
source += function(ai, sig) + '\n'
source += function(old_ai, sig).replace('AI_attackOddsAtPlotInternal','oldOdds').replace(
    'currFirepower','oldFirepower').replace('getDefenderCombatValues','oldValues') + '\n'
for sig in ['int CvUnit::currCombatStrFromMax(', 'int CvUnit::currCombatStr(',
            'int CvUnit::defenderValue(', 'void CvUnit::getDefenderCombatValues(']:
    source += function(unit, sig) + '\n'
for sig in ['int CvUnit::currFirepower(', 'int CvUnit::defenderValue(', 'void CvUnit::getDefenderCombatValues(']:
    source += function(old, sig).replace('currFirepower','oldFirepower').replace(
        'defenderValue','oldValue').replace('getDefenderCombatValues','oldValues') + '\n'

source += r'''
int main(){
    CvPlot plot={15},other={24};
    CvUnit a={&other,120,841,0,2}, b={&other,120,820,0,3}, d={&plot,120,757,0,1};
    int checks=0;
    for(int enabled=0;enabled<2;++enabled) for(int sad=0;sad<2;++sad){
        GC.surround=sad;
        DefenderStrengthCache scope(&plot,enabled);
        int oldCalls=0,newCalls=0;
        for(int h=120;h>=-1;--h){
            d.hp=h<0?120:h;
            a.hp=120-d.hp/3;
            d.round=h%17-8;
            int odds,strength,ours,theirs,refOdds,refStrength,refOurs,refTheirs;
            calls=0;
            int refScore=d.oldValue(&a);
            a.oldValues(d,&plot,803,809,refOdds,refStrength,refOurs,refTheirs,NULL,&d);
            oldCalls+=calls;
            calls=0;
            int score=d.defenderValue(&a);
            a.getDefenderCombatValues(d,&plot,803,809,odds,strength,ours,theirs,NULL,&d);
            newCalls+=calls;
            assert(score==refScore && strength==refStrength && odds==refOdds && ours==refOurs && theirs==refTheirs);
            ++checks;
        }
        assert(oldCalls==488 && newCalls==(enabled?1:244));
#ifdef _WIN64
        printf("scope=%d surround=%d calls=%d -> %d\n",enabled,sad,oldCalls,newCalls);
#endif
    }
    GC.surround=false;
    {
        DefenderStrengthCache outer(&plot,true);
        int fp;
        calls=0;
        int raw=d.currCombatStrAndFirepower(&plot,&a,fp);
        assert(calls==1);
        assert(raw==d.currCombatStr(&plot,&a) && fp==d.oldFirepower(&plot,&a));
        int first=d.defenderValue(&a);
        assert(first==d.oldValue(&a));
        assert(d.defenderValue(&b)==d.oldValue(&b));
        StackPromotions::exact=true;
        assert(d.defenderValue(&a)==d.oldValue(&a) && d.defenderValue(&a)!=first);
        calls=0;
        CombatDetails info={0};
        d.currCombatStrAndFirepower(&plot,&a,fp,&info);
        assert(info.maximum>0 && calls==1);
        d.currCombatStrAndFirepower(&other,&a,fp);
        d.currCombatStrAndFirepower(&other,&a,fp);
        assert(calls==3);
        { CombatDisplayQuery display; d.defenderValue(&a); d.defenderValue(&a); }
        assert(calls==5);
        { DefenderStrengthCache inner(&plot,false); d.defenderValue(&a); d.defenderValue(&a); }
        assert(calls==7);
        d.defenderValue(&a);
        assert(calls==7);
        CvUnit attackers[1025];
        for(int pass=0;pass<2;++pass)for(int i=0;i<1025;++i){
            attackers[i]=a;
            attackers[i].kind=i;
            assert(d.defenderValue(&attackers[i])==d.oldValue(&attackers[i]));
            ++checks;
        }
    }
    d.base+=200;
    calls=0;
    int fresh=d.defenderValue(&a);
    assert(calls==1 && fresh==d.oldValue(&a));
    assert(checks==2538);
    for(int sad=0;sad<2;++sad)for(int kind=0;kind<=4;++kind){
        GC.surround=sad;
        a.kind=kind;
        DefenderStrengthCache forecast(&plot,true);
        for(int h=1;h<=120;++h)for(int flags=0;flags<4;++flags){
            a.hp=1+(h*13)%120;
            d.hp=h;
            CvUnit ra=a,rd=d;
            int expected=ra.oldOdds(&plot,&rd,flags&1,flags&2);
            int actual=a.AI_attackOddsAtPlotInternal(&plot,&d,flags&1,flags&2);
            assert(actual==expected && a.hp==ra.hp && d.hp==rd.hp);
            ++checks;
        }
    }
    assert(checks==7338);
    puts("PASS 2538 score and combat comparisons plus 4800 odds and predicted HP comparisons");
}
'''
for arch in ('x86','x64'):
    compile_and_run(source, 'defender_strength_cache_' + arch, arch)
