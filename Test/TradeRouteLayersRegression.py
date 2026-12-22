"""Physical route classification and actual restricted-unit layer policy."""
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from PerformancePortTestSupport import ROOT, function, compile_and_run


def xml(path):
    root = ET.parse(ROOT/path).getroot()
    for node in root.iter():
        node.tag = node.tag.split('}')[-1]
    return root


route_root = xml('Assets/XML/Misc/CIV4RouteInfos.xml')
routes = {node.findtext('Type'): node for node in route_root.findall('.//RouteInfo')}
rail_names = {'ROUTE_RAILROAD', 'ROUTE_ELECTRIC_RAILROAD', 'ROUTE_MAGLEV',
              'ROUTE_VACTRAIN', 'ROUTE_GRAVITY_TRAIN', 'ROUTE_JUMPLANE'}
assert {name for name, node in routes.items() if node.findtext('bRailInfrastructure', '0') == '1'} == rail_names
for name, rate in zip(('RAILROAD','ELECTRIC_RAILROAD','MAGLEV','VACTRAIN','GRAVITY_TRAIN','JUMPLANE'),
                      (5,4,3,2,1,1)):
    route = routes['ROUTE_' + name]
    assert int(route.findtext('iMovement')) == int(route.findtext('iFlatMovement')) == rate
# A faster-valued road and a lower-valued rail deliberately coexist. A numeric
# threshold cannot replace the explicit XML classification.
assert routes['ROUTE_RAILROAD'].findtext('iValue') == '5'
assert routes['ROUTE_HIGHWAY'].findtext('iValue') == '6'
schema = xml('Assets/XML/Schema/C2C_CIV4MiscSchema.xml')
route_schema = next(node for node in schema if node.get('name') == 'RouteInfo')
assert any(node.get('type') == 'bRailInfrastructure' and node.get('minOccurs') == '0'
           for node in route_schema)

plot_h = (ROOT/'Sources/CvPlot.h').read_text(encoding='latin1')
infos_h = (ROOT/'Sources/CvInfos.h').read_text(encoding='latin1')
infos = (ROOT/'Sources/CvInfos.cpp').read_text(encoding='latin1')
unit_infos = (ROOT/'Sources/CvUnitInfo.cpp').read_text(encoding='latin1')
unit = (ROOT/'Sources/CvUnit.cpp').read_text(encoding='latin1')
road_getter = function(plot_h, 'RouteTypes getRoadRouteType() const')
rail_getter = function(plot_h, 'RouteTypes getRailRouteType() const')
assert 'm_eRoadRouteType' in road_getter
assert not any(token in road_getter for token in ('m_eRailRouteType', 'm_eRouteType;', 'getRouteType(', 'getRailRouteType('))
assert 'm_eRailRouteType' in rail_getter
assert 'm_bRailInfrastructure' in function(infos, 'CvRouteInfo::CvRouteInfo()')
for signature in ('bool CvRouteInfo::read(', 'void CvRouteInfo::copyNonDefaults(',
                  'void CvRouteInfo::getCheckSum('):
    assert 'RailInfrastructure' in function(infos, signature)
entry = function(unit, 'bool CvUnit::canEnterPlot(')
assert 'UnitRouteLayers::allows(*m_pUnitInfo, *pPlot, *this)' in entry
assert 'getPassableRouteNeeded(0)' not in entry
assert 'getRouteTypeForBuild(eRouteNew)' in function(unit, 'bool CvUnit::isActionRecommended(')
assert 'm_bHasPassableRouteNeeded' in function(unit_infos, 'void CvUnitInfo::copyNonDefaults(')
info_read = function(unit_infos, 'bool CvUnitInfo::read(')
start = info_read.index('m_bHasPassableRouteNeeded = false;')
end = info_read.index('pXML->GetOptionalChildXmlValByName(&m_iBaseFoodChange', start)
refresh = info_read[start:end]
has_routes = function(infos_h, 'bool hasPassableRouteNeeded() const')
policy = (ROOT/'Sources/UnitRouteLayers.h').read_text()

fixture = r'''
#include <cassert>
#include <cstdio>
typedef int RouteTypes;
const int NO_ROUTE=-1;
struct Globals {int getNumRouteInfos()const{return 8;}} GC;
struct CvUnitInfo {
 bool m_bHasPassableRouteNeeded,allowed[8];
 bool getPassableRouteNeeded(int route)const{assert(route>=0&&route<8);return allowed[route];}
'''+has_routes+r'''
 void refresh(){
'''+refresh+r'''
 }
};
struct Unit {bool enemy,hidden;bool isHiddenNationality()const{return hidden;}};
struct PhysicalPlot {short m_eRoadRouteType,m_eRailRouteType;
'''+road_getter+'\n'+rail_getter+r'''
};
struct Plot : PhysicalPlot {
 bool permitted;mutable int roadReads,railReads,permissionChecks;
 Plot():permitted(false),roadReads(0),railReads(0),permissionChecks(0){}
 RouteTypes getRoadRouteType()const{++roadReads;return PhysicalPlot::getRoadRouteType();}
 RouteTypes getRailRouteType()const{++railReads;return PhysicalPlot::getRailRouteType();}
 bool mayUseRail(const Unit* unit)const{++permissionChecks;return permitted&&!unit->enemy;}
};
'''+policy+r'''
int main(){long cases=0,hostileSkips=0;
 for(unsigned mask=0;mask<256;++mask){
  CvUnitInfo info;for(int route=0;route<8;++route)info.allowed[route]=(mask&(1U<<route))!=0;
  info.refresh();assert(info.hasPassableRouteNeeded()==(mask!=0));
  for(int road=-1;road<8;++road)for(int rail=-1;rail<8;++rail)
  for(int enemy=0;enemy<2;++enemy)for(int hidden=0;hidden<2;++hidden)for(int permitted=0;permitted<2;++permitted){
   Plot plot;plot.m_eRoadRouteType=road;plot.m_eRailRouteType=rail;plot.permitted=permitted!=0;
   Unit unit;unit.enemy=enemy!=0;unit.hidden=hidden!=0;
   const bool acceptsRoad=road>=0&&(mask&(1U<<road))!=0;
   const bool acceptsRail=rail>=0&&(mask&(1U<<rail))!=0;
   const bool expected=mask==0||acceptsRoad||(!hidden&&!enemy&&permitted&&acceptsRail);
   assert(UnitRouteLayers::allows(info,plot,unit)==expected);
   if(mask==0){assert(plot.roadReads==0&&plot.railReads==0&&plot.permissionChecks==0);}
   else{
    assert(plot.roadReads==1);
    const bool shouldInspectRail=!acceptsRoad&&!hidden&&!enemy&&permitted;
    assert(plot.railReads==(shouldInspectRail?1:0));
    if(hidden||enemy){assert(plot.railReads==0);++hostileSkips;}
    if(hidden)assert(plot.permissionChecks==0);
   }
   ++cases;
  }
 }
 printf("PASS %ld actual route-policy cases; %ld hostile/HN rail skips; rail-only masks, independent physical getters, neutral/no-route and mixed layers\n",cases,hostileSkips);
}
'''

if __name__ == '__main__':
    compile_and_run(fixture, 'TradeRouteLayersRegression')
