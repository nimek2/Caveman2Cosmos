"""Actual unit-choice cache read/store policy, including intended AI expiry."""
import subprocess
from NativeRegression import ROOT,function,compile_and_run
old=subprocess.check_output(['git','show','43fc6aede:Sources/CvCityAI.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvCityAI.cpp').read_text(encoding='latin1')
code=r'''
#include <cassert>
#include <cstdio>
#include <map>
#define LOG_CITY_BLOCK(level,...)
enum{NO_UNIT=-1,NO_PROPERTY=-1,UNITAI_CITY_DEFENSE=7};typedef int UnitTypes;
struct UnitValueInfo{int eUnit,iValue,iTurn;UnitValueInfo():eUnit(NO_UNIT),iValue(0),iTurn(-1){}};
struct CvUnitSelectionCriteria{bool m_bNoNegativeProperties,m_bIgnoreGrowth;int m_eProperty;};
struct Game{int turn;int getGameTurn()const{return turn;}};
struct Globals{Game game;const Game&getGame()const{return game;}} GC;
struct Player{}player;
struct UnitChoiceGrowth{template<class C,class P,class Counter>bool get(const C&,const P&,bool,Counter){return false;}};
void OutputDebugString(const char*){}
struct CvCityAI{
 std::map<int,UnitValueInfo>m_bestUnits;int available,scans;
 CvCityAI():available(NO_UNIT),scans(0){}
 bool isFoodProduction(int)const{return false;}
 int AI_countGoodTiles(bool,bool,int,bool)const{return 0;}
 bool AI_meetsUnitSelectionCriteria(int,const CvUnitSelectionCriteria*)const{return true;}
 bool canTrain(int unit)const{return unit!=NO_UNIT&&unit==available;}
 int before(bool,bool);int after(bool,bool);
};
'''
for text,name in ((old,'before'),(new,'after')):
    method=function(text,'UnitTypes CvCityAI::AI_bestUnitAI(')
    hit=function(method,'if (itr != m_bestUnits.end())')
    store=function(method,'if (!bGrowMore && !bAsync)')
    code+='int CvCityAI::'+name+'(bool bAsync,bool negative){int cacheKey=0,iBestValue=0,eBestUnit=NO_UNIT,eUnitAI=0;bool bGrowMore=false;static const bool lazyUnitGrowth=true;UnitChoiceGrowth growth;CvUnitSelectionCriteria tempCriteria={negative,false,NO_PROPERTY};const CvUnitSelectionCriteria* criteria=&tempCriteria;std::map<int,UnitValueInfo>::const_iterator itr=m_bestUnits.find(cacheKey);'+hit+'++scans;eBestUnit=available;iBestValue=available==NO_UNIT?0:100;'+store+'return eBestUnit;}\n'
code+=r'''
int main(){int oldScans=0,newScans=0;
 for(int turn=0;turn<1000;++turn){GC.game.turn=turn;CvCityAI a,b;
  for(int q=0;q<30;++q){assert(a.before(false,false)==NO_UNIT);assert(b.after(false,false)==NO_UNIT);}
  assert(a.scans==30&&b.scans==1);oldScans+=a.scans;newScans+=b.scans;
  // Explicit policy: newly available options can wait until the next turn.
  a.available=b.available=8;assert(a.before(false,false)==8);assert(b.after(false,false)==NO_UNIT);
  ++GC.game.turn;assert(b.after(false,false)==8);int scans=b.scans;
  for(int q=0;q<30;++q)assert(b.after(false,false)==8);assert(b.scans==scans);
  // A rejected positive choice replaces its old map entry, preserving warm reuse.
  b.available=9;assert(b.after(false,false)==9);scans=b.scans;
  for(int q=0;q<30;++q)assert(b.after(false,false)==9);assert(b.scans==scans);
  b.m_bestUnits.clear();b.available=NO_UNIT;assert(b.after(false,false)==NO_UNIT);
  b.available=10;assert(b.after(true,false)==10);assert(b.after(false,true)==10);
  b.m_bestUnits.clear();assert(b.after(false,false)==10);
 }
 printf("PASS bounded negative unit choices: 1000 turns, same-turn expiry policy, next-turn availability, cache clear, async/property fallback and replacement of invalid positives; repeated empty scans %d -> %d\n",oldScans,newScans);
}
'''
assert 'm_bestUnits.clear()' in function(new,'void CvCityAI::AI_reset()')
assert 'm_bestUnits.clear()' in function(new,'void CvCityAI::AI_preUnitTurn()')
compile_and_run(code,'negative_unit_choice')
