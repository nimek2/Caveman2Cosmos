"""Execute the merged master's actual group-cycle snapshot loops under mutation."""
from NativeRegression import ROOT,function,compile_and_run
source=(ROOT/'Sources/CvPlayerAI.cpp').read_text(encoding='latin1')
fn=function(source,'void CvPlayerAI::AI_unitUpdate(')
start=fn.index('std::vector<int> groupIDs;')
human=function(fn,'if (isHumanPlayer())')
end=fn.index(human)+len(human)
loops=fn[start:end]
prefix=r'''
#include <vector>
#include <map>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <boost155/foreach.hpp>
#define foreach_(decl,seq) BOOST_155_FOREACH(decl,seq)
template<class T>struct CLLNode{T m_data;CLLNode*next;bool alive;};
struct CvPlayerAI;
struct CvSelectionGroup{CvPlayerAI*owner;int id,sepVictim,updateVictim,spawnOnSep,spawnOnUpdate;bool separate,attack,force,stop;
 bool AI_isForceSeparate()const{return separate;}bool isForceUpdate()const{return force;}bool AI_isGroupAttack()const{return attack;}
 void AI_separate();bool AI_update();
};
struct CvPlayerAI{CLLNode<int>nodes[30];CvSelectionGroup values[10];int used;CLLNode<int>*head;bool human;
 std::map<int,CvSelectionGroup*>groups;std::vector<int>separated,updated;
 CvPlayerAI():used(0),head(NULL),human(true){}
 void add(int id,bool exists=true){assert(used<30);CLLNode<int>*n=&nodes[used++];n->m_data=id;n->next=NULL;n->alive=true;
  if(!head)head=n;else{CLLNode<int>*p=head;while(p->next)p=p->next;p->next=n;}
  if(exists){assert(id>=0&&id<10);CvSelectionGroup&g=values[id];g.owner=this;g.id=id;g.sepVictim=g.updateVictim=g.spawnOnSep=g.spawnOnUpdate=-1;g.separate=g.attack=g.force=g.stop=false;groups[id]=&g;}}
 CLLNode<int>*headGroupCycleNode(){return head;}
 CLLNode<int>*nextGroupCycleNode(CLLNode<int>*n){assert(n&&n->alive);return n->next;}
 void deleteGroupCycleNode(CLLNode<int>*n){assert(n&&n->alive);CLLNode<int>**p=&head;while(*p!=n){assert(*p);p=&(*p)->next;}*p=n->next;n->alive=false;}
 CvSelectionGroup*getSelectionGroup(int id){std::map<int,CvSelectionGroup*>::iterator i=groups.find(id);return i==groups.end()?NULL:i->second;}
 void remove(int id){groups.erase(id);for(CLLNode<int>*n=head;n;n=n->next)if(n->m_data==id){deleteGroupCycleNode(n);break;}}
 bool isHumanPlayer()const{return human;}void run();
};
void CvSelectionGroup::AI_separate(){owner->separated.push_back(id);if(sepVictim>=0)owner->remove(sepVictim);if(spawnOnSep>=0)owner->add(spawnOnSep);}
bool CvSelectionGroup::AI_update(){owner->updated.push_back(id);if(updateVictim>=0)owner->remove(updateVictim);if(spawnOnUpdate>=0)owner->add(spawnOnUpdate);return stop;}
'''
body=r'''
int main(){
 {CvPlayerAI p;p.add(99,false);p.add(1);p.add(2);p.add(3);p.add(98,false);
  p.values[1].separate=true;p.values[1].sepVictim=2;p.values[1].spawnOnSep=4;
  p.values[3].separate=true;p.values[3].attack=true;p.run();
  assert(p.separated.size()==1&&p.separated[0]==1);assert(p.updated.size()==3&&p.updated[0]==1&&p.updated[1]==3&&p.updated[2]==4);
  assert(p.used==6);}
 {CvPlayerAI p;p.add(1);p.add(2);p.add(3);p.values[1].updateVictim=2;p.values[1].spawnOnUpdate=4;p.run();
  assert(p.updated.size()==2&&p.updated[0]==1&&p.updated[1]==3);}
 {CvPlayerAI p;p.add(1);p.add(2);p.values[1].separate=true;p.values[1].sepVictim=1;p.run();assert(p.updated.size()==1&&p.updated[0]==2);}
 {CvPlayerAI p;p.add(1);p.add(2);p.add(3);p.values[2].stop=true;p.run();assert(p.updated.size()==2&&p.updated[1]==2);}
 {CvPlayerAI p;p.human=false;p.add(1);p.values[1].separate=true;p.values[1].attack=true;p.values[1].force=true;p.run();assert(p.separated.size()==1&&p.updated.empty());}
 puts("PASS merged production group snapshots: deleted next/self group, orphan cleanup, fresh human snapshot after separation, new groups postponed during updates, active-attack guard and busy short-circuit");
}
'''
compile_and_run(prefix+'\nvoid CvPlayerAI::run(){\n'+loops+'\n}\n'+body,'group_cycle_snapshot')
