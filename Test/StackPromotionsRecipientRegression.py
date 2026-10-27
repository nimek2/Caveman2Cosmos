"""Run actual runtime initialization, target filters and getters against old getters.

No game/DLL required. Effects supplies a possible valid result; the existing
NewAid/Family suites separately execute unchanged support/pool calculations.
"""
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET
from NativeRegression import ROOT, function, compile_and_run

source=(ROOT/'Sources/StackPromotions.cpp').read_text()
before=subprocess.check_output(['git','show','0eba52207:Sources/StackPromotions.cpp'],cwd=ROOT,text=True)
def xml(name):
    path=ROOT/name
    root=ET.parse(path).getroot() if path.exists() else ET.fromstring(
        subprocess.check_output(['git','show','HEAD:'+name],cwd=ROOT))
    for e in root.iter():e.tag=e.tag.split('}')[-1]
    return root
promos=xml('Assets/XML/Units/StackPromotions_CIV4PromotionInfos.xml').findall('.//PromotionInfo')
classes={e.findtext('Type'):i for i,e in enumerate(xml('Assets/XML/Units/CIV4UnitCombatInfos.xml').findall('.//UnitCombatInfo'))}
features={e.findtext('Type'):i for i,e in enumerate(xml('Assets/XML/Terrain/CIV4FeatureInfos.xml').findall('.//FeatureInfo'))}
cpp=r'''
#include <vector>
#include <map>
#include <string>
#include <sstream>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstdlib>
typedef int PromotionTypes;typedef int DomainTypes;typedef int UnitCombatTypes;
typedef int UnitTypes;typedef int FeatureTypes;typedef int TechTypes;
const int NO_PROMOTION=-1,DOMAIN_LAND=0,DOMAIN_SEA=1,DOMAIN_AIR=2;
#define FAssertMsg(test,message) assert(test)
struct CvPromotionInfo {
 int kind,profile,tier,domain;bool attackers,intercept;
 std::vector<int> recipients,deny,providers,combat,feature;
 CvPromotionInfo():kind(1),profile(0),tier(1),domain(0),attackers(false),intercept(false){}
 int getStackSupportKind()const{return kind;}int getStackSupportProfile()const{return profile;}
 int getStackSupportTier()const{return tier;}int getStackSupportDomain()const{return domain;}
 const std::vector<int>&getStackSupportRecipients()const{return recipients;}
 const std::vector<int>&getStackSupportRecipientNot()const{return deny;}
 const std::vector<int>&getStackSupportProviders()const{return providers;}
 bool isStackSupportAttackersOnly()const{return attackers;}
 bool isStackSupportRecipientIntercept()const{return intercept;}
 std::string getStackSupportProviderUnits()const{return "";}
 int getUnitCombatModifierPercent(int i)const{return combat[i];}
 int getFeatureAttackPercent(int i)const{return feature[i];}
};
struct Tech {int getStackSupportLimitChange()const{return 0;}};
struct Globals {
 int combats,features;std::vector<CvPromotionInfo>promos;
 int getNumUnitCombatInfos()const{return combats;}int getNumFeatureInfos()const{return features;}
 int getNumPromotionInfos()const{return promos.size();}int getNumTechInfos()const{return 1;}
 int getNumUnitInfos()const{return 1;}
 const CvPromotionInfo&getPromotionInfo(int i)const{return promos[i];}
 int getInfoTypeForString(const char*,bool)const{return 0;}
 Tech getTechInfo(int)const{return Tech();}
}GC;
struct UnitInfo {int interception;int getInterceptionProbability()const{return interception;}};
struct CvUnit {
 int domain,interception,extra;bool attacks;std::vector<int>classes;
 CvUnit():domain(0),interception(0),extra(0),attacks(true){}
 int getDomainType()const{return domain;}bool canAttack()const{return attacks;}
 bool isHasUnitCombat(int c)const{return std::find(classes.begin(),classes.end(),c)!=classes.end();}
 UnitInfo getUnitInfo()const{UnitInfo i;i.interception=interception;return i;}
 int getExtraIntercept(bool,bool,bool)const{return extra;}
};
struct Profile {int levels[3];std::vector<int>units;bool lightRecon;Profile():lightRecon(false){std::fill(levels,levels+3,-1);}};
struct Runtime {
 unsigned generation;int combatant,navalCombatant,recon,explorer,crowded[4];
 std::vector<Profile>profiles;std::vector<unsigned char>versusTargets,featureTargets;
 std::vector<std::vector<int> >versusRules,featureRules;std::vector<std::pair<int,int> >technologies;
 Runtime():generation(0){std::fill(crowded,crowded+4,-1);}
};
unsigned generation=1;Runtime*local=NULL;
struct Effects {int count,promotions[32];Effects():count(0){}} result;
bool option=true;unsigned cacheReads=0;
bool detailed(){return true;} unsigned long long planningQueries=0;
bool enabled(){return option;}
const Effects&effects(const CvUnit&){++cacheReads;return result;}
'''
for sig in ('unsigned char domainMask(', 'void addTargetRule(', 'void recordTargets(',
            'Runtime& runtime()', 'int unaidedInterception(', 'template<class Unit> bool anyCombat(',
            'bool recipient(', 'bool relevantRecipient(', 'int versus(', 'int featureAttack('):
    cpp+=function(source,sig)+'\n'
for sig,name in [('int versus(','versusOld'),('int featureAttack(','featureAttackOld')]:
    cpp+=function(before,sig).replace(sig,'int '+name+'(',1)+'\n'
cpp+=r'''
void fresh(){++generation;runtime();}
void possibleResult(const CvUnit&u,int mode){
 result.count=0;Runtime&r=runtime();
 for(size_t i=0;i<r.profiles.size()&&result.count<31;++i){
  const Profile&p=r.profiles[i];if(p.levels[0]<0||!recipient(u,GC.promos[p.levels[0]]))continue;
  int id=p.levels[mode%3];if(id<0)id=p.levels[0];
  if((i+mode)%3)result.promotions[result.count++]=id;
 }
 if(r.crowded[mode%4]>=0&&u.domain!=DOMAIN_AIR)result.promotions[result.count++]=r.crowded[mode%4];
 if(u.domain==DOMAIN_AIR)result.count=0;
}
unsigned comparisons=0,avoided=0;
void compare(CvUnit&u,int mode){
 possibleResult(u,mode);
 for(int on=0;on<2;++on){option=on!=0;
  for(int i=-1;i<=GC.combats;++i){int a=versusOld(u,i);unsigned start=cacheReads;int b=versus(u,i);assert(a==b);++comparisons;if(cacheReads==start)++avoided;}
  for(int i=-1;i<=GC.features;++i){int a=featureAttackOld(u,i);unsigned start=cacheReads;int b=featureAttack(u,i);assert(a==b);++comparisons;if(cacheReads==start)++avoided;}
 }
 option=true;
}
void realXML(){
'''
cpp+='GC.combats=%d;GC.features=%d;GC.promos.assign(%d,CvPromotionInfo());\n'%(len(classes),len(features),len(promos))
for i,p in enumerate(promos):
    cpp+='{CvPromotionInfo&p=GC.promos[%d];p.combat.assign(GC.combats,0);p.feature.assign(GC.features,0);'%i
    for attr,tag in [('kind','iStackSupportKind'),('profile','iStackSupportProfile'),('tier','iStackSupportTier')]:
        cpp+='p.%s=%s;'%(attr,p.findtext(tag,'0'))
    cpp+='p.domain=%d;p.attackers=%s;p.intercept=%s;'%(
        {'DOMAIN_LAND':0,'DOMAIN_SEA':1,'DOMAIN_AIR':2}.get(p.findtext('StackSupportDomain'),-1),
        str(p.findtext('bStackSupportAttackersOnly')=='1').lower(),str(p.findtext('bStackSupportRecipientIntercept')=='1').lower())
    for attr,tag in [('recipients','StackSupportRecipients'),('deny','StackSupportRecipientNot'),('providers','StackSupportProviders')]:
        for e in p.findall(tag+'/UnitCombatType'):cpp+='p.%s.push_back(%d);'%(attr,classes[e.text])
    for e in p.findall('UnitCombatMods/UnitCombatMod'):
        cpp+='p.combat[%d]=%s;'%(classes[e.findtext('UnitCombatType')],e.findtext('iUnitCombatMod'))
    cpp+='}\n'
cpp+='fresh();assert(runtime().profiles.size()==28);\n'
cpp+=r'''
 for(int domain=0;domain<3;++domain)for(int c=0;c<GC.combats;++c)for(int mode=0;mode<4;++mode){
  CvUnit u;u.domain=domain;u.classes.push_back(c);u.attacks=(mode&1)!=0;u.extra=(mode&2)?25:0;compare(u,mode);
 }
 size_t bytes=sizeof(local->versusRules)+sizeof(local->featureRules)
  +(local->versusRules.capacity()+local->featureRules.capacity())*sizeof(std::vector<int>);
 for(size_t i=0;i<local->versusRules.size();++i)bytes+=local->versusRules[i].capacity()*sizeof(int);
 for(size_t i=0;i<local->featureRules.size();++i)bytes+=local->featureRules[i].capacity()*sizeof(int);
 printf("Actual 28-profile XML: additional recipient-table payload %u bytes per reader (allocator overhead excluded); no per-unit/city fields.\n",unsigned(bytes));
}
void futureXML(){
 srand(12973);GC.combats=101;GC.features=17;
 for(int fixture=0;fixture<80;++fixture){
  GC.promos.assign(104,CvPromotionInfo());
  for(int i=0;i<104;++i){CvPromotionInfo&p=GC.promos[i];p.profile=i/2+1;p.tier=i%2+1;p.domain=rand()%3;
   p.attackers=rand()%2!=0;p.intercept=rand()%5==0;p.recipients.push_back(rand()%8);p.deny.push_back(rand()%8);
   p.combat.assign(GC.combats,0);p.feature.assign(GC.features,0);
   for(int c=0;c<GC.combats;++c)if(rand()%35==0)p.combat[c]=rand()%101-50;
   for(int c=0;c<GC.features;++c)if(rand()%13==0)p.feature[c]=rand()%61-30;
   // Congestion ignores XML recipient/domain. Future negative congestion too.
   if(i>=100){p.kind=2;p.tier=i-99;p.domain=DOMAIN_AIR;p.combat[100]=-15;p.feature[16]=-5;}
  }
  fresh();assert(runtime().profiles.size()==50);
  for(int mode=0;mode<24;++mode){CvUnit u;u.domain=mode%3;u.classes.push_back(mode%8);u.classes.push_back((mode+3)%8);
   u.attacks=(mode&1)!=0;u.interception=(mode&2)?20:0;u.extra=(mode&4)?-20:0;compare(u,mode);}
 }
}
void impossibleCalls(){
 GC.combats=2;GC.features=1;GC.promos.assign(1,CvPromotionInfo());CvPromotionInfo&p=GC.promos[0];
 p.profile=1;p.combat.assign(2,0);p.feature.assign(1,0);p.combat[1]=10;p.feature[0]=-5;
 p.recipients.push_back(7);fresh();CvUnit u;u.domain=DOMAIN_SEA;result.count=0;
 unsigned start=cacheReads;for(int i=0;i<1000000;++i){assert(versusOld(u,1)==0);assert(featureAttackOld(u,0)==0);}
 assert(cacheReads-start==2000000);start=cacheReads;
 for(int i=0;i<1000000;++i){assert(versus(u,1)==0);assert(featureAttack(u,0)==0);}assert(cacheReads==start);
 // Live class/attack/interception edits must change the prefilter immediately.
 u.domain=DOMAIN_LAND;assert(!relevantRecipient(u,1,local->versusRules[1]));u.classes.push_back(7);
 assert(relevantRecipient(u,1,local->versusRules[1]));p.attackers=true;u.attacks=false;
 assert(!relevantRecipient(u,1,local->versusRules[1]));u.attacks=true;p.intercept=true;
 assert(!relevantRecipient(u,1,local->versusRules[1]));u.extra=25;
 assert(relevantRecipient(u,1,local->versusRules[1]));u.extra=0;
 assert(!relevantRecipient(u,1,local->versusRules[1]));
 puts("Impossible-domain fixture: old 2000000 effects reads -> new 0, identical zero results; live recipient mutations PASS.");
}
int main(){realXML();futureXML();impossibleCalls();delete local;
 printf("PASS %u actual old/new getter comparisons; %u skipped effects reads; real 28-profile XML, canonical first-tier recipients, >32 profiles, negative modifiers, congestion, future features, option OFF.\n",comparisons,avoided);
}
'''
compile_and_run(cpp,'stack_recipient_relevance')
