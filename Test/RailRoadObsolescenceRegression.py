"""Run actual obsolescence rules against every authored route build, option on/off."""
import xml.etree.ElementTree as ET
from NativeRegression import ROOT, function, compile_and_run

def nodes(path, tag):
    tree=ET.parse(path)
    for n in tree.iter(): n.tag=n.tag.split('}')[-1]
    return tree.findall('.//'+tag)

routes=nodes(ROOT/'Assets/XML/Misc/CIV4RouteInfos.xml','RouteInfo')
routes={r.findtext('Type'):r for r in routes}
builds=[b for b in nodes(ROOT/'Assets/XML/Units/CIV4BuildInfos.xml','BuildInfo') if b.findtext('RouteType','NONE')!='NONE']
techs={t:i for i,t in enumerate(sorted({b.findtext('PrereqTech','NONE') for b in builds}|{b.findtext('ObsoleteTech','NONE') for b in builds}-{'NONE'}))}
def tech(t):return techs.get(t,-1) if t!='NONE' else -1
routeid={r:i for i,r in enumerate(routes)}
source=r'''
#include <vector>
#include <cassert>
#include <cstdio>
typedef int RouteTypes;typedef int TechTypes;typedef int BuildTypes;
enum{NO_ROUTE=-1,NO_TECH=-1};
bool on=true;
struct CvRouteInfo{bool rail,tunnel;int value;bool isRailInfrastructure()const{return rail;}bool isSeaTunnel()const{return tunnel;}int getValue()const{return value;}};
struct CvBuildInfo{int r,prereq,m_iObsoleteTech;int getRoute()const{return r;}int getTechPrereq()const{return prereq;}TechTypes getObsoleteTech()const;};
struct Globals{std::vector<CvRouteInfo> routes;std::vector<CvBuildInfo> builds;int getNumRouteInfos()const{return (int)routes.size();}const CvRouteInfo& getRouteInfo(int r)const{return routes[r];}const CvBuildInfo& getBuildInfo(int b)const{return builds[b];}}GC;
struct RoadObsolescence{TechTypes authored,effective;RoadObsolescence():authored(-2),effective(NO_TECH){}};
std::vector<RoadObsolescence> roadObsolescence;
namespace RailRoadRevolution{bool enabled(){return on;}TechTypes effectiveRoadObsoleteTech(RouteTypes,TechTypes);const std::vector<BuildTypes>& routeBuilds(){static std::vector<BuildTypes> ids;if(ids.empty())for(size_t b=0;b<GC.builds.size();++b)ids.push_back((int)b);return ids;}}
'''
native=(ROOT/'Sources/RailRoadRevolution.cpp').read_text()
source+=function(native,'TechTypes RailRoadRevolution::effectiveRoadObsoleteTech(')
getter=function((ROOT/'Sources/CvInfos.cpp').read_text(),'TechTypes CvBuildInfo::getObsoleteTech() const').replace('m_iRoute','r')
source+=getter+'\nint main(){\n'
for r in routes.values():
    source+='GC.routes.push_back(CvRouteInfo());GC.routes.back().rail=%s;GC.routes.back().tunnel=%s;GC.routes.back().value=%s;\n'%(r.findtext('bRailInfrastructure','0'),r.findtext('bSeaTunnel','0'),r.findtext('iValue','0'))
expected=[]
for b in builds:
    r=routes[b.findtext('RouteType')];original=b.findtext('ObsoleteTech','NONE');effective=original
    if original!='NONE' and r.findtext('bRailInfrastructure','0')!='1' and r.findtext('bSeaTunnel','0')!='1':
        replacements=[routes[x.findtext('RouteType')] for x in builds if x.findtext('PrereqTech','NONE')==original]
        if not any(x.findtext('bRailInfrastructure','0')!='1' and x.findtext('bSeaTunnel','0')!='1' and int(x.findtext('iValue','0'))>int(r.findtext('iValue','0')) for x in replacements): effective='NONE'
    expected.append(tech(effective))
    source+='GC.builds.push_back(CvBuildInfo());GC.builds.back().r=%d;GC.builds.back().prereq=%d;GC.builds.back().m_iObsoleteTech=%d;\n'%(routeid[b.findtext('RouteType')],tech(b.findtext('PrereqTech','NONE')),tech(original))
source+='int expected[]={'+','.join(map(str,expected))+'};\n'
source+=r'''
for(int repeat=0;repeat<100;++repeat){on=false;for(size_t b=0;b<GC.builds.size();++b)assert(GC.builds[b].getObsoleteTech()==GC.builds[b].m_iObsoleteTech);on=true;for(size_t b=0;b<GC.builds.size();++b)assert(GC.builds[b].getObsoleteTech()==expected[b]);if(repeat%7==0)roadObsolescence.clear();}
assert(RailRoadRevolution::effectiveRoadObsoleteTech(NO_ROUTE,123)==123);
printf("PASS: all %lu XML route builds, 100 repeated option toggles, invalidation, same-layer replacement, unchanged authored tags\n",(unsigned long)GC.builds.size());}
'''
copy=function((ROOT/'Sources/CvInfos.cpp').read_text(),'void CvBuildInfo::copyNonDefaults(')
assert 'm_iObsoleteTech = pClassInfo->m_iObsoleteTech' in copy
names={b.findtext('Type'):expected[i] for i,b in enumerate(builds)}
for name in ('BUILD_PATH','BUILD_PAVED_ROAD','BUILD_HIGHWAY'):assert names[name]==-1,name
assert names['BUILD_TRAIL']!=-1
compile_and_run(source,'RailRoadObsolescenceRegression')
