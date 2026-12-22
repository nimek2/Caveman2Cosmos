"""Actual heuristic: all outputs assigned, supported movement domains unchanged."""
import ast,subprocess
from NativeRegression import ROOT,function,compile_and_run
implementation='d0628b948'  # original pruning-bound initialization fix
base=implementation+'^' if implementation else 'HEAD'
before=subprocess.check_output(['git','show',base+':Sources/CvGameCoreUtils.cpp'],cwd=ROOT).decode('latin1')
after=(ROOT/'Sources/CvGameCoreUtils.cpp').read_text(encoding='latin1')
a=function(before,'int\tNewPathHeuristicFunc(');b=function(after,'int\tNewPathHeuristicFunc(')
addition="\n\t// The out parameter is also memoized. Unsupported/immobile domains must\n\t// never publish a caller's stale value as an admissible pruning bound.\n\tiLimitCost = 0;"
rail_cap='\t// Even a foreign line can be faster than the best route we can build.\n\tif (PathHeuristicContext::allowsRail(pGroup) && pGroup->getDomainType()==DOMAIN_LAND)\n\t\tiLimitCost = std::min(iLimitCost, PATH_MOVEMENT_WEIGHT*iStepDistance);\n'
assert b.replace(addition,'',1).replace(rail_cap,'',1)==a
tree=ast.parse((ROOT/'Test/PathHeuristicCacheRegression.py').read_text())
prefix=next(ast.literal_eval(n.value)for n in tree.body if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='prefix'for t in n.targets))
prefix=prefix.replace('enum DomainTypes {DOMAIN_SEA,DOMAIN_AIR,DOMAIN_LAND};','enum DomainTypes {DOMAIN_SEA,DOMAIN_AIR,DOMAIN_LAND,DOMAIN_IMMOBILE};')
fixture=prefix+'\n'+a.replace('NewPathHeuristicFunc','legacyHeuristic')+'\n'+b.replace('NewPathHeuristicFunc','fixedHeuristic')+r'''
unsigned seed=735;unsigned next(){seed=seed*1664525+1013904223;return seed>>8;}
int main(){CvSelectionGroup group;CvUnit units[12];int same=0;
 for(int trial=0;trial<120000;++trial){group.members.clear();int n=1+next()%12;for(int i=0;i<n;++i){units[i].movement=next()%361;group.members.push_back(&units[i]);}
  group.domain=next()%3;routeCost=1+next()%60;bestRoute=next()%3?0:NO_ROUTE;int x=next()%13,y=next()%13;int oldBound=-785412,newBound=987654;
  int a=legacyHeuristic(&group,0,0,x,y,oldBound);int b=fixedHeuristic(&group,0,0,x,y,newBound);assert(a==b&&oldBound==newBound);++same;
 }
 group.domain=DOMAIN_LAND;bestRoute=NO_ROUTE;
 {PathHeuristicContext context(&group,true,true);context.allowRail(true);int limit=123;
  fixedHeuristic(&group,0,0,5,3,limit);assert(limit==5*PATH_MOVEMENT_WEIGHT);}
 group.domain=DOMAIN_IMMOBILE;int oldBound=-765432,newBound=812345;
 int a=legacyHeuristic(&group,0,0,5,3,oldBound);int b=fixedHeuristic(&group,0,0,5,3,newBound);assert(a==b&&oldBound==-765432&&newBound==0);
 {PathHeuristicContext context(&group,true,true);int limit=123;int first=fixedHeuristic(&group,0,0,5,3,limit);assert(limit==0);limit=987;assert(fixedHeuristic(&group,0,0,5,3,limit)==first&&limit==0);}
 for(int domain=3;domain<12;++domain)for(int distance=0;distance<20;++distance){group.domain=domain;int limit=123456;fixedHeuristic(&group,0,0,distance,0,limit);assert(limit==0);}
 printf("PASS %d actual supported-domain costs/bounds unchanged; legacy stale immobile output reproduced; unknown/immobile bounds and memo hits initialized to conservative zero\n",same);
}
'''
compile_and_run(fixture,'path_heuristic_output')
