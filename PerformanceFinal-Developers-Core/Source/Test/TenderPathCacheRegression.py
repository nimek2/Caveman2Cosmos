"""VC71 randomized differential selection test for the AI tender path cache."""
from pathlib import Path
import os, subprocess
root=Path(__file__).resolve().parents[1]
out=root/'Build/TenderPathCacheTests';out.mkdir(parents=True,exist_ok=True)
body=r'''
#include "TenderPathCache.h"
#include <cstdio>
#include <cstdlib>
#define CHECK(x) if(!(x)){printf("FAIL line %d\n",__LINE__);return 1;}
struct Bid{int from,to,unit,limit,value;};
unsigned int seed=719;int random(int n){seed=1664525U*seed+1013904223U;return (seed>>8)%n;}
int path(const Bid& b){int h=(b.from*17+b.to*31+b.unit*7)%50;return h>30 || h>b.limit ? -1 : h;}
int root(int n){int r=0;while((r+1)*(r+1)<=n)++r;return r;}
int choose(Bid* b,int count,TenderPathCache* cache,int& calls,bool prune){int best=0,win=-1;
 for(int i=0;i<count;++i){if(prune && b[i].value<=best)continue;int length;
  if(!cache || !cache->lookup(b[i].from,b[i].to,b[i].unit,b[i].limit,length)){
   ++calls;length=path(b[i]);if(cache)cache->remember(b[i].from,b[i].to,b[i].unit,b[i].limit,length);
  }
  if(length>=0){int score=b[i].value/(1+root(length));if(score>best){best=score;win=i;}}
 }return win;
}
int main(){int before=0,after=0,onlyPruning=0;
 for(int round=0;round<8000;++round){TenderPathCache cache;Bid bids[64];
  for(int i=0;i<64;++i){bids[i].from=random(12);bids[i].to=random(8);bids[i].unit=random(4);bids[i].limit=random(2) ? 30 : 10;bids[i].value=random(800)-50;}
  for(int request=0;request<8;++request){int old=choose(bids,64,NULL,before,false);
   CHECK(old==choose(bids,64,NULL,onlyPruning,true));CHECK(old==choose(bids,64,&cache,after,true));
   for(int i=0;i<64;++i)bids[i].value=random(800)-50; // queues change offers, not paths
  }
 }
 CHECK(after<onlyPruning && onlyPruning<before);
 TenderPathCache c;int n;
 c.remember(1,2,3,4,-1);CHECK(c.lookup(1,2,3,4,n)&&n==-1);
 CHECK(!c.lookup(2,1,3,4,n)&&!c.lookup(1,3,3,4,n)&&!c.lookup(1,2,4,4,n)&&!c.lookup(1,2,3,5,n));
 c.remember(1,2,3,5,0);CHECK(c.lookup(1,2,3,5,n)&&n==0);
 for(int i=0;i<5000;++i)c.remember(i,4,3,2,6);CHECK(!c.lookup(1,2,3,4,n));
 TenderPathCache fresh;CHECK(!fresh.lookup(4999,4,3,2,n));
 printf("PASS: 64000 tender selections unchanged; path calls %d -> %d (pruning) -> %d (cache); keys/failures/zero length/bounded lifetime\n",before,onlyPruning,after);return 0;
}
'''
(out/'regression.cpp').write_text(body)
toolkit=root/'Build/deps/Microsoft Visual C++ Toolkit 2003'
if not toolkit.exists():
 common=Path(subprocess.check_output(['git','rev-parse','--git-common-dir'],cwd=root,text=True).strip())
 if not common.is_absolute():common=root/common
 toolkit=common.resolve().parent/'Build/deps/Microsoft Visual C++ Toolkit 2003'
env=dict(os.environ)
env['PATH']=str(toolkit/'bin')+os.pathsep+env['PATH']
subprocess.run([str(toolkit/'bin/cl.exe'),'/nologo','/O2','/MD','/EHsc','/I'+str(toolkit/'include'),'/I'+str(root/'Sources'),'/Fe'+str(out/'regression.exe'),'/Fo'+str(out/'regression.obj'),str(out/'regression.cpp'),'/link','/LIBPATH:'+str(toolkit/'lib')],cwd=out,env=env,check=True)
subprocess.run([str(out/'regression.exe')],cwd=out,env=env,check=True)
source=(root/'Sources/CvContractBroker.cpp').read_text(encoding='latin1')
segment=source.split('void CvContractBroker::finalizeTenderContracts()',1)[1].split('bool CvContractBroker::makeContract(',1)[0]
assert segment.count('generatePathForHypotheticalUnit(') == 1
assert segment.index('iBestTravel = travel;') < segment.index('tenderPaths.lookup(') < segment.index('generatePathForHypotheticalUnit(')
assert 'tenderPaths.remember(origin, target, eBestUnit, limit, length)' in segment
print('PASS: the confirmation cache wraps the single query after city selection')
