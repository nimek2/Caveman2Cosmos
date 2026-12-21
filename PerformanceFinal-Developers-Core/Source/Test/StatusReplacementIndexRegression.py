"""Actual status replacement and actual ordered XML status-cache builder."""
import ast, subprocess
from NativeRegression import ROOT, function, compile_and_run
old=subprocess.check_output(['git','show','47edb0636:Sources/CvUnit.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvUnit.cpp').read_text(encoding='latin1')
globals_=(ROOT/'Sources/CvGlobals.cpp').read_text(encoding='latin1')
start=globals_.index('\n\t{\n\t\t//TB: Set Statuses and starsigns')
end=globals_.index('\n\tcacheStatusPromotionDefaults',start)
cache_body=globals_[start:end]
tree=ast.parse((ROOT/'Test/PropertyPromotionTraversalRegression.py').read_text())
fixture=next(ast.literal_eval(n.value)for n in tree.body if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='fixture'for t in n.targets))
fixture=fixture.replace('#define PROFILE_EXTRA_FUNC()','#define PROFILE_EXTRA_FUNC()\nstatic long infoReads=0;')
fixture=fixture.replace('struct Info {','struct Info {bool status;int line,priority;bool isStatus()const{return status;}bool isStarsign()const{return false;}int getPromotionLine()const{return line;}int getLinePriority()const{return priority;}const char*getSound()const{return "status";}')
fixture=fixture.replace('struct Globals {','struct Globals {std::vector<int>m_aiStatusPromotions,m_starsigns;void buildStatusCache();int getNumStatusPromotions()const{return (int)m_aiStatusPromotions.size();}int getStatusPromotion(int i)const{return m_aiStatusPromotions[i];}')
fixture=fixture.replace('const Info&getPromotionInfo(int p)const{return info[p];}','const Info&getPromotionInfo(int p)const{++infoReads;return info[p];}')
fixture=fixture.replace(' Info type;',r'''
 Info type;bool selected,dirty;std::vector<int>actions;
 void beforeStatus(PromotionTypes);void afterStatus(PromotionTypes);
 bool IsSelected()const{return selected;}void setInfoBarDirty(bool b){dirty=b;}
 void setHasPromotion(int p,bool has,bool){actions.push_back(p*2+(has?1:0));if(has)m_promotionKeyedInfo[p].m_bHasPromotion=true;else m_promotionKeyedInfo.erase(p);}
''')
fixture+=r'''
enum {UnitInfo_DIRTY_BIT=1,PlotListButtons_DIRTY_BIT=2};
struct Interface {int sounds,bits;void playGeneralSound(const char*){++sounds;}void setDirty(int b,bool){bits|=b;}};
struct Dll {Interface ui;Interface*getInterfaceIFace(){return &ui;}} dll;
Dll*gDLL=&dll;
'''
fixture+='void Globals::buildStatusCache(){'+cache_body+'}\n'
fixture+=function(new,'const PromotionKeyedInfo* CvUnit::findPromotionKeyedInfo(')+'\n'
fixture+=function(new,'bool CvUnit::isHasPromotion(')+'\n'
for source,label in [(old,'beforeStatus'),(new,'afterStatus')]:
    fixture+=function(source,'void CvUnit::statusUpdate(').replace('::statusUpdate','::'+label)+'\n'
fixture+=r'''
unsigned seed=781;unsigned rnd(unsigned n){seed=1664525*seed+1013904223;return(seed>>8)%n;}
int main(){long beforeReads=0,afterReads=0;
 for(int run=0;run<20000;++run){
  GC.count=1+rnd(1024);GC.info.resize(GC.count);
  for(int i=0;i<GC.count;++i){GC.info[i].status=rnd(30)==0;GC.info[i].line=rnd(12);GC.info[i].priority=rnd(8);}
  GC.buildStatusCache();CvUnit a;a.selected=rnd(2)!=0;a.dirty=false;
  for(int k=0;k<90;++k){PromotionKeyedInfo&v=a.m_promotionKeyedInfo[rnd(GC.count)];v.m_bHasPromotion=rnd(5)==0;v.heldCounter=rnd(3)==0;}
  CvUnit b=a;int target=rnd(GC.count);
  infoReads=0;dll.ui.sounds=dll.ui.bits=0;a.beforeStatus(target);beforeReads+=infoReads;int sounds=dll.ui.sounds,bits=dll.ui.bits;
  infoReads=0;dll.ui.sounds=dll.ui.bits=0;b.afterStatus(target);afterReads+=infoReads;
  assert(a.actions==b.actions&&a.dirty==b.dirty&&sounds==dll.ui.sounds&&bits==dll.ui.bits);
  assert(a.m_promotionKeyedInfo.size()==b.m_promotionKeyedInfo.size());
  for(std::map<int,PromotionKeyedInfo>::const_iterator it=a.m_promotionKeyedInfo.begin();it!=a.m_promotionKeyedInfo.end();++it){std::map<int,PromotionKeyedInfo>::const_iterator j=b.m_promotionKeyedInfo.find(it->first);assert(j!=b.m_promotionKeyedInfo.end()&&it->second.m_bHasPromotion==j->second.m_bHasPromotion&&it->second.heldCounter==j->second.heldCounter);}
 }
 assert(afterReads<beforeReads);
 printf("PASS 20000 actual status replacements and XML cache rebuilds: stable first replacement, equal priorities, no statuses, free records/cleanup, effects, selection sound/dirty flags; info reads %ld -> %ld\n",beforeReads,afterReads);
}
'''
compile_and_run(fixture,'status_replacement_index')
