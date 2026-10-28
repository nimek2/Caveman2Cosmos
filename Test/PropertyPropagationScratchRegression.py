"""Actual spread/gather/diffuse correction must use this context's predictions."""
import subprocess
from NativeRegression import ROOT,function,compile_and_run
old=subprocess.check_output(['git','show','4fb026c4f:Sources/CvPropertySolver.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvPropertySolver.cpp').read_text(encoding='latin1')
prop=(ROOT/'Sources/CvPropertyPropagator.cpp').read_text(encoding='latin1')
fixture=r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#define PROFILE_EXTRA_FUNC()
typedef int PropertyTypes;
struct CvGameObject {int id;};
struct CvPropertyPropagator {virtual ~CvPropertyPropagator(){} int getProperty()const{return 1;}
 virtual void getPredict(const std::vector<int>&,std::vector<int>&)const=0;
 virtual void getCorrect(const std::vector<int>&,const std::vector<int>&,std::vector<int>&)const=0;};
struct CvPropertyPropagatorSpread: CvPropertyPropagator {int m_iPercent;
 void getPredict(const std::vector<int>&,std::vector<int>&)const;
 void getCorrect(const std::vector<int>&,const std::vector<int>&,std::vector<int>&)const;};
struct CvPropertyPropagatorGather: CvPropertyPropagator {int m_iAmountPerTurn;
 void getPredict(const std::vector<int>&,std::vector<int>&)const;
 void getCorrect(const std::vector<int>&,const std::vector<int>&,std::vector<int>&)const;};
struct CvPropertyPropagatorDiffuse: CvPropertyPropagator {int m_iPercent;
 void getPredict(const std::vector<int>&,std::vector<int>&)const;
 void getCorrect(const std::vector<int>&,const std::vector<int>&,std::vector<int>&)const;};
struct CvPropertySolver {std::vector<int> a,b,predicted,change;int queries;
 std::vector<int>& getCache1(){return a;}std::vector<int>& getCache2(){return b;}
 int getPredictValue(const CvGameObject* o,PropertyTypes p){assert(p==1);++queries;return predicted[o->id];}
 void addChange(const CvGameObject* o,PropertyTypes p,int v){assert(p==1);change[o->id]+=v;}};
struct PropertyPropagatorContext {CvPropertyPropagator* m_pPropagator;
 std::vector<const CvGameObject*> m_apTargetObjects;std::vector<int> m_aiCurrentAmount;
 void doPredict(CvPropertySolver*);void before(CvPropertySolver*);void after(CvPropertySolver*);};
'''
for name in ['Spread','Gather','Diffuse']:
 for method in ['getPredict','getCorrect']:
  fixture+=function(prop,'void CvPropertyPropagator'+name+'::'+method+'(')+'\n'
fixture+=function(new,'void PropertyPropagatorContext::doPredict(')+'\n'
for text,method in [(old,'before'),(new,'after')]:
 fixture+=function(text,'void PropertyPropagatorContext::doCorrect(').replace('::doCorrect','::'+method)+'\n'
fixture+=r'''
int main(){int failures=0,cases=0;size_t maxFixed=0,maxOld=0;
 CvPropertyPropagatorSpread spread;spread.m_iPercent=35;
 CvPropertyPropagatorGather gather;gather.m_iAmountPerTurn=9;
 CvPropertyPropagatorDiffuse diffuse;diffuse.m_iPercent=25;
 CvPropertyPropagator* methods[]={&spread,&gather,&diffuse};
 CvGameObject objects[24];for(int i=0;i<24;++i)objects[i].id=i;
 CvPropertySolver fixed,legacy;fixed.queries=legacy.queries=0;
 for(int round=0;round<3000;++round){
  // Real doPredict calls precede the correction pass. The final prediction's
  // scratch deliberately differs from the first correction's target list.
  for(int phase=0;phase<2;++phase)for(int kind=0;kind<3;++kind)for(int c=0;c<7;++c){
   int n=1+(round*7+c*5+kind)%24;PropertyPropagatorContext ctx;ctx.m_pPropagator=methods[kind];
   fixed.predicted.resize(24);legacy.predicted.resize(24);fixed.change.assign(24,0);legacy.change.assign(24,0);
   for(int i=0;i<24;++i)fixed.predicted[i]=legacy.predicted[i]=(round*3+i*19+c*7)%241-70;
   for(int i=0;i<n;++i){ctx.m_apTargetObjects.push_back(&objects[i]);ctx.m_aiCurrentAmount.push_back((round+i*11+c*13)%191-(kind==1?0:40));}
   if(!phase){ctx.doPredict(&fixed);ctx.doPredict(&legacy);continue;}
   std::vector<int> target(fixed.predicted.begin(),fixed.predicted.begin()+n),expected(n);
   methods[kind]->getCorrect(ctx.m_aiCurrentAmount,target,expected);
   if(kind!=0){int conserved=0;for(int i=0;i<n;++i)conserved+=expected[i];assert(conserved==0);}
   ctx.after(&fixed);ctx.before(&legacy);
   assert(fixed.queries>0&&fixed.a==target&&fixed.b.size()==size_t(n));
   for(int i=0;i<24;++i){int correct=i<n?expected[i]:0;assert(fixed.change[i]==correct);if(legacy.change[i]!=correct)++failures;}
   maxFixed=std::max(maxFixed,fixed.a.size());maxOld=std::max(maxOld,legacy.a.size());++cases;
  }
 }
 assert(failures>1000&&maxFixed==24&&maxOld>maxFixed);
 printf("PASS %d actual spread/gather/diffuse correction contexts, changing target counts, negative/positive properties, repeated rounds and shared prediction scratch; %d legacy wrong target changes caught; scratch max %u -> %u ints; output cache reused\n",cases,failures,(unsigned)maxOld,(unsigned)maxFixed);
}
'''
compile_and_run(fixture,'property_propagation_scratch')
