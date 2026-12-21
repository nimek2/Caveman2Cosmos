"""Keep the previous bombard target only among equally best legal choices."""
from NativeRegression import ROOT,function,compile_and_run
from NavalBombardSupportRegression import fixture

body=function((ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1'),'bool CvUnitAI::AI_seaBombardRange(')
assert body.count('iValue == iBestValue && pLoopPlot == pPreviousBombardPlot')==2
oldmain=fixture.index('int main(){')
fixture=fixture[:oldmain]+r'''
int main(){int retained=0,better=0;
 CvPlot plots[24];CvCity cities[24];CvUnitAI unit;
 for(int trial=0;trial<40000;++trial){plotSet.tiles.clear();
  for(int i=0;i<24;++i){plots[i].id=i;plots[i].city=&cities[i];plots[i].enemy=next()%5!=0;
   plots[i].reachable=next()%4!=0;plots[i].exposed=next()%3==0;plots[i].turns=next()%9;plots[i].remaining=next()%501;
   cities[i].p=&plots[i];cities[i].damage=next()%120;cities[i].missions=next()%4;
   cities[i].attackers=next()%4;plotSet.tiles.push_back(&plots[i]);}
  const int previous=next()%24;unit.group.mission=MISSIONAI_BLOCKADE;unit.group.previous=&plots[previous];
  Result current=unit.newPass();
  // Legacy strict-first ranking with only the previous candidate moved first
  // is an independent oracle for the desired tie rule, including unsafe goals.
  plotSet.tiles.erase(plotSet.tiles.begin()+previous);plotSet.tiles.insert(plotSet.tiles.begin(),&plots[previous]);
  Result expected=unit.oldPass();
  assert(current.target==expected.target&&current.score==expected.score);
  if(current.target==previous)++retained;else if(current.target>=0)++better;
 }
 assert(retained>0&&better>retained);
 printf("PASS 40000 actual bombard selections: previous target wins exact safe ties, stronger goals still win, invalid/unsafe goals rejected; retained %d other %d\n",retained,better);
}
'''
compile_and_run(fixture,'naval_bombard_tie')
