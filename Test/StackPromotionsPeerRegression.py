"""XML peer eligibility plus the actual C++ recipient/calculation functions."""
import ast
import subprocess
import xml.etree.ElementTree as ET
from NativeRegression import ROOT, function, compile_and_run

BASE = 'fcd06cad7'
XML = 'Assets/XML/Units/StackPromotions_CIV4PromotionInfos.xml'


def parse(data):
    root = ET.fromstring(data)
    for node in root.iter():
        node.tag = node.tag.rsplit('}', 1)[-1]
    return root


before = parse(subprocess.check_output(['git', 'show', BASE + ':' + XML], cwd=ROOT))
after = parse((ROOT / XML).read_bytes())
old = {p.findtext('Type'): p for p in before.findall('.//PromotionInfo')}
# Keep this historical recipient-only contract for the original profiles.
# New profiles have independent actual-provider/effect coverage in NewAidRegression.
all_promos = after.findall('.//PromotionInfo')
assert set(old) <= {p.findtext('Type') for p in all_promos}
promos = [p for p in all_promos if p.findtext('Type') in old]
assert len(old) == len(promos) == 70
changed = 0
for p in promos:
    previous = old[p.findtext('Type')]
    # No provider, technology, numeric bonus, family, threshold or art changes.
    a, b = parse(ET.tostring(previous)), parse(ET.tostring(p))
    # Appending later XML entries changes the old final element's outer tail.
    # Parsing each entry drops that enclosing-list whitespace from comparison.
    changed += ET.tostring(a) != ET.tostring(b)
    for tree in (a, b):
        for tag in ('StackSupportRecipients', 'StackSupportRecipientNot'):
            node = tree.find(tag)
            if node is not None:
                tree.remove(node)
        for node in tree.iter():
            node.text = (node.text or '').strip()
            node.tail = ''
    assert ET.tostring(a) == ET.tostring(b), p.findtext('Type')
assert changed == 45
source = (ROOT / 'Sources/StackPromotions.cpp').read_text(encoding='latin1')
assert source == subprocess.check_output(
    ['git', 'show', BASE + ':Sources/StackPromotions.cpp'], cwd=ROOT).decode('latin1')

# Reuse the maintained calculation fixture, replacing its recipient stub with
# production class matching. Provider pools are controlled immutable inputs;
# the unchanged production calculation must subtract the reader's own strength.
tree = ast.parse((ROOT / 'Test/StackPromotionsFamilyRegression.py').read_text())
fixture = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
               and any(isinstance(t, ast.Name) and t.id == 'cpp' for t in n.targets))
fixture = fixture.replace('typedef int PromotionTypes;', 'typedef int UnitCombatTypes; typedef int PromotionTypes;')
fixture = fixture.replace('int strength;bool home;',
    'int strength,domain,intercept;bool home,attacker;std::vector<int> classes;'
    'bool isHasUnitCombat(int c)const{return std::find(classes.begin(),classes.end(),c)!=classes.end();}'
    'bool canAttack()const{return attacker;}')
fixture = fixture.replace('int getDomainType()const{return 0;}', 'int getDomainType()const{return domain;}')
fixture = fixture.replace('int family,tech,effect;bool accepts;',
    'int family,tech,effect,domain;bool accepts,attackersOnly,interceptOnly;std::vector<int> recipients,deny;'
    'int getStackSupportDomain()const{return domain;}'
    'const std::vector<int>&getStackSupportRecipients()const{return recipients;}'
    'const std::vector<int>&getStackSupportRecipientNot()const{return deny;}'
    'bool isStackSupportAttackersOnly()const{return attackersOnly;}'
    'bool isStackSupportRecipientIntercept()const{return interceptOnly;}')
fixture = fixture.replace('bool recipient(const CvUnit&,const CvPromotionInfo& p){return p.accepts;}','')
fixture += '\n' + function(source, 'template<class Unit> bool anyCombat(')
fixture += '\nint unaidedInterception(const CvUnit& u){return u.intercept;}\n'
fixture += function(source, 'bool recipient(') + '\n'
fixture += function(source, 'Effects calculate(') + '\n'

class_names = sorted({n.text for p in promos for n in p.findall('.//UnitCombatType')})
classes = dict((name, i) for i, name in enumerate(class_names))
units = {}
for part in ('U_Land', 'U_Sea'):
    root = parse((ROOT / ('Assets/XML/Units/' + part + '_CIV4UnitInfos.xml')).read_bytes())
    for u in root.findall('.//UnitInfo'):
        units[u.findtext('Type')] = {u.findtext('Combat')} | {
            c.text for c in u.findall('SubCombatTypes/SubCombatType')}


def initialize(p, name):
    recipients = [c.text for c in p.findall('StackSupportRecipients/UnitCombatType')]
    deny = [c.text for c in p.findall('StackSupportRecipientNot/UnitCombatType')]
    text = 'CvPromotionInfo %s;%s.family=1;%s.tech=0;%s.effect=1;' % ((name,) * 4)
    text += '%s.domain=%d;%s.attackersOnly=%s;%s.interceptOnly=%s;' % (
        name, int(p.findtext('StackSupportDomain') == 'DOMAIN_SEA'), name,
        'true' if p.findtext('bStackSupportAttackersOnly') == '1' else 'false', name,
        'true' if p.findtext('bStackSupportRecipientIntercept') == '1' else 'false')
    for field, values in [('recipients', recipients), ('deny', deny)]:
        for value in values:
            text += '%s.%s.push_back(%d);' % (name, field, classes[value])
    return text


fixture += r'''
int tests=0,eligible=0,previouslyExcluded=0;
void verify(CvPromotionInfo rule,const CvPromotionInfo& oldRule,CvUnit u){
 assert(recipient(u,rule));++eligible;if(!recipient(u,oldRule))++previouslyExcluded;
 Runtime r;r.unitBuilds=0;r.profiles.resize(1);r.profiles[0].self=true;
 r.totals.strength.resize(1);r.totals.count[0]=r.totals.count[1]=0;
 GC.promos.assign(3,rule);for(int i=0;i<3;++i)r.profiles[0].levels[i]=i;
 for(int i=0;i<4;++i)r.crowded[i]=NO_PROMOTION;
 team.techs[0]=true;
 for(int strength=1;strength<=100;++strength)for(int peers=0;peers<=3;++peers){
  u.strength=strength;u.home=true;r.totals.strength[0]=(1+peers)*strength;
  Effects e=calculate(r,u,plotA);
  assert(e.count==(peers?1:0));if(peers)assert(e.promotions[0]==peers-1);++tests;
 }
 u.strength=100;u.home=true;r.totals.strength[0]=200;team.techs[0]=false;
 assert(calculate(r,u,plotA).count==0);team.techs[0]=true;
 assert(calculate(r,u,plotA).count==1);
 // A hypothetical destination excludes no non-present reader contribution.
 u.home=false;r.totals.strength[0]=100;assert(calculate(r,u,plotA).count==1);
}
int main(){
'''
for p in promos:
    if p.findtext('iStackSupportKind') != '1' or p.findtext('iStackSupportTier') != '1':
        continue
    donor = {c.text for c in p.findall('StackSupportProviderAll/UnitCombatType')}
    any_classes = p.findall('StackSupportProviders/UnitCombatType')
    if any_classes:
        donor.add(any_classes[0].text)
    elif p.findtext('StackSupportProviderUnits'):
        donor.update(units[p.findtext('StackSupportProviderUnits').split()[0]])
    donor &= set(classes)
    fixture += '{' + initialize(p, 'current') + initialize(old[p.findtext('Type')], 'previous')
    fixture += 'CvUnit u;u.domain=current.domain;u.intercept=20;u.attacker=true;'
    for c in donor:
        fixture += 'u.classes.push_back(%d);' % classes[c]
    fixture += 'verify(current,previous,u);'
    if p.findtext('bStackSupportCarrier') == '1':
        fixture += 'u.classes.push_back(%d);verify(current,previous,u);' % classes['UNITCOMBAT_SUBMARINE']
    fixture += '}\n'
fixture += r'''
 assert(eligible==23&&previouslyExcluded>0);
 printf("PASS %d actual recipient/calculate cases across all 22 profiles and submarine-carrier eligibility; one unit gives itself nothing, identical peers give tiers I/II/III, tech gating and destination self-exclusion preserved. %d donor cases newly eligible. Runtime/cache unchanged.\n",tests,previouslyExcluded);
}
'''
compile_and_run(fixture, 'stack_peer_support')
print('PASS 45 recipient-only XML edits; all provider rules, effects, technologies and runtime/cache code unchanged')
