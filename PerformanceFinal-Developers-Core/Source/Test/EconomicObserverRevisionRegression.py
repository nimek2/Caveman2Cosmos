"""Compare original global-revision publication with targeted payload updates."""
from EconomicReadScopeRegression import fixture
from NativeRegression import compile_and_run

fixture=fixture[:fixture.index('\nint main(){')]
fixture=fixture.replace('unsigned __int64 revisions[2]={1,2};',
    'unsigned __int64 revisions[2]={1,2},observerRevisions[2][3]={{1,1,1},{2,2,2}};')
fixture=fixture.replace('void dirty(int map){revisions[map]=++store().nextRevision;}',
    'void dirty(int map){revisions[map]=++store().nextRevision;for(int p=0;p<3;++p)observerRevisions[map][p]=revisions[map];}\n'
    'void dirtyOwner(int map,int p){revisions[map]=++store().nextRevision;observerRevisions[map][p]=revisions[map];}')
fixture=fixture.replace('unsigned __int64 observerBonusRevision(MapTypes map,PlayerTypes){return bonusRevision(map);}',
    'unsigned __int64 observerBonusRevision(MapTypes map,PlayerTypes p){++revisionReads;return observerRevisions[map][p];}')
fixture+=r'''
unsigned rngState=17;
unsigned rnd(unsigned n){rngState=rngState*1664525U+1013904223U;return(rngState>>8)%n;}
int main(){
 CvCity city[2][3];int legacy[2][3];unsigned __int64 legacyRevision[2][3]={};
 for(int m=0;m<2;++m)for(int p=0;p<3;++p){city[m][p].owner=p;city[m][p].map=m;players[p].residents[m].push_back(&city[m][p]);legacy[m][p]=-1;}
 for(int p=0;p<3;++p)read(p);int before=nativeReads;
 expected[0][0]=19;dirtyOwner(0,0);TradeNetworkViews::refreshAllEconomicViews();
 assert(nativeReads==before+1&&city[0][0].count==19&&city[0][1].count==expected[0][1]);
 int referencePublications=0;long checks=0;
 for(int step=0;step<20000;++step){
  int m=rnd(2),p=rnd(3),mode=rnd(4);currentMap=m;
  if(mode==0){expected[m][p]=rnd(100);dirtyOwner(m,p);}
  if(mode==1){for(int q=0;q<3;++q)expected[m][q]=rnd(100);dirty(m);}
  for(int q=0;q<3;++q){
   // The original path republishes each observer after every map revision.
   if(legacyRevision[m][q]!=revisions[m]){legacy[m][q]=expected[m][q];legacyRevision[m][q]=revisions[m];++referencePublications;}
   {TradeNetworkViews::EconomicReadScope batch;for(int i=0;i<5;++i)read(q);}
   assert(city[m][q].count==legacy[m][q]);++checks;
  }
 }
 assert(nativeReads<referencePublications);
 for(int m=0;m<2;++m)for(int p=0;p<3;++p)assert(city[m][p].starts==city[m][p].ends);
 printf("PASS %ld old/global versus observer-revision results on two maps; local payload changes publish only their owner; native=%d reference=%d publications.\n",checks,nativeReads,referencePublications);
}
'''

if __name__=='__main__':compile_and_run(fixture,'EconomicObserverRevisionRegression')
