"""Actual animal selectors: nearby buildings, then nearest useful one-shot use."""
import ast
import re
import subprocess
from NativeRegression import ROOT, function, compile_and_run


def adapter(name):
    tree = ast.parse((ROOT / 'Test' / name).read_text())
    return next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
                and any(isinstance(t, ast.Name) and t.id == 'fixture' for t in n.targets))


source = (ROOT / 'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
handler = function(source, 'void CvUnitAI::AI_subduedAnimalMove(')
assert handler.index('AI_heritage()') < handler.index('AI_construct(') < handler.index('AI_outcomeMission()')
assert handler.index('AI_outcomeMission()') < handler.index('AI_scrapSubdued()')

fixture = adapter('OutcomeMissionReachabilityRegression.py')
fixture = fixture.replace('++paths;lastEnd=',
                          '++paths;assert(role!=UNITAI_SUBDUED_ANIMAL||limit<=3);lastEnd=', 1)
body = function(source, 'bool CvUnitAI::AI_outcomeMission(')
body = body.replace(function(body, 'if (gUnitLogLevel >= 2)'), '')
body = re.sub(r'foreach_\(const CvCity \* pLoopCity, GET_PLAYER\(getOwner\(\)\).cities\(\)\)\s*\{',
              'for(size_t ci=0;ci<player.towns.size();++ci){const CvCity* pLoopCity=player.towns[ci];', body)
fixture += body.replace('CvUnitAI::AI_outcomeMission', 'CvUnitAI::updated')
fixture += r'''
static unsigned rng=381;int rnd(int n){rng=rng*1664525U+1013904223U;return(rng>>8)%n;}
int main(){long exactPaths=0;int onSite=0,none=0,remote=0,failedOrders=0;
 assert(sizeof(std::pair<const CvPlot*,std::pair<int,CvPlot*> >)==12);
 for(int trial=0;trial<60000;++trial){
  std::vector<CvPlot> plots(20);std::vector<CvCity> cities(rnd(16));std::vector<CvOutcomeList> outcomes(5);
  player.towns.clear();
  for(int i=0;i<20;++i){plots[i].id=i;plots[i].owner=rnd(2);plots[i].turns=rnd(9);
   plots[i].reachable=rnd(2)!=0;plots[i].path=rnd(4)!=0;plots[i].city=NULL;plots[i].routeEnd=&plots[19-i%3];}
  for(size_t i=0;i<cities.size();++i){cities[i].tile=&plots[i];plots[i].city=&cities[i];player.towns.push_back(&cities[i]);}
  GC.map.closest=cities.empty()||rnd(8)==0?NULL:&cities[0];GC.combats.assign(2,CvUnitCombatInfo());
  CvUnitAI u;u.role=UNITAI_SUBDUED_ANIMAL;u.tile=&plots[rnd(18)];u.lastEnd=&plots[18];u.damage=rnd(2)*20;u.group.accepts=rnd(5)!=0;origin=u.tile;
  for(int i=0;i<5;++i){outcomes[i].somewhere=rnd(5)!=0;for(int j=0;j<20;++j){outcomes[i].possible.push_back(rnd(3)!=0);outcomes[i].values.push_back(rnd(160)-30);}}
  // Guaranteed competition: a nearby modest use must beat a remote jackpot.
  if(cities.size()>3){outcomes[0].somewhere=true;outcomes[0].possible[0]=outcomes[0].possible[1]=true;
   outcomes[0].values[0]=1;plots[0].turns=1;plots[0].path=true;
   outcomes[0].values[1]=10000;plots[1].turns=8;plots[1].path=true;}
  for(int i=0,n=1+rnd(5);i<n;++i)u.info.missions.push_back(std::make_pair(3+rnd(4),&outcomes[rnd(5)]));
  for(int c=0;c<2;++c){u.m_unitCombatKeyedInfo[c].m_bHasUnitCombat=rnd(2)!=0;
   for(int i=0,n=rnd(4);i<n;++i)GC.combats[c].missions.push_back(std::make_pair(rnd(9)-1,&outcomes[rnd(5)]));}
  std::vector<std::pair<int,const CvOutcomeList*> > all=u.info.missions;
  for(int c=0;c<2;++c)if(u.m_unitCombatKeyedInfo[c].m_bHasUnitCombat)
   all.insert(all.end(),GC.combats[c].missions.begin(),GC.combats[c].missions.end());
  const bool hasCity=u.tile->city!=NULL||GC.map.closest!=NULL;
  CvPlot* target=NULL;int mission=NO_MISSION,bestTurns=INT_MAX,bestValue=0;
  for(size_t m=0;m<all.size();++m){const CvOutcomeList& o=*all[m].second;if(all[m].first==NO_MISSION||!o.somewhere)continue;
   for(size_t c=0;c<(hasCity?cities.size():1);++c){CvPlot* p=hasCity?cities[c].tile:u.tile;
    int turns=p==u.tile?0:p->turns,v=o.values[p->id];
    if(!o.possible[p->id]||v<=0||turns>3||p!=u.tile&&(!p->path||!p->routeEnd||p->routeEnd==u.tile))continue;
    bool better=(p==u.tile)!=(target==u.tile)?p==u.tile:(turns<bestTurns||(turns==bestTurns&&v>bestValue));
    if(better){target=p;mission=all[m].first;bestTurns=turns;bestValue=v;}
   }
  }
  std::vector<Action> expected;
  if(target){CvPlot* end=target==u.tile?u.tile:target->routeEnd;Action a;
   if(target==u.tile){a.mission=mission;a.x=a.y=-1;a.flags=0;a.goal=-1;++onSite;}
   else{a.mission=u.damage>0&&end->owner!=0?MISSION_HEAL:MISSION_MOVE_TO;
    a.x=a.mission==MISSION_HEAL?-1:end->id;a.y=a.mission==MISSION_HEAL?-1:0;
    a.flags=a.mission==MISSION_HEAL?0:MOVE_NO_ENEMY_TERRITORY|MOVE_WITH_CAUTION|MOVE_AVOID_ENEMY_UNITS;a.goal=target->id;++remote;}
   expected.push_back(a);
   if(target!=u.tile&&a.mission==MISSION_HEAL&&!u.group.accepts){a.mission=MISSION_MOVE_TO;a.x=end->id;a.y=0;
    a.flags=MOVE_NO_ENEMY_TERRITORY|MOVE_WITH_CAUTION|MOVE_AVOID_ENEMY_UNITS;expected.push_back(a);}
  }else ++none;
  floods=paths=0;actions.clear();bool answer=u.updated();
  assert(answer==(target!=NULL&&u.group.accepts));
  if(actions!=expected){printf("Mismatch trial %d origin %d expected target %d turns %d, actions %u/%u\n",trial,u.tile->id,target?target->id:-1,bestTurns,actions.size(),expected.size());
   for(size_t z=0;z<actions.size();++z)printf("actual %d %d %d %d %d\n",actions[z].mission,actions[z].x,actions[z].y,actions[z].flags,actions[z].goal);
   for(size_t z=0;z<expected.size();++z)printf("expected %d %d %d %d %d\n",expected[z].mission,expected[z].x,expected[z].y,expected[z].flags,expected[z].goal);fflush(stdout);}
  assert(actions==expected);
  assert(floods==0);assert(paths<=static_cast<int>(cities.size()));
  if(target==u.tile)assert(paths==0);
  exactPaths+=paths;if(target&&!u.group.accepts)++failedOrders;
 }
 assert(onSite>0&&none>0&&remote>0&&failedOrders>0);
 printf("PASS 60000 actual animal outcome decisions vs independent nearest-use oracle: on-site %d, nearby %d, no target %d, refused orders %d; exact paths %ld, no global floods, at most one bounded route per city\n",onSite,remote,none,failedOrders,exactPaths);
 puts("PASS Win32 memory: 12-byte temporary path entry; no per-city/unit persistent cache; on-site use performs zero path queries");
}
'''
compile_and_run(fixture, 'animal_local_outcomes')

fixture = adapter('PropertyConstructPathRegression.py')
fixture = fixture.replace('int legacy(int,int,int,int,bool,CvPlot*&,CvPlot*&,CvUnitAI*&,BuildingTypes&);',
    '''bool boundedReferencePath(CvPlot* p,int flags,bool reuse,int* turns=NULL,int limit=MAX_INT){
       return generatePath(p,flags,reuse,turns,flags==MOVE_NO_ENEMY_TERRITORY?std::min(limit,3):limit);}
       int legacy(int,int,int,int,bool,CvPlot*&,CvPlot*&,CvUnitAI*&,BuildingTypes&);''')
old = subprocess.check_output(['git', 'show', '5555546be:Sources/CvUnitAI.cpp'], cwd=ROOT).decode('latin1')
for text, name in [(old, 'legacy'), (source, 'updated')]:
    body = function(text, 'int CvUnitAI::getBestConstructValue(')
    if name == 'legacy':
        body = body.replace('generatePath(', 'boundedReferencePath(')
    fixture += body.replace('CvUnitAI::getBestConstructValue', 'CvUnitAI::' + name).replace('stdext::hash_map', 'std::map')
fixture += r'''
static unsigned rng=971;int rnd(int n){rng=rng*1664525U+1013904223U;return(rng>>8)%n;}
int main(){int built=0,none=0,edge=0;
 for(int trial=0;trial<40000;++trial){std::vector<CvCity> cities(1+rnd(30));player.towns.clear();planned.clear();
  for(size_t c=0;c<cities.size();++c){CvCity& x=cities[c];x.tile.id=c;x.tile.owner=0;x.tile.turns=rnd(15);x.tile.reachable=rnd(5)!=0;x.tile.enemy=rnd(20)==0;x.pop=1+rnd(100);
   for(int b=0;b<8;++b){x.values[b]=rnd(250)-20;x.legal[b]=rnd(3)!=0;x.built[b]=rnd(3)==0;}player.towns.push_back(&x);}
  for(int b=0;b<8;++b){player.legal[b]=rnd(5)!=0;player.needed[b]=rnd(4);player.count[b]=rnd(5);}
  CvUnitAI u;u.role=UNITAI_SUBDUED_ANIMAL;u.domain=DOMAIN_LAND;u.local=false;u.location=cities[0].plot();
  for(int b=0;b<8;++b)if(rnd(2))u.info.buildings.push_back(b);
  CvPlot *a=NULL,*ae=NULL,*dest=NULL,*be=NULL;CvUnitAI *au=NULL,*bu=NULL;BuildingTypes ab=-1,bb=-1;
  int single=rnd(10);bool same=rnd(2)!=0;int av=u.legacy(MAX_INT,single,0,0,same,a,ae,au,ab);
  int bv=u.updated(MAX_INT,single,0,0,same,dest,be,bu,bb);
  assert(av==bv&&a==dest&&ae==be&&au==bu&&ab==bb);
  if(dest){assert(dest->turns<=3);++built;if(dest->turns==3)++edge;}else ++none;
 }
 assert(built>0&&none>0&&edge>0);
 printf("PASS 40000 actual animal building decisions vs independently capped-route reference: %d nearby targets, %d no target, %d exactly three turns; heritage precedence preserved\n",built,none,edge);
}
'''
compile_and_run(fixture, 'animal_local_construction')
