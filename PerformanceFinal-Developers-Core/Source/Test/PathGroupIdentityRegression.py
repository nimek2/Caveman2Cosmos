"""Execute actual groupMatches: its checksum output is required on misses too."""
from NativeRegression import ROOT,function,compile_and_run
source=(ROOT/'Sources/CvPathGenerator.cpp').read_text(encoding='latin1')
body=function(source,'bool CvPathGenerator::groupMatches(')
checksum=function((ROOT/'Sources/CheckSum.h').read_text(),'inline void CheckSum(uint32_t& iSum, uint32_t iData)')
fixture=r'''
#include <vector>
#include <cassert>
#include <cstdio>
typedef unsigned int uint32_t;
#define PROFILE_EXTRA_FUNC()
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)
struct CvUnit {int id;int getID()const{return id;}};
struct CvSelectionGroup {int owner;std::vector<const CvUnit*> members;int getOwner()const{return owner;}
 const std::vector<const CvUnit*>& units()const{return members;}};
struct Game {int turn;int getGameTurn()const{return turn;}};
struct Globals {Game game;Game& getGame(){return game;}} GC;
struct CvPathGenerator {int m_iFlags,m_iTurn;uint32_t m_currentGroupMembershipChecksum;
 bool groupMatches(const CvSelectionGroup*,int,uint32_t&);};
'''+checksum+'\n'+body+r'''
int main(){int cases=0;
 for(int owner=0;owner<32;++owner)for(int size=0;size<9;++size)for(int id=0;id<17;++id){
  CvSelectionGroup g;g.owner=owner;CvUnit units[8];uint32_t expected=0;
  CheckSum(expected,(uint32_t)owner);
  for(int i=0;i<size;++i){units[i].id=id+i*8192;g.members.push_back(&units[i]);CheckSum(expected,units[i].id);}
  for(int flags=0;flags<4;++flags)for(int turn=0;turn<2;++turn)for(int identity=0;identity<2;++identity){
   CvPathGenerator p;p.m_iFlags=flags;p.m_iTurn=turn;GC.game.turn=1;
   p.m_currentGroupMembershipChecksum=identity?expected:expected^1;
   uint32_t output=0xBADF00D;
   bool hit=p.groupMatches(&g,0,output);
   assert(output==expected);assert(hit==(flags==0&&turn==1&&identity==1));
   // A miss output is immediately stored by generatePathInternal. It must
   // make the next query hit after the first search stamps flags and turn.
   p.m_currentGroupMembershipChecksum=output;p.m_iFlags=0;p.m_iTurn=1;
   assert(p.groupMatches(&g,0,output));
   CvSelectionGroup foreign=g;foreign.owner=(owner+1)%32;
   assert(!p.groupMatches(&foreign,0,output));++cases;
  }
 }
 printf("PASS %d actual group identity queries: initialized output on flag/turn/identity misses, next-query reuse, foreign-owner isolation and player-local unit IDs\n",cases);
}
'''
compile_and_run(fixture,'path_group_identity')
