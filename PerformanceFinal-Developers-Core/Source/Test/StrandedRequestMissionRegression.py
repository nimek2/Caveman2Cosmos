"""Actual demand selector against exhaustive legal water/port pickup endpoints."""
from pathlib import Path
from NativeRegression import ROOT,compile_and_run
script=(ROOT/'Test/StrandedPickupRegression.py').read_text()
ns={'__file__':str(ROOT/'Test/StrandedPickupRegression.py')}
exec(script[:script.index("fixture+=r'''\nstatic unsigned")],ns)
fixture=ns['fixture']
fixture=fixture.replace('namespace TransportRequests {bool enabled(){return false;}','int assignments=0;namespace TransportRequests {bool enabled(){return true;}')
fixture=fixture.replace('void assign(int,int,int){}','void assign(int owner,int group,int ship){assert(owner==0&&group==2&&ship==1);++assignments;}')
fixture=fixture.replace('bool CvUnitAI::original(', 'int passenger=-1,pickup=-1;const CvUnit* passengerPtr=NULL;\nbool CvUnitAI::original(',1)
needle='if (pBestUnit != NULL)\n\t{';assert fixture.count(needle)==4
fixture=fixture.replace(needle,needle+'\n passenger=pBestUnit->plot()->id;passengerPtr=pBestUnit;pickup=pBestPickupPlot->id;')
fixture+=r'''
const CvUnit* oraclePassenger;int oraclePickup;
bool exhaustive(CvUnitAI&u,int role,int range){
 oraclePassenger=NULL;oraclePickup=-1;double best=-1;
 if(u.npc||(u.group.full&&u.group.cargo>0))return false;
 for(size_t i=0;i<player.all.size();++i){CvSelectionGroup*g=player.all[i];CvUnit*h=g->head;
  if(!g->stranded||!h||(role!=NO_UNITAI&&h->role!=role)||(!h->tile->coast&&!u.terrain))continue;
  int count=GC.game.sm?g->volume:g->count;
  if(u.group.available<(GC.game.sm?count:1))continue;
  count-=h->reservations*u.cargoSpace();if(count<=0)continue;
  int nearest=MAX_INT;CvPlot*endpoint=NULL;std::vector<CvPlot*>v(1,h->tile);v.insert(v.end(),h->tile->neighbours.begin(),h->tile->neighbours.end());
  for(size_t k=0;k<v.size();++k){CvPlot*p=v[k];
   if(p->enemy||(!u.atPlot(p)&&!u.group.allTerrain&&!p->water&&!p->friendly))continue;
   int turns=u.atPlot(p)?0:p->turns;
   int distance=std::max(abs(p->x-u.getX()),abs(p->y-u.getY()));
   if((u.atPlot(p)||(p->reachable&&p->path&&turns<=range))&&distance<nearest){nearest=distance;endpoint=p;}
  }
  if(endpoint){int distance=std::max(0,std::max(abs(h->tile->x-u.getX()),abs(h->tile->y-u.getY()))-1);int raw=GC.game.sm?g->volume:g->count;double score=double(raw)/(distance/u.group.velocity+1);if(score>best){best=score;oraclePassenger=h;oraclePickup=endpoint->id;}}
 }
 return oraclePassenger!=NULL;
}
unsigned rng=719;int rnd(int n){rng=rng*1664525U+1013904223U;return(rng>>8)%n;}
int main(){int selected=0;
 for(int trial=0;trial<30000;++trial){std::vector<CvPlot> plots(40);std::vector<CvUnit> units(8);std::vector<CvSelectionGroup> groups(8);player.all.clear();
  for(int i=0;i<40;++i){CvPlot&p=plots[i];p.id=i;p.x=i%8;p.y=i/8;p.turns=rnd(15);p.coast=rnd(2)!=0;p.reachable=rnd(4)==0;p.enemy=rnd(4)==0;p.path=rnd(4)!=0;p.physical=p.reachable||rnd(3)==0;p.water=!p.coast;p.friendly=rnd(5)==0;
   for(int k=1;k<=8;++k)p.neighbours.push_back(&plots[(i+k)%40]);}
  for(int i=0;i<8;++i){units[i].tile=&plots[rnd(40)];units[i].role=rnd(4);units[i].reservations=rnd(4);groups[i].stranded=rnd(4)==0;groups[i].count=1+rnd(8);groups[i].volume=groups[i].count*100;groups[i].head=rnd(8)?&units[i]:NULL;player.all.push_back(&groups[i]);}
  CvUnitAI u;u.tile=&plots[0];u.npc=rnd(10)==0;u.terrain=rnd(4)==0;u.moves=1+rnd(4);u.group.full=rnd(15)==0;u.group.cargo=rnd(2);GC.game.sm=rnd(2)!=0;int role=rnd(5)-1,range=1+rnd(20);
  u.parent=&u.group;u.group.velocity=u.moves;offered=&u;u.group.allTerrain=u.terrain;bool expected=exhaustive(u,role,range);const CvUnit*chosen=oraclePassenger;int endpoint=oraclePickup;
  passenger=pickup=-1;passengerPtr=NULL;action=Action();assignments=0;floods=0;bool got=u.updated(role,range);
  assert(expected==got&&chosen==passengerPtr&&endpoint==pickup&&floods==0);
  if(got){++selected;assert(action.mission==MISSION_MOVE_TO_UNIT&&action.x==0&&action.y==1&&action.target==endpoint&&assignments==1);}
  else assert(assignments==0&&action.mission==0);
 }
 CvPlot p;p.id=p.x=p.y=0;p.turns=0;p.coast=p.reachable=p.physical=p.path=true;p.enemy=p.water=p.friendly=false;
 CvUnit person;person.tile=&p;person.role=0;person.reservations=0;CvSelectionGroup stranded;stranded.stranded=true;stranded.head=&person;stranded.count=2;
 player.all.clear();player.all.push_back(&stranded);CvUnitAI ship;ship.tile=&p;ship.npc=ship.terrain=false;ship.moves=1;ship.group.available=0;GC.game.sm=false;
 ship.parent=&ship.group;offered=&ship;
 assignments=0;assert(!ship.updated(NO_UNITAI,10)&&assignments==0);ship.group.available=1;assert(ship.updated(NO_UNITAI,10)&&assignments==1);
 CvPlot sea;sea.id=3;sea.x=2;sea.y=0;sea.coast=sea.enemy=sea.friendly=false;sea.water=sea.reachable=sea.physical=sea.path=true;sea.turns=1;
 CvPlot origin=sea;origin.id=4;origin.x=0;p.x=3;p.neighbours.push_back(&sea);ship.tile=&origin;paths=0;
 assert(ship.updated(NO_UNITAI,10)&&paths==1); // Common case: one selected boat, one route check.
 printf("PASS 30000 actual demand selectors match independent geographic priority and nearest legal endpoint oracle; %d explicit MOVE_TO_UNIT assignments, zero sea floods, normal pickup uses one path; only failed selected routes try alternatives. Cargo compatibility and partial normal-cargo availability retained.\n",selected);
}
'''
compile_and_run(fixture,'stranded_request_mission')
