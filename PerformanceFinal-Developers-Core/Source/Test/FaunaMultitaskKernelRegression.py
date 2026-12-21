"""Exercise isolated packet publication and deterministic serial/worker results."""
from pathlib import Path
import os, subprocess
ROOT=Path(__file__).resolve().parents[1]
REPO=next(p for p in ROOT.parents if (p/'Build/deps').is_dir())
OUT=Path(os.environ.get('C2C_FAUNA_TEST_OUTPUT',str(ROOT/'Build/FaunaMultitaskKernelTests')))
OUT.mkdir(parents=True,exist_ok=True)
source=r'''
#include <windows.h>
#include <process.h>
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <new>
#include "KERNEL_PATH"
volatile DWORD forbiddenAllocatorThread=0;
void* operator new(size_t size) { assert(GetCurrentThreadId()!=forbiddenAllocatorThread);void* p=malloc(size);if(!p)throw std::bad_alloc();return p; }
void operator delete(void* p) {free(p);}
unsigned __stdcall worker(void* p) { forbiddenAllocatorThread=GetCurrentThreadId();FaunaKernel::run(*static_cast<FaunaKernel::Packet*>(p));forbiddenAllocatorThread=0;return 0; }
FaunaKernel::Packet packet(unsigned seed) {
 FaunaKernel::Packet p;p.turn=332;p.map=0;p.seed=seed;p.occupancy.assign(64,0);
 for(int i=0;i<64;++i){FaunaKernel::Plot q;q.terrain=i%3;q.feature=i%2?-1:4;q.bonus=i%7? -1:8;
 q.latitude=30;q.rawLatitude=-30;q.longitude=i<32?175:-175;q.hills=false;q.flat=true;q.peak=false;q.fresh=false;p.plots.push_back(q);}
 FaunaKernel::Rule r;r.id=0;r.minLat=0;r.maxLat=90;r.minLong=170;r.maxLong=-170;
 r.hills=true;r.flat=true;r.peaks=false;r.freshOnly=false;r.absoluteLat=true;r.terrains.push_back(1);p.rules.push_back(r);
 for(int i=0;i<32;++i){FaunaKernel::Animal a;a.owner=41;a.id=i+8192;a.group=i;a.from=i;a.count=2;a.hold=(i%3==0);
 a.destinations[0]=(i+1)%64;a.destinations[1]=(i+2)%64;a.bonuses[0]=5000;a.bonuses[1]=7500;a.costs[0]=60;a.costs[1]=120;p.animals.push_back(a);++p.occupancy[i];}
 return p;
}
int main(){
 FaunaKernel::Packet empty;FaunaKernel::run(empty);assert(empty.results.empty() && empty.spawnPlots.empty());
 for(unsigned repeat=1;repeat<=64;++repeat){
  const FaunaKernel::Packet input=packet(repeat);FaunaKernel::Packet serial=input,parallel=input;
  FaunaKernel::prepareStorage(serial);FaunaKernel::prepareStorage(parallel);
  FaunaKernel::run(serial);
  HANDLE h=(HANDLE)_beginthreadex(0,0,worker,&parallel,0,0);assert(h);
  assert(WaitForSingleObject(h,10000)==WAIT_OBJECT_0);CloseHandle(h);
  assert(serial.checksum==parallel.checksum && parallel.checksum==FaunaKernel::resultChecksum(parallel));
  assert(serial.results.size()==input.animals.size());
  for(unsigned i=0;i<parallel.results.size();++i){
   const FaunaKernel::Result& r=parallel.results[i];assert(r.owner==41 && r.id==int(i)+8192 && r.group==int(i));
   if(input.animals[i].hold)assert(r.to==r.from);
  }
  for(unsigned i=0;i<parallel.spawnPlots[0].size();++i){int id=parallel.spawnPlots[0][i];
   assert(id%2==1 && id%3==1);if(i)assert(parallel.spawnPlots[0][i-1]<id);}
  unsigned good=parallel.checksum;parallel.results[0].id++;assert(FaunaKernel::resultChecksum(parallel)!=good);
  FaunaKernel::Rule neutral=parallel.rules[0];neutral.neutralOnly=true;neutral.owner=82;
  FaunaKernel::Plot ownership=parallel.plots[1];ownership.owner=0;assert(!FaunaKernel::matches(ownership,neutral));
  ownership.owner=-1;assert(FaunaKernel::matches(ownership,neutral));
 }
 for(unsigned repeat=1;repeat<=32;++repeat){
  FaunaKernel::Packet p;p.expanded=true;p.turn=630;p.seed=repeat;p.width=p.height=8;
  p.occupancy.assign(64,0);p.plots.resize(64);
  for(int at=0;at<64;++at){
   FaunaKernel::Plot& q=p.plots[at];q.x=at%8;q.y=at/8;q.owner=q.x&&q.x<7&&q.y&&q.y<7?1:-1;
   int n=0;for(int dy=-1;dy<=1;++dy)for(int dx=-1;dx<=1;++dx)
    if((dx||dy) && q.x+dx>=0 && q.x+dx<8 && q.y+dy>=0 && q.y+dy<8)q.neighbours[n++]=at+dy*8+dx;
  }
  FaunaKernel::Animal a;a.owner=82;a.id=123456;a.group=456;a.from=27;a.kind=1;a.count=2;
  a.destinations[0]=19;a.destinations[1]=28;a.costs[0]=a.costs[1]=60;a.bonuses[0]=0;a.bonuses[1]=999999;
  p.animals.push_back(a);++p.occupancy[27];
  a.kind=2;a.id++;a.from=9;a.count=1;a.destinations[0]=10;a.attacks[0]=1;a.enemies[0]=5;
  a.strength=100;a.hp=a.maxHp=100;a.victimOwner[0]=0;a.victimId[0]=24680;
  p.animals.push_back(a);++p.occupancy[9];
  a.id++;a.attacks[0]=0;a.hp=10;a.heal=true;p.animals.push_back(a);++p.occupancy[9];
  a.id++;a.hp=100;a.heal=false;a.pillage=true;p.animals.push_back(a);++p.occupancy[9];
  a.id++;a.pillage=false;a.kind=3;a.build=7;p.animals.push_back(a);++p.occupancy[9];
  a.id++;a.build=-1;a.kind=4;a.found=true;p.animals.push_back(a);++p.occupancy[9];
  FaunaKernel::SpawnRequest unit;unit.owner=80;unit.count=1;unit.role=3;unit.minDistance=-1;
  unit.plots.push_back(0);unit.units.push_back(FaunaKernel::SpawnUnit(77,999999,0));p.classicRequests.push_back(unit);
  FaunaKernel::SpawnRequest city;city.owner=80;city.count=1;city.city=true;city.minDistance=3;
  city.plots.push_back(0);city.plots.push_back(63);p.classicRequests.push_back(city);p.targets.push_back(FaunaKernel::Target(0,0,0,true));p.cityPlots.push_back(0);
  FaunaKernel::Packet serial=p,parallel=p;FaunaKernel::prepareStorage(serial);FaunaKernel::prepareStorage(parallel);
  FaunaKernel::run(serial);HANDLE h=(HANDLE)_beginthreadex(0,0,worker,&parallel,0,0);assert(h);
  // Live-world ownership can change independently of both frozen packets.
  p.plots[19].owner=3;p.plots[10].owner=2;
  assert(WaitForSingleObject(h,10000)==WAIT_OBJECT_0);CloseHandle(h);
  assert(serial.checksum==parallel.checksum && parallel.checksum==FaunaKernel::resultChecksum(parallel));
  assert(parallel.results[0].to==19 && parallel.results[0].action==FaunaKernel::MOVE);
  assert(parallel.results[1].action==FaunaKernel::ATTACK && parallel.results[1].victimId==24680);
  assert(parallel.results[2].action==FaunaKernel::HEAL && parallel.results[3].action==FaunaKernel::PILLAGE);
  assert(parallel.results[4].action==FaunaKernel::BUILD && parallel.results[4].argument==7);
  assert(parallel.results[5].action==FaunaKernel::FOUND);
  assert(parallel.births.size()==2 && parallel.births[0].type==77 && parallel.births[1].city && parallel.births[1].plot==63);
 }
 puts("PASS empty packets, 64 legacy and 32 expanded allocation-free thread publications; identities, border retreat, frozen ownership, attack/heal/pillage/build/found, classic unit/city births and checksums");
}
'''.replace('KERNEL_PATH',(ROOT/'Sources/FaunaMultitaskKernel.h').as_posix())
(OUT/'kernel.cpp').write_bytes(source.encode('ascii'))
sdk=REPO/'Build/deps/Microsoft Visual C++ Toolkit 2003'
env=dict(os.environ);env['PATH']=str(sdk/'bin')+os.pathsep+env.get('PATH','')
cmd=[str(sdk/'bin/cl.exe'),'/nologo','/O2','/MD','/EHsc','/I'+str(sdk/'include'),'/I'+str(REPO/'Build/deps/Microsoft SDKs/Windows/v6.0/Include'),'/Fekernel.exe','kernel.cpp','/link','/LIBPATH:'+str(sdk/'lib'),'/LIBPATH:'+str(REPO/'Build/deps/Microsoft SDKs/Windows/v6.0/Lib')]
with (OUT/'build.log').open('wb') as log:r=subprocess.run(cmd,cwd=OUT,env=env,stdout=log,stderr=subprocess.STDOUT)
if r.returncode:print((OUT/'build.log').read_text(errors='replace'));r.check_returncode()
r=subprocess.run([str(OUT/'kernel.exe')],cwd=OUT,env=env,capture_output=True)
(OUT/'result.log').write_bytes(r.stdout+r.stderr);print(r.stdout.decode(errors='replace'));r.check_returncode()
