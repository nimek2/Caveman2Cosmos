"""Execute the actual selector with competing ordinary and doctrine buildings."""
import ast
from NativeRegression import ROOT, function, compile_and_run
tree=ast.parse((ROOT/'Test/PropertyConstructPathRegression.py').read_text())
fixture=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='fixture' for t in n.targets))
source=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
fixture+=function(source,'int CvUnitAI::getBestConstructValue(').replace('CvUnitAI::getBestConstructValue','CvUnitAI::updated').replace('stdext::hash_map','std::map')
fixture+=r'''
int main(){
 CvCity city;city.tile.id=0;city.tile.owner=0;city.tile.turns=0;city.tile.enemy=false;city.tile.reachable=true;city.pop=10;
 player.towns.push_back(&city);
 CvUnitAI u,reserved;u.location=city.plot();u.role=0;u.domain=DOMAIN_LAND;u.local=false;reserved.location=city.plot();
 for(int b=0;b<8;++b){city.built[b]=false;city.legal[b]=true;city.values[b]=9999;player.legal[b]=true;player.needed[b]=1;player.count[b]=0;}
 u.info.buildings.push_back(0);u.info.buildings.push_back(6);u.info.buildings.push_back(7);
 doctrineBuildings[6]=doctrineBuildings[7]=true;doctrineScores[6]=110;doctrineScores[7]=120;
 CvPlot *target=0,*end=0;CvUnitAI*other=0;int building=-1;
 int value=u.updated(MAX_INT,MAX_INT,0,0,true,target,end,other,building,true);
 assert(value==120&&building==7&&target==city.plot());
 value=u.updated(MAX_INT,MAX_INT,0,0,true,target,end,other,building);
 assert(value==9999&&building==0); // Unrelated construction remains available normally.
 value=u.updated(MAX_INT,MAX_INT,0,0,false,target,end,other,building,true);
 assert(value==120&&building==7); // Doctrine roster value replaces generic XML weight.
 planned[CityConstruct(city.plot(),7)]=&reserved;
 value=u.updated(MAX_INT,MAX_INT,0,0,true,target,end,other,building,true);
 assert(value==110&&building==6); // Keep existing reservation/legality rules.
 city.legal[6]=false;
 value=u.updated(MAX_INT,MAX_INT,0,0,true,target,end,other,building,true);assert(value==0&&building==NO_BUILDING);
 planned.clear();city.legal[6]=true;doctrineScores[6]=doctrineScores[7]=0;paths=0;
 value=u.updated(MAX_INT,MAX_INT,0,0,true,target,end,other,building,true);
 assert(value==0&&building==NO_BUILDING&&paths==0); // No recipients: no city path work.
 puts("PASS: production doctrine-only construction, current-army score, ordinary fallback, reservations, legality and zero path searches without recipients.");
}
'''
compile_and_run(fixture,'DoctrineConstructionRegression')
