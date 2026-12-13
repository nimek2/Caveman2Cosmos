"""Exercise the production cache across old/remove and new/add mutation phases.

The game-side callbacks are modeled here; guards, assignments, invalidations and
the feature refresh predicate are extracted from the actual setters.
"""
import re
from NativeRegression import ROOT, function, compile_and_run

plot = (ROOT/'Sources/CvPlot.cpp').read_text('latin1')
setters = [
    ('setPlotType', 'm_ePlotType', 'eNewValue', 'updateSeeFromSight'),
    ('setFeatureType', 'm_eFeatureType', 'eNewValue', 'updateSeeFromSight'),
    ('setImprovementType', 'm_eImprovementType', 'eNewImprovement', 'updateSight'),
]
fixture = r'''
#include <cassert>
#include <cstdio>
#include "SightGeometryCache.h"
unsigned seed=91;
unsigned next(){seed=seed*1664525u+1013904223u;return seed;}
struct CvPlot {
 int m_ePlotType,m_eFeatureType,m_eImprovementType,counts[81],reads;
 CvPlot():m_ePlotType(0),m_eFeatureType(0),m_eImprovementType(0),reads(0){}
 int getPlotType(){return m_ePlotType;}
 int getFeatureType(){return m_eFeatureType;}
 int getImprovementType(){return m_eImprovementType;}
 bool ray(int state,int x,int y){++reads;return ((state*19+x*7+y*3)&7)<4;}
 void update(SightGeometryCache& cache,int state,int sign){
  for(int x=-4;x<=4;++x)for(int y=-4;y<=4;++y)
   if(cache.visible(x,y,false,[&](){return ray(state,x,y);}))
    counts[(x+4)*9+y+4]+=sign*(1+((x*x+y*y)%6));
 }
 void initialize(int state){
  for(int x=-4;x<=4;++x)for(int y=-4;y<=4;++y)
   counts[(x+4)*9+y+4]=ray(state,x,y)?1+((x*x+y*y)%6):0;
 }
 void verify(int state){
  for(int x=-4;x<=4;++x)for(int y=-4;y<=4;++y)
   assert(counts[(x+4)*9+y+4]==(ray(state,x,y)?1+((x*x+y*y)%6):0));
 }
'''
for name, field, parameter, update in setters:
    body = function(plot, 'void CvPlot::'+name+'(')
    guard = re.search(r'SightGeometryCache::Change sightChange\([^;]+;', body).group()
    phase = re.search(re.escape(field+' = '+parameter+';')+
                      r'\s*//[^\n]*\n\s*SightGeometryCache::invalidate\(\);', body).group()
    assert body.index(update+'(false') < body.index(phase) < body.index(update+'(true')
    fixture += '\n void '+name+'(int '+parameter+') {\n'+guard+'\n'
    fixture += 'SightGeometryCache cache(this,4,0);\n'
    fixture += 'if('+field+' != '+parameter+') { update(cache,'+field+',-1);\n'
    fixture += phase+'\nupdate(cache,'+field+',1); }\n}\n'
fixture += '};\n'

feature = function(plot, 'void CvPlot::setFeatureType(')
predicate = re.search(r'if \(eOldFeature == NO_FEATURE.*?\)\s*\{\s*bUpdateSight = true;',
                      feature, re.S).group()
predicate = predicate[:predicate.rindex('{')].strip()[4:-1]
fixture += r'''
const int NO_FEATURE=-1;
struct Feature {int through;bool peak;
 int getSeeThroughChange()const{return through;}
 bool isCountsAsPeak()const{return peak;}
};
struct Globals {Feature data[4];const Feature& getFeatureInfo(int i){assert(i>=0&&i<4);return data[i];}} GC;
bool refresh(int eOldFeature,int eNewValue){return '''+predicate+r''';}
int main(){
 for(int i=0;i<4;++i){GC.data[i].through=i/2;GC.data[i].peak=i%2!=0;}
 for(int a=-1;a<4;++a)for(int b=-1;b<4;++b)
  assert(refresh(a,b)==(a==-1||b==-1||a!=b));
 for(int t=0;t<20000;++t){
  CvPlot plot;int old=next()%17,value=next()%17;
  plot.m_ePlotType=old;plot.initialize(old);plot.setPlotType(value);plot.verify(value);
  plot.m_eFeatureType=old;plot.initialize(old);plot.setFeatureType(value);plot.verify(value);
  plot.m_eImprovementType=old;plot.initialize(old);plot.setImprovementType(value);plot.verify(value);
 }
 // Reuse remains effective between ordinary reads and same-value assignments.
 CvPlot plot;SightGeometryCache cache(&plot,4,0);int reads=0;
 auto ray=[&](){++reads;return true;};
 assert(cache.visible(0,0,false,ray));
 plot.setPlotType(0);plot.setFeatureType(0);plot.setImprovementType(0);
 assert(cache.visible(0,0,false,ray)&&reads==1);
 // Nested mutation boundaries must also invalidate an already-held row.
 {SightGeometryCache::Change outer;
  assert(cache.visible(0,0,false,ray));
  plot.setPlotType(1);
  assert(cache.visible(0,0,false,ray));
 }
 puts("PASS: 60000 mutation phase cases, 25 feature predicates, same-value reuse and nested invalidation.");
}
'''

if __name__ == '__main__':
    for architecture in ('x86', 'x64'):
        compile_and_run(fixture, 'sight_geometry_mutation_'+architecture, architecture)
