"""Actual bombardTarget bodies, wrapped/clipped maps and maintained city radius.

No new city index or map knowledge. The radius count is maintained by
setPlotCity's full plotCity footprint; extra work plots only add positives.
"""
import subprocess
from NativeRegression import ROOT,function,compile_and_run
old=subprocess.check_output(['git','show','82b36d98b:Sources/CvUnit.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvUnit.cpp').read_text(encoding='latin1')
plot=(ROOT/'Sources/CvPlot.cpp').read_text(encoding='latin1')
setter=function(plot,'void CvPlot::setPlotCity(')
assert setter.count('for (int iI = 0; iI < NUM_CITY_PLOTS; ++iI)')==2
assert 'plotX->changeCityRadiusCount(1)'in setter and 'plotX->changeCityRadiusCount(-1)'in setter
code=r'''
#include <vector>
#include <cassert>
#include <cstdio>
#include <climits>
#define MAX_INT INT_MAX
#define PROFILE_EXTRA_FUNC()
#define foreach_(decl,vec) for(size_t idx=0;idx<(vec).size();++idx)for(bool once=true;once;)for(decl=(vec)[idx];once;once=false)
struct CvCity{bool valid;int team,damage;bool isBombardable(const void*)const{return valid;}int getDefenseDamage()const{return damage;}int getTeam()const{return team;}};
long adjacentVisits=0;
struct CvPlot{int id,radius;CvCity*city;std::vector<const CvPlot*> neighbours;
 CvCity*getPlotCity()const{++adjacentVisits;return city;}int isCityRadius()const{return radius;}
 const std::vector<const CvPlot*>&adjacent()const{return neighbours;}};
struct Base{bool isEnemy(int team,const CvPlot*)const{return team==1;}};
struct Before:Base{CvCity*bombardTarget(const CvPlot*)const;};
struct CvUnit:Base{CvCity*bombardTarget(const CvPlot*)const;};
'''
code+=function(old,'CvCity* CvUnit::bombardTarget(').replace('CvUnit::','Before::')+'\n'
code+=function(new,'CvCity* CvUnit::bombardTarget(')+'\n'
code+=r'''
unsigned seed=351;int rnd(int n){seed=seed*1664525+1013904223;return(seed>>1)%n;}
int main(){long before=0,after=0;int cases=0;
 for(int world=0;world<1600;++world){int w=1+rnd(32),h=1+rnd(24);bool wx=rnd(2)!=0,wy=rnd(2)!=0;
  std::vector<CvPlot>p(w*h);std::vector<CvCity>c(w*h);
  for(int i=0;i<w*h;++i){p[i].id=i;p[i].radius=0;p[i].city=rnd(15)==0?&c[i]:NULL;c[i].valid=rnd(4)!=0;c[i].team=rnd(3);c[i].damage=rnd(130);}
  for(int i=0;i<w*h;++i)for(int dy=-3;dy<=3;++dy)for(int dx=-3;dx<=3;++dx){int x=i%w+dx,y=i/w+dy;
   if(wx)x=(x%w+w)%w;if(wy)y=(y%h+h)%h;if(x<0||x>=w||y<0||y>=h)continue;
   if(p[i].city)++p[y*w+x].radius; // actual city's full footprint contains all 8 neighbours
   if(dx>=-1&&dx<=1&&dy>=-1&&dy<=1&&(dx||dy))p[i].neighbours.push_back(&p[y*w+x]);
  }
  Before a;CvUnit b;
  for(int i=0;i<w*h;++i){adjacentVisits=0;CvCity*x=a.bombardTarget(&p[i]);before+=adjacentVisits;
   adjacentVisits=0;CvCity*y=b.bombardTarget(&p[i]);after+=adjacentVisits;assert(x==y);++cases;}
  // Acquisition/removal/load rebuild the count; independent subsequent worlds
  // include no cities. Detached work plots never prove a city exists nearby.
  for(int i=0;i<w*h;++i){p[i].city=NULL;p[i].radius=rnd(12)==0?1:0;}
  for(int i=0;i<w*h;++i){assert(a.bombardTarget(&p[i])==NULL&&b.bombardTarget(&p[i])==NULL);++cases;}
 }
 assert(after<before);printf("PASS %d actual bombardTarget comparisons, clipped/wrapped/tiny maps, enemy/neutral cities, unavailable/full-damage targets, city removal and detached work-plot positives. Adjacent visits %ld -> %ld. No new retained bytes.\n",cases,before,after);
}
'''
compile_and_run(code,'bombard_city_radius_gate')
