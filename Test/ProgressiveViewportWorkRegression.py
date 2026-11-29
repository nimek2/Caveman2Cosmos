"""Directional center-out ordering and stale render-slot cancellation."""
from NativeRegression import compile_and_run
code=r'''
#include "ProgressiveViewportWork.h"
#include <cassert>
#include <cstdio>
using namespace ProgressiveViewportWork;
int main(){
 for(int vertical=0;vertical<2;++vertical){
  std::vector<Candidate> jobs;
  for(int cross=-4;cross<=4;++cross)
   jobs.push_back(Candidate(cross+4,10,20,2,vertical?cross:-12,vertical?-6:cross,vertical!=0,false));
  std::sort(jobs.begin(),jobs.end());
  const int expected[]={0,-1,1,-2,2,-3,3,-4,4};
  for(int i=0;i<9;++i)assert(jobs[i].slot-4==expected[i]);
 }
 for(int vertical=0;vertical<2;++vertical)for(int batch=1;batch<=3;batch+=2){
  std::vector<Candidate> groups;
  for(int along=0;along<2;++along)for(int cross=-1;cross<=1;++cross)
   groups.push_back(Candidate(along*3+cross+1,0,0,2,vertical?cross:along,vertical?along:cross,vertical!=0,false));
  std::sort(groups.begin(),groups.end(),BatchOrder(batch));
  if(batch==3)assert(groups[0].slot==1&&groups[1].slot==0&&groups[2].slot==2);
  else assert(groups[0].slot==1&&groups[1].slot==4&&groups[2].slot==0);
 }
 std::vector<Candidate> jobs;
 jobs.push_back(Candidate(0,0,0,0,0,0,false,false));
 jobs.push_back(Candidate(1,0,0,1,0,0,false,false));
 jobs.push_back(Candidate(2,0,0,2,10,10,false,true));
 jobs.push_back(Candidate(3,0,0,2,20,20,false,false));
 std::sort(jobs.begin(),jobs.end());
 assert(jobs[0].slot==3&&jobs[1].slot==2&&jobs[2].slot==1&&jobs[3].slot==0);
 std::vector<Seam> seams;
 for(int repeat=0;repeat<50;++repeat)for(int slot=0;slot<48*27;++slot)enqueue(seams,slot,repeat,slot);
 assert(seams.size()==48*27);
 assert(seams[5].matches(49,5)&&!seams[5].matches(48,5));
 cancel(seams,5);assert(seams.size()==48*27-1);
 cancel(seams,5);assert(seams.size()==48*27-1);
 enqueue(seams,5,100,200);assert(seams.size()==48*27);
 seams.clear();assert(seams.empty());
 puts("PASS progressive viewport: center/-1/+1 order for both axes, visible/ahead/background priority, valid seams after missing terrain, bounded slot deduplication and stale-world cancellation");
}
'''
compile_and_run(code,'ProgressiveViewportWork')
