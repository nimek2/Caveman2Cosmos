"""Execute production provider, recipient, plot pool, family selection and effects.

Rules and unit classifications are loaded from real XML. No DLL/game/benchmark
export is needed. Fixtures supply immutable engine objects, not support logic.
"""
from pathlib import Path
import json
import subprocess
import xml.etree.ElementTree as ET
from NativeRegression import ROOT, function, compile_and_run


def xml(path):
    root = ET.parse(ROOT / path).getroot()
    for e in root.iter(): e.tag = e.tag.split('}')[-1]
    return root


promos = xml('Assets/XML/Units/StackPromotions_CIV4PromotionInfos.xml').findall('.//PromotionInfo')
units = {}
for path in (ROOT / 'Assets/XML/Units').glob('*CIV4UnitInfos.xml'):
    for unit in xml(path.relative_to(ROOT)).findall('.//UnitInfo'):
        units[unit.findtext('Type')] = unit
classes = {e.findtext('Type'): i for i, e in enumerate(
    xml('Assets/XML/Units/CIV4UnitCombatInfos.xml').findall('.//UnitCombatInfo'))}
techs = {e.findtext('Type'): i for i, e in enumerate(
    xml('Assets/XML/Technologies/CIV4TechInfos.xml').findall('.//TechInfo'))}
unitids = {name: i for i, name in enumerate(sorted(units))}
source = (ROOT / 'Sources/StackPromotions.cpp').read_text()
previous = subprocess.check_output(['git', 'show', 'bb4f0af8e:Sources/StackPromotions.cpp'], cwd=ROOT, text=True)
for unchanged in ('bool military(', 'bool recipient('):
    assert function(source, unchanged) == function(previous, unchanged)
# The old receiver histogram was never consumed. Its removal is checked against
# the actual historical pool in StackPromotionsPoolRegression, not a byte match.
assert 'receivers' not in source
# Numerical equivalence of calculate (including empty profiles) is tested by
# StackPromotionsFamilyRegression against the historical production body.
assert len(promos) == 88
new = [p for p in promos if int(p.findtext('iStackSupportProfile', '0')) >= 23]
assert len(new) == 18
old_text = ET.fromstring(subprocess.check_output(['git', 'show', 'bb4f0af8e:Assets/XML/GameText/StackPromotions_CIV4GameText.xml'], cwd=ROOT))
for e in old_text.iter(): e.tag = e.tag.split('}')[-1]
current_text = {e.findtext('Tag'): e for e in xml('Assets/XML/GameText/StackPromotions_CIV4GameText.xml')}
for e in old_text:
    assert [(n.tag, n.text) for n in e] == [(n.tag, n.text) for n in current_text[e.findtext('Tag')]]
families = {int(p.findtext('iStackSupportFamily')) for p in promos if p.findtext('iStackSupportKind') == '1'}
assert len(families) + 1 <= 32 # fixed Effects buffer, including Overcrowded
spec = json.loads((ROOT / 'DevExtras/StackPromotionsNewAid.json').read_text())
for s in spec:
    for tier, value in enumerate(s['values'], 1):
        p = next(p for p in promos if p.findtext('Type') == 'PROMOTION_STACK_' + s['key'] + str(tier))
        assert p.findtext('TechPrereq') == s['tech']
        assert p.findtext('iStackSupportFamily') == str(s['family'])
        actual = p.findtext(s['effect']) if 'effect' in s else p.findtext('UnitCombatMods/UnitCombatMod/iUnitCombatMod')
        assert int(actual) == value
        if 'versus' in s:
            assert p.findtext('UnitCombatMods/UnitCombatMod/UnitCombatType') == s['versus']
art = json.loads((ROOT / 'DevExtras/StackPromotionsNewAidArt.json').read_text())
import hashlib
for item in art['icons']:
    assert hashlib.sha256((ROOT / item['output']).read_bytes()).hexdigest() == item['outputSha256']

cpp = r'''
#include <vector>
#include <map>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include "StackPromotionMath.h"
#define PROFILE(x)
typedef int PromotionTypes; typedef int UnitCombatTypes; typedef int UnitTypes; typedef int TechTypes;
typedef int FeatureTypes; typedef int TeamTypes; typedef int DomainTypes;
const int DOMAIN_LAND=0,DOMAIN_SEA=1,DOMAIN_AIR=2,NO_PROMOTION=-1,NO_TECH=-1,MAX_TEAMS=4;
enum Stat {COMBAT,ATTACK,DEFENSE,CITY_ATTACK,CITY_DEFENSE,FIRST_STRIKE_CHANCES,WITHDRAWAL,INTERCEPTION,HEAL,NUM_STATS};
struct Effects {int stats[NUM_STATS],promotions[32],count;Effects():count(0){std::fill(stats,stats+NUM_STATS,0);}};
struct CvUnit;
struct CvPlot {
 int id;unsigned revision;std::vector<const CvUnit*> occupants;
 CvPlot():id(0),revision(1){}
 int getX()const{return id;}int getY()const{return 0;}
 unsigned getStackSupportRevision()const{return revision;}
 const std::vector<const CvUnit*>& units()const{return occupants;}
} home,away;
struct UnitInfo {int getInterceptionProbability()const{return 0;}};
struct UnitCombatKeyedInfo {bool m_bHasUnitCombat;UnitCombatKeyedInfo():m_bHasUnitCombat(false){}};
struct CombatClasses : std::vector<int> {
 std::map<int,UnitCombatKeyedInfo> keyed;
 void push_back(int c){std::vector<int>::push_back(c);keyed[c].m_bHasUnitCombat=true;}
 void clear(){std::vector<int>::clear();keyed.clear();}
};
struct CvUnit {
 int type,domain,team,strength;bool cargo,dead,delayed,defensive,attacker;
 CombatClasses classes;CvPlot* at;
 int cargoDomain;bool loaded,suicide;const CvUnit*transport;
 const std::map<int,UnitCombatKeyedInfo>& getUnitCombatKeyedInfo()const{return classes.keyed;}
 CvUnit():type(0),domain(0),team(0),strength(100),cargo(false),dead(false),delayed(false),defensive(false),attacker(true),at(&home){cargoDomain=-1;loaded=suicide=false;transport=NULL;}
 bool isHasUnitCombat(int c)const{return std::find(classes.begin(),classes.end(),c)!=classes.end();}
 bool isCargo()const{return cargo;}bool isDead()const{return dead;}bool isDelayedDeath()const{return delayed;}
 int getDomainType()const{return domain;}int getTeam()const{return team;}int getUnitType()const{return type;}
 int getDomainCargo()const{return cargoDomain;}bool hasCargo()const{return loaded;}
 bool isOnlyDefensive()const{return defensive;}bool canAttack()const{return attacker;}
 const CvPlot* plot()const{return at;}int baseCombatStr()const{return strength;}
 const CvUnit* getTransportUnit()const{return transport;}int airBaseCombatStr()const{return strength;}
 bool isSuicide()const{return suicide;}UnitInfo getUnitInfo()const{return UnitInfo();}
 int getExtraIntercept(bool,bool,bool)const{return 0;}
};
struct Cursor {
 const std::vector<const CvUnit*>& v;size_t index;bool once;
 Cursor(const std::vector<const CvUnit*>& a):v(a),index(0),once(true){}
 bool valid()const{return index<v.size();}void next(){++index;once=true;}
 const CvUnit* current()const{return v[index];}
};
#define foreach_(declaration,collection) for(Cursor cursor(collection);cursor.valid();cursor.next()) for(declaration=cursor.current();cursor.once;cursor.once=false)
struct CvPromotionInfo {
 int profile,family,tech,tier,kind,weight,domain;bool attackers,carrier,defensive,intercept,recipientIntercept;
 int stats[NUM_STATS];std::vector<int> providers,all,deny,recipients,recipientDeny,mods;
 CvPromotionInfo():profile(0),family(0),tech(-1),tier(0),kind(0),weight(0),domain(0),attackers(false),carrier(false),defensive(false),intercept(false),recipientIntercept(false){std::fill(stats,stats+NUM_STATS,0);}
 int getStackSupportProfile()const{return profile;}int getStackSupportFamily()const{return family;}
 int getStackSupportKind()const{return kind;}int getTechPrereq()const{return tech;}int getStackSupportWeight()const{return weight;}
 int getStackSupportDomain()const{return domain;}
 const std::vector<int>& getStackSupportProviders()const{return providers;}
 const std::vector<int>& getStackSupportProviderAll()const{return all;}
 const std::vector<int>& getStackSupportProviderNot()const{return deny;}
 const std::vector<int>& getStackSupportRecipients()const{return recipients;}
 const std::vector<int>& getStackSupportRecipientNot()const{return recipientDeny;}
 bool isStackSupportAttackersOnly()const{return attackers;}bool isStackSupportCarrier()const{return carrier;}
 bool isStackSupportProviderDefensive()const{return defensive;}bool isStackSupportProviderIntercept()const{return intercept;}
 bool isStackSupportRecipientIntercept()const{return recipientIntercept;}
 int getUnitCombatModifierPercent(int c)const{return mods[c];}int getFeatureAttackPercent(int)const{return 0;}
'''
stat_tags = [('CombatPercent','COMBAT','iCombat'), ('AttackCombatModifierChange','ATTACK','iAttackCombatModifierChange'),
             ('DefenseCombatModifierChange','DEFENSE','iDefenseCombatModifierChange'), ('CityAttackPercent','CITY_ATTACK','iCityAttack'),
             ('CityDefensePercent','CITY_DEFENSE','iCityDefense'), ('ChanceFirstStrikesChange','FIRST_STRIKE_CHANCES','iChanceFirstStrikesChange'),
             ('WithdrawalChange','WITHDRAWAL','iWithdrawalChange'), ('InterceptChange','INTERCEPTION','iInterceptChange'),
             ('FriendlyHealChange','HEAL','iFriendlyHealChange')]
for getter, field, _ in stat_tags: cpp += 'int get%s()const{return stats[%s];}\n' % (getter, field)
cpp += r'''};
struct Map {int plotNum(int x,int)const{return x;}};
struct Globals {
 std::vector<CvPromotionInfo> promos;Map map;
 const CvPromotionInfo&getPromotionInfo(int i)const{return promos[i];}
 const Map& getMap()const{return map;}
 int getNumUnitCombatInfos()const{return ''' + str(len(classes)) + r''';}int getNumFeatureInfos()const{return 0;}
 int getNumUnitInfos()const{return ''' + str(len(unitids)) + r''';}
} GC;
struct Team {bool techs[2000];bool isHasTech(int t)const{return techs[t];}} teams[4];
#define GET_TEAM(t) teams[t]
struct Profile {int levels[3];std::vector<int> units;bool lightRecon;Profile():lightRecon(false){std::fill(levels,levels+3,-1);}};
struct Pool {
 const CvPlot*plot;unsigned revision;int count[2];std::vector<long long>strength;std::vector<int>receivers;
 Pool():plot(NULL),revision(0){count[0]=count[1]=0;}
};
''' + function(source,'struct ProviderIndex') + r''';
struct Runtime {
 int combatant,navalCombatant,recon,explorer;unsigned poolBuilds,poolUnits,unitBuilds;
 std::vector<Profile>profiles;int crowded[4];std::map<int,Pool>pools;std::vector<unsigned char>versusTargets,featureTargets;
 ProviderIndex providerIndex;
 std::vector<std::vector<int> >versusRules,featureRules;
 Runtime():poolBuilds(0),poolUnits(0),unitBuilds(0){std::fill(crowded,crowded+4,-1);}
} active;
std::map<int,Profile> ruleProfiles;
Runtime&runtime(){return active;}
bool option=true;bool detailed(){return true;} unsigned long long planningQueries=0;
bool enabled(){return option;}
int limit(int,const CvPlot&,int){return 1000;}
'''
for signature in ('unsigned char domainMask(', 'void addTargetRule(', 'void recordTargets(', 'bool military(', 'bool lightRecon(', 'int unaidedInterception(',
                  'template<class Unit> bool anyCombat(', 'template<class Unit> bool allCombat(',
                  'bool providerRules(', 'bool provider(', 'bool prepareProviderIndex(', 'unsigned providerCandidates(', 'bool recipient(', 'bool relevantRecipient(', 'void add(', 'Pool& pool(', 'int weight(', 'Effects calculate('):
    cpp += function(source, signature) + '\n'
cpp += 'Effects current;const Effects& effects(const CvUnit&u){current=calculate(active,u,*u.plot());return current;}\n'
cpp += function(source, 'int versus(') + '\n'
cpp += 'void setup(){\nGC.promos.resize(%d);\n' % len(promos)
for attr, name in [('combatant','UNITCOMBAT_COMBATANT'), ('navalCombatant','UNITCOMBAT_NAVAL_COMBATANT'),
                   ('recon','UNITCOMBAT_RECON'), ('explorer','UNITCOMBAT_EXPLORER')]:
    cpp += 'active.%s=%d;\n' % (attr, classes[name])
cpp += 'active.versusTargets.assign(%d,0);\n' % len(classes)
cpp += 'active.versusRules.resize(%d);\n' % len(classes)
for i, p in enumerate(promos):
    cpp += '{CvPromotionInfo&p=GC.promos[%d];p.mods.assign(%d,0);' % (i, len(classes))
    for attr, tag in [('profile','iStackSupportProfile'), ('family','iStackSupportFamily'), ('tech','TechPrereq'),
                      ('tier','iStackSupportTier'), ('kind','iStackSupportKind'), ('weight','iStackSupportWeight')]:
        value = techs[p.findtext(tag)] if tag == 'TechPrereq' and p.findtext(tag) else int(p.findtext(tag,'0'))
        if tag == 'TechPrereq' and not p.findtext(tag): value = -1
        cpp += 'p.%s=%d;' % (attr, value)
    cpp += 'p.domain=%d;' % int(p.findtext('StackSupportDomain') == 'DOMAIN_SEA')
    for attr, tag in [('attackers','bStackSupportAttackersOnly'), ('carrier','bStackSupportCarrier'),
                      ('defensive','bStackSupportProviderDefensive'), ('intercept','bStackSupportProviderIntercept'),
                      ('recipientIntercept','bStackSupportRecipientIntercept')]:
        cpp += 'p.%s=%s;' % (attr, 'true' if p.findtext(tag) == '1' else 'false')
    for attr, tag in [('providers','StackSupportProviders'), ('all','StackSupportProviderAll'), ('deny','StackSupportProviderNot'),
                      ('recipients','StackSupportRecipients'), ('recipientDeny','StackSupportRecipientNot')]:
        for c in p.findall(tag+'/UnitCombatType'): cpp += 'p.%s.push_back(%d);' % (attr, classes[c.text])
    for _, field, tag in stat_tags: cpp += 'p.stats[%s]=%d;' % (field, int(p.findtext(tag,'0')))
    for mod in p.findall('UnitCombatMods/UnitCombatMod'):
        cpp += 'p.mods[%d]=%d;' % (classes[mod.findtext('UnitCombatType')], int(mod.findtext('iUnitCombatMod')))
    if p.findtext('iStackSupportKind') == '1':
        cpp += 'ruleProfiles[p.profile].levels[p.tier-1]=%d;' % i
        if p.findtext('iStackSupportTier') == '1':
            for name in p.findtext('StackSupportProviderUnits','').split():
                cpp += 'ruleProfiles[p.profile].units.push_back(%d);' % unitids[name]
            if p.findtext('Type') == 'PROMOTION_STACK_RECON1': cpp += 'ruleProfiles[p.profile].lightRecon=true;'
    cpp += '}\n'
for i, p in enumerate(promos):
    if p.findtext('iStackSupportKind') == '1':
        cpp += 'recordTargets(active,GC.promos[%d],ruleProfiles[%s].levels[0]);\n' % (i,p.findtext('iStackSupportProfile'))
    else:
        cpp += 'recordTargets(active,GC.promos[%d]);\n' % i
cpp += 'for(int t=0;t<4;++t)std::fill(teams[t].techs,teams[t].techs+2000,true);}\n'

samples = ['UNIT_STONE_AXEMAN','UNIT_STONE_MACEMAN','UNIT_AXEMAN','UNIT_HORSE_CROSSBOWMAN',
           'UNIT_TRAINEDDOG','UNIT_WARDOG','UNIT_GUARDDOG','UNIT_POLICE_DOG',
           'UNIT_BAZOOKA','UNIT_AT_INFANTRY','UNIT_SAM_INFANTRY','UNIT_MOBILE_SAM','UNIT_HALFTRACK',
           'UNIT_ANCIENT_ROCKETEER','UNIT_ROCKET_ARTILLERY','UNIT_HOVER_ARTILLERY','UNIT_LEVITATION_ARTILLERY','UNIT_WALKER_ARTILLERY','UNIT_NLOS_CANNON',
           'UNIT_SUBMARINE','UNIT_ATTACK_SUBMARINE','UNIT_FRIGATE','UNIT_TRIBAL_GUARDIAN','UNIT_EARLY_IMP_GUARD','UNIT_WORKER','UNIT_SCOUT','UNIT_CATAPULT']
for name in samples: assert name in units, name
cpp += 'CvUnit unit(int type){CvUnit u;u.type=type;switch(type){\n'
for name in samples:
    u = units[name]
    cs = {u.findtext('Combat')} | {c.text for c in u.findall('SubCombatTypes/SubCombatType')}
    cpp += 'case %d:' % unitids[name]
    for c in sorted(cs - {None}): cpp += 'u.classes.push_back(%d);' % classes[c]
    cpp += 'u.domain=%d;break;\n' % int(u.findtext('Domain') == 'DOMAIN_SEA')
cpp += 'default:assert(false);}return u;}\n'
cpp += r'''
unsigned checks=0;
void only(int profile){active.profiles.clear();active.profiles.push_back(ruleProfiles[profile]);active.pools.clear();}
bool has(const Effects&e,int profile,int tier=0){for(int i=0;i<e.count;++i){const CvPromotionInfo&p=GC.promos[e.promotions[i]];if(p.profile==profile&&(!tier||p.tier==tier))return true;}return false;}
void locate(CvUnit&receiver,std::vector<CvUnit>&donors){home.occupants.clear();home.occupants.push_back(&receiver);for(size_t i=0;i<donors.size();++i)home.occupants.push_back(&donors[i]);++home.revision;}
void checkProvider(int profile,int type,bool expected){
 only(profile);CvUnit u=unit(type);assert(provider(u,active.profiles[0],active)==expected);++checks;
 if(expected){u.cargo=true;assert(!provider(u,active.profiles[0],active));u.cargo=false;u.dead=true;assert(!provider(u,active.profiles[0],active));u.dead=false;u.delayed=true;assert(!provider(u,active.profiles[0],active));checks+=3;}
}
void checkSupport(int profile,int donorType,int receiverType,int stat,int step,int target){
 only(profile);CvUnit receiver=unit(receiverType);std::vector<CvUnit> donors;
 locate(receiver,donors);assert(!has(calculate(active,receiver,home),profile));++checks;
 for(int peers=1;peers<=3;++peers){
  donors.push_back(unit(donorType));locate(receiver,donors);Effects e=calculate(active,receiver,home);
  assert(has(e,profile,peers));if(stat>=0)assert(e.stats[stat]==step*peers);
  if(target>=0)assert(versus(receiver,target)==step*peers);
  unsigned builds=active.poolBuilds,scans=active.poolUnits;
  for(int repeat=0;repeat<100;++repeat)assert(has(calculate(active,receiver,home),profile,peers));
  assert(active.poolBuilds==builds&&active.poolUnits==scans);checks+=103;
 }
 int tech=GC.promos[active.profiles[0].levels[0]].tech;
 teams[0].techs[tech]=false;assert(!has(calculate(active,receiver,home),profile));teams[0].techs[tech]=true;++checks;
 donors.resize(1);donors[0].team=1;locate(receiver,donors);assert(!has(calculate(active,receiver,home),profile));++checks;
 donors[0].team=0;donors[0].cargo=true;locate(receiver,donors);assert(!has(calculate(active,receiver,home),profile));++checks;
 donors[0].cargo=false;donors[0].dead=true;locate(receiver,donors);assert(!has(calculate(active,receiver,home),profile));++checks;
 donors[0].dead=false;donors[0].delayed=true;locate(receiver,donors);assert(!has(calculate(active,receiver,home),profile));++checks;
 donors[0].delayed=false;locate(receiver,donors);assert(has(calculate(active,receiver,home),profile));++checks;
}
int main(){setup();
'''
positive = {23:['UNIT_STONE_AXEMAN','UNIT_STONE_MACEMAN'],24:['UNIT_TRAINEDDOG','UNIT_WARDOG','UNIT_GUARDDOG','UNIT_POLICE_DOG'],
            25:['UNIT_BAZOOKA','UNIT_AT_INFANTRY'],26:['UNIT_ANCIENT_ROCKETEER','UNIT_ROCKET_ARTILLERY','UNIT_HOVER_ARTILLERY','UNIT_LEVITATION_ARTILLERY','UNIT_WALKER_ARTILLERY'],
            27:['UNIT_SUBMARINE','UNIT_ATTACK_SUBMARINE'],28:['UNIT_TRIBAL_GUARDIAN','UNIT_EARLY_IMP_GUARD','UNIT_GUARDDOG','UNIT_POLICE_DOG']}
negative = {23:['UNIT_HORSE_CROSSBOWMAN','UNIT_BAZOOKA'],24:['UNIT_AXEMAN','UNIT_SCOUT'],25:['UNIT_SAM_INFANTRY','UNIT_MOBILE_SAM','UNIT_HALFTRACK'],
            26:['UNIT_SAM_INFANTRY','UNIT_MOBILE_SAM','UNIT_NLOS_CANNON','UNIT_BAZOOKA'],27:['UNIT_FRIGATE','UNIT_AXEMAN'],28:['UNIT_AXEMAN','UNIT_WORKER']}
for profile in positive:
    for expected, names in [(True,positive[profile]),(False,negative[profile])]:
        for name in names: cpp += 'checkProvider(%d,%d,%s);\n' % (profile,unitids[name],str(expected).lower())
for profile, donor, receiver, stat, step, target in [
    (23,'UNIT_STONE_AXEMAN','UNIT_STONE_AXEMAN','ATTACK',5,-1),
    (24,'UNIT_WARDOG','UNIT_WARDOG','-1',5,classes['UNITCOMBAT_CRIMINAL']),
    (25,'UNIT_BAZOOKA','UNIT_BAZOOKA','-1',10,classes['UNITCOMBAT_TRACKED']),
    (26,'UNIT_ROCKET_ARTILLERY','UNIT_ROCKET_ARTILLERY','CITY_ATTACK',5,-1),
    (27,'UNIT_SUBMARINE','UNIT_FRIGATE','ATTACK',5,-1),
    (28,'UNIT_TRIBAL_GUARDIAN','UNIT_TRIBAL_GUARDIAN','CITY_DEFENSE',5,-1)]:
    cpp += 'checkSupport(%d,%d,%d,%s,%d,%d);\n' % (profile,unitids[donor],unitids[receiver],stat,step,target)
cpp += 'only(27);assert(!recipient(unit(%d),GC.promos[ruleProfiles[27].levels[0]]));++checks;\n' % unitids['UNIT_SUBMARINE']
cpp += 'only(26);CvUnit receiver=unit(%d);std::vector<CvUnit> donors(3,unit(%d));locate(receiver,donors);\n' % (unitids['UNIT_AXEMAN'],unitids['UNIT_ROCKET_ARTILLERY'])
cpp += r'''
active.profiles.push_back(ruleProfiles[10]);Effects combined=calculate(active,receiver,home);
assert(has(combined,26,3)&&!has(combined,10));assert(combined.stats[CITY_ATTACK]==15&&combined.stats[ATTACK]==0);checks+=3;
// A stronger conventional artillery contribution may still win the family.
'''
cpp += 'donors.resize(1);donors.push_back(unit(%d));donors[1].strength=500;locate(receiver,donors);\n' % unitids['UNIT_CATAPULT']
cpp += r'''
combined=calculate(active,receiver,home);assert(has(combined,10,3)&&!has(combined,26));assert(combined.stats[ATTACK]==15&&combined.stats[CITY_ATTACK]==0);checks+=3;
active.profiles.clear();for(std::map<int,Profile>::const_iterator i=ruleProfiles.begin();i!=ruleProfiles.end();++i)active.profiles.push_back(i->second);
assert(active.profiles.size()==28);active.pools.clear();combined=calculate(active,receiver,home);assert(combined.count<32);
unsigned builds=active.poolBuilds,scans=active.poolUnits;
for(int i=0;i<1000;++i)calculate(active,receiver,home);
assert(active.poolBuilds==builds&&active.poolUnits==scans);checks+=1003;
option=false;assert(versus(receiver,0)==0);++checks;
printf("PASS %u actual-function checks: six Aid profiles, donor/recipient exclusions, self vs peers, tiers/effects, technology, teams/cargo/death, family replacement, unchanged cached pool scans with all 28 profiles\n",checks);
}
'''
compile_and_run(cpp, 'stack_new_aid')
print('PASS 18 XML definitions, icon hashes, capacity bound; support calculations unchanged, recipient filters use canonical tier rules')
