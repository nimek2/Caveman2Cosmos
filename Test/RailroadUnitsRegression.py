"""Run actual rail entry predicates and validate the imported units."""
import xml.etree.ElementTree as ET
from NativeRegression import ROOT, function, compile_and_run
plot=(ROOT/'Sources/CvPlot.cpp').read_text(encoding='utf-8')
unit=(ROOT/'Sources/CvUnit.cpp').read_text(encoding='utf-8')
source=r'''
#include <cassert>
#include <cstdio>
#include <queue>
typedef int RouteTypes; enum {NO_ROUTE=-1};
bool enabled=true;
namespace RailRoadRevolution { bool enabled(){return ::enabled;} }
struct Route { bool rail; bool isRailInfrastructure() const {return rail;} };
struct Globals { Route routes[12]; const Route& getRouteInfo(int r) const {assert(r>=0&&r<12);return routes[r];} } GC;
struct CvPlot {int top;bool water,city;CvPlot():top(-1),water(false),city(false){}
 RouteTypes getRouteType()const{return top;} bool isWater()const{return water;}
 RouteTypes getRailRouteType()const; bool hasUsableRailway()const;};
struct Info {bool rail;bool isRailOnly()const{return rail;}};
struct CvUnit {const Info* m_pUnitInfo;CvPlot* current;CvPlot* plot()const{return current;}bool canUseRailwayTo(const CvPlot*)const;};
'''
source+='\n'.join([function(plot,'RouteTypes CvPlot::getRailRouteType() const'),function(plot,'bool CvPlot::hasUsableRailway() const'),function(unit,'bool CvUnit::canUseRailwayTo(const CvPlot* pPlot) const')])
source+=r'''
int main(){
 int rails[]={4,5,7,8,9,10};for(int i=0;i<6;++i)GC.routes[rails[i]].rail=true;
 Info rail={true},ordinary={false};CvPlot from,to;CvUnit train={&rail,&from},infantry={&ordinary,&from};
 for(int a=-1;a<12;++a)for(int b=-1;b<12;++b){from.top=a;to.top=b;
  bool expected=a>=0&&b>=0&&GC.routes[a].rail&&GC.routes[b].rail;
  assert(train.canUseRailwayTo(&to)==expected);assert(infantry.canUseRailwayTo(&to));}
 from.top=4;to.top=4;assert(train.canUseRailwayTo(&to));
 to.city=true;to.top=6;assert(!train.canUseRailwayTo(&to));
 to.top=4;assert(train.canUseRailwayTo(&to));
 to.water=true;assert(!train.canUseRailwayTo(&to));to.water=false;
 from.top=6;assert(!train.canUseRailwayTo(&to));
 from.top=4;enabled=false;assert(!train.canUseRailwayTo(&to));enabled=true;
 assert(!train.canUseRailwayTo(NULL));train.current=NULL;assert(!train.canUseRailwayTo(&to));
 CvPlot line[5];for(int j=0;j<5;++j)line[j].top=4;line[2].top=6;
 bool reached[5]={true,false,false,false,false};std::queue<int> q;q.push(0);
 while(!q.empty()){int p=q.front();q.pop();train.current=&line[p];for(int n=0;n<5;++n)if((n==p-1||n==p+1)&&!reached[n]&&train.canUseRailwayTo(&line[n])){reached[n]=true;q.push(n);}}
 assert(reached[1]&&!reached[2]&&!reached[4]);
 puts("PASS: production rail entry: 169 route pairs, city roads, water, option off, pillaged source and disconnected corridor");}
'''
compile_and_run(source,'RailroadUnitsRegression')
def nodes(path,tag):
 root=ET.parse(path).getroot()
 for n in root.iter():n.tag=n.tag.split('}')[-1]
 return root.findall('.//'+tag)
units={u.findtext('Type'):u for u in nodes(ROOT/'Assets/XML/Units/U_Land_CIV4UnitInfos.xml','UnitInfo')}
expected={'UNIT_ARMORED_TRAIN':(40,1250,'TECH_RAILROAD','BONUS_COAL'),'UNIT_HEAVY_ARMORED_TRAIN':(60,2000,'TECH_MECHANIZED_WARFARE','BONUS_PETROLEUM_PRODUCTS'),'UNIT_RAILROAD_ARTILLERY':(50,1800,'TECH_ARTILLERY','BONUS_COAL')}
techs={n.findtext('Type') for n in nodes(ROOT/'Assets/XML/Technologies/CIV4TechInfos.xml','TechInfo')}
bonuses=set()
for p in (ROOT/'Assets/XML/Terrain').glob('*BonusInfos.xml'):bonuses.update(n.findtext('Type') for n in nodes(p,'BonusInfo'))
arts={n.findtext('Type'):n for n in nodes(ROOT/'Assets/XML/Art/CIV4ArtDefines_Unit.xml','UnitArtInfo')}
for typ,(strength,cost,tech,fuel) in expected.items():
 u=units[typ]
 assert u.findtext('bRailOnly')=='1' and u.findtext('PrereqGameOption')=='GAMEOPTION_MAP_RAIL_ROAD_REVOLUTION'
 assert int(u.findtext('iCombat'))==strength and int(u.findtext('iCost'))==cost
 assert u.findtext('PrereqTech')==tech and tech in techs
 assert u.findtext('BonusType')=='BONUS_STEEL_INGOTS'
 assert {h.findtext('ID') for h in u.findall('./TrainCondition/And/Has')}=={'BONUS_AMMUNITION',fuel}
 assert {'BONUS_STEEL_INGOTS','BONUS_AMMUNITION',fuel}<=bonuses
 for t in u.findall('./TechTypes/PrereqTech'):assert t.text in techs
 a=arts[u.findtext('./UnitMeshGroups/UnitMeshGroup/EarlyArtDefineTag')]
 if typ!='UNIT_RAILROAD_ARTILLERY':
  for field in ('NIF','KFM','Button'):assert (ROOT/'UnpackedArt'/a.findtext(field)).is_file(),field
for ours,peer in [('UNIT_ARMORED_TRAIN','UNIT_RIFLEMAN'),('UNIT_HEAVY_ARMORED_TRAIN','UNIT_TANK'),('UNIT_RAILROAD_ARTILLERY','UNIT_ARTILLERY')]:assert int(units[ours].findtext('iCombat'))>int(units[peer].findtext('iCombat'))
for sig in ['bool CvUnit::canLoadOntoUnit(', 'bool CvUnit::canAirlift(', 'bool CvUnit::canParadrop(']:assert 'if (m_pUnitInfo->isRailOnly()) return false;' in function(unit,sig).split('\n')[2]
assert 'if (!canUseRailwayTo(pPlot)) return false;' in function(unit,'bool CvUnit::canEnterPlot(')
assert 'kUnit.isRailOnly() && !hasUsableRailway()' in function(plot,'bool CvPlot::canTrain(')
assert 'isRailOnly() && !plot()->hasUsableRailway()' in function(unit,'bool CvUnit::canUpgrade(')
for name,tag,typ in [('Dieselpunk_CIV4UnitInfos.xml','UnitInfo','UNIT_RAILROAD_ARTILLERY'),('Dieselpunk_CIV4ArtDefines_Unit.xml','UnitArtInfo','ART_DEF_UNIT_RAILROAD_ARTILLERY')]:
 assert not any(n.findtext('Type')==typ for n in nodes(ROOT/'Assets/Modules/Alt_Timelines/Dieselpunk'/name,tag))
routes=nodes(ROOT/'Assets/XML/Misc/CIV4RouteInfos.xml','RouteInfo')
assert [i for i,r in enumerate(routes) if r.findtext('bRailInfrastructure')=='1']==[4,5,7,8,9,10]
print('PASS: superior peer stats, AND resources, technology references, art paths, transfer/upgrade guards and no optional duplicate')
# The author uses MarkIV animations; every referenced local mesh/texture/clip must ship.
import re
artdir=ROOT/'UnpackedArt/art/units/RailroadRevolution/ArmoredTrain'
for name in ('MarkIV.nif','MarkIV.kfm'):
    for text in re.findall(rb'[ -~]{4,}',(artdir/name).read_bytes()):
        if text.lower().endswith((b'.dds',b'.kf',b'.nif')):
            assert (artdir/text.decode('ascii')).is_file(), (name,text)
print('PASS: imported model has all referenced NIF/KFM textures and animation clips')
