"""Independent XML census and executable extracts of production C++ methods."""
from pathlib import Path
import csv
import xml.etree.ElementTree as ET
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'Build/NativePromotionsTests'
OUT.mkdir(exist_ok=True)

def xml(name):
    root = ET.parse(ROOT / name).getroot()
    for el in root.iter():
        el.tag = el.tag.split('}')[-1]
    return root

def function(file, signature):
    source = (ROOT / file).read_text(encoding='latin1')
    start = source.index(signature)
    pos = source.index('{', start) + 1
    depth = 1
    while depth:
        depth += (source[pos] == '{') - (source[pos] == '}')
        pos += 1
    return source[start:pos]

promos = xml('Assets/Modules/NativePromotions/Native_CIV4PromotionInfos.xml')
buildings = xml('Assets/Modules/NativePromotions/Native_CIV4BuildingInfos.xml')
native = [p for p in promos.iter('PromotionInfo') if p.findtext('bNative') == '1']
assert len(native) == 8
assert len(list(buildings.iter('BuildingInfo'))) == 8
names = {p.findtext('Type') for p in native}
peak_features = {p.findtext('Type') for p in xml('Assets/XML/Terrain/CIV4FeatureInfos.xml').iter('FeatureInfo')
                 if p.findtext('bCountsAsPeak') == '1'}
hill_rule = next(buildings.iter('BuildingInfo')).find('ConstructCondition/And/GreaterEqual/IntegrateCount/Or')
assert {v.findtext('ID') for v in hill_rule.findall('Has')} == peak_features
assert {p.findtext('NativePrereqPromotion') for p in promos.iter('PromotionInfo')
        if p.find('NativePrereqPromotion') is not None} == names

tiles = list(csv.DictReader((ROOT / 'Build/NativePromotionsCensus_2026-10-30/codex/neighborhoods.tsv').open(encoding='utf-8'), delimiter='\t'))
groups = {}
for tile in tiles:
    groups.setdefault((tile['owner'], tile['city_id']), []).append(tile)
assert len(groups) == 91 and len(tiles) == 819
totals = []
for b in buildings.iter('BuildingInfo'):
    count = b.find('ConstructCondition/And/GreaterEqual/IntegrateCount')
    assert count.findtext('RelationType') == 'RELATION_NEAR'
    assert count.findtext('iDistance') == '1'
    assert count.findtext('GameObjectType') == 'GAMEOBJECT_PLOT'
    assert b.findtext('ConstructCondition/And/GreaterEqual/Constant') == '4'
    assert b.findtext('bAutoBuild') == '1' and b.findtext('iCost') == '-1'
    assert b.findtext('bApplyFreePromotionOnMove', '0') == '0'
    assert b.find('MapCategoryTypes') is None
    assert b.find('FreePromoTypes/FreePromoType/FreePromotionCondition/Or') is not None
    def matches(tile):
        for term in count.find('Or'):
            if term.tag == 'Is':
                if term.text == 'TAG_HILL' and tile['hill'] == '1': return True
                if term.text == 'TAG_PEAK' and tile['peak'] == '1' and tile['feature'] not in peak_features: return True
            elif term.tag == 'Has':
                key = {'GOM_TERRAIN': 'terrain', 'GOM_FEATURE': 'feature'}[term.findtext('GOMType')]
                if tile[key] == term.findtext('ID'): return True
        return False
    totals.append({key for key, neighborhood in groups.items() if sum(map(matches, neighborhood)) >= 4})
assert list(map(len, totals)) == [19, 18, 5, 9, 1, 2, 56, 9]
assert len(set.union(*totals)) == 74
assert sum(sum(key in effect for effect in totals) > 1 for key in groups) == 35
assert sum(map(len, totals)) == 119
for p in native:
    assert p.find('PromotionLine') is None and p.find('UnitCombats') is None
    assert p.findtext('iWithdrawalChange', '0') == '0'
    changes = list(p.iter('iWithdrawChange'))
    assert changes and all(v.text == '5' for v in changes)
    assert p.find('NotOnUnitCombatTypes/NotOnUnitCombatType') is not None
    icon = ROOT / 'Assets' / p.findtext('Button')
    # Windows paths are case insensitive; PIL also validates the DDS payload.
    with Image.open(icon) as image:
        assert image.size == (64, 64) and image.format == 'DDS'
# Forest and jungle effects are disjoint at every rank, with unchanged values.
base = xml('Assets/XML/Units/CIV4PromotionInfos.xml')
for rank in (1, 2, 3):
    woods = next(p for p in base.iter('PromotionInfo') if p.findtext('Type') == 'PROMOTION_WOODSMAN'+str(rank))
    jungle = next(p for p in promos.iter('PromotionInfo') if p.findtext('Type') == 'PROMOTION_JUNGLE'+str(rank))
    assert {e.text for e in woods.iter('FeatureType')} == {'FEATURE_FOREST','FEATURE_FOREST_YOUNG','FEATURE_FOREST_ANCIENT','FEATURE_FOREST_BURNT'}
    assert {e.text for e in jungle.iter('FeatureType')} == {'FEATURE_JUNGLE','FEATURE_BAMBOO'}
    assert all(e.text == '10' for e in jungle.iter('iFeatureAttack'))
    assert all(e.text == str((15,15,20)[rank-1]) for e in jungle.iter('iFeatureDefense'))
    assert jungle.find('UnitCombatMods') is None and jungle.findtext('iFirstStrikesChange','0') == '0'
    assert jungle.findtext('iLinePriority') == str(rank)
    if rank > 1: assert jungle.findtext('PromotionPrereq') == 'PROMOTION_JUNGLE'+str(rank-1)
    icon = ROOT/'Assets'/jungle.findtext('Button')
    with Image.open(icon) as im: assert im.size == (64,64) and im.getpixel((0,0))[3] == 0
assert next(p for p in promos.iter('PromotionInfo') if p.findtext('Type')=='PROMOTION_JUNGLE3').findtext('PromotionPrereqOr1') == 'PROMOTION_COMBAT2'
for name,features in [('WOODSMAN',{'FEATURE_FOREST','FEATURE_FOREST_YOUNG','FEATURE_FOREST_ANCIENT','FEATURE_FOREST_BURNT'}),('JUNGLE',{'FEATURE_JUNGLE','FEATURE_BAMBOO'})]:
    p = next(p for p in native if p.findtext('Type') == 'PROMOTION_NATIVE_'+name)
    assert {e.text for e in p.iter('FeatureType')} == features
print('XML/census checks passed: 8 origins, threshold 4, 74/91 cities, 35 multiple, 119 effects; rounded Jungle DDS icons.')

count = function('Sources/IntExpr.cpp', 'int IntExprIntegrateCount::evaluate(')
award = function('Sources/CvUnit.cpp', 'bool CvUnit::awardBattlefieldPromotion(')
source = r'''
#include <assert.h>
#include <stdio.h>
#include <vector>
#define PROFILE_EXTRA_FUNC()
struct CvGameObject;
struct BoolExpr { bool evaluate(const CvGameObject*) const { return true; } };
struct Callback { const BoolExpr* expr; int* value; };
int _1;
void evalExprIntegrateCount(const CvGameObject*, const BoolExpr*, int*) {}
Callback bind(void (*)(const CvGameObject*, const BoolExpr*, int*), int, const BoolExpr* expr, int* value) {
    Callback callback = {expr, value}; return callback;
}
struct CvGameObject {
    void foreachRelated(int, int, Callback callback, int distance = 0) const {
        // All plots match; radius 1 must enumerate the 3x3 including center.
        for (int x=-distance; x<=distance; ++x)
            for (int y=-distance; y<=distance; ++y)
                if (callback.expr->evaluate(this)) ++*callback.value;
    }
};
struct IntExprIntegrateCount {
    int m_eType, m_eRelation, m_iData; const BoolExpr* m_pExpr;
    int evaluate(const CvGameObject*) const;
};
__COUNT__
typedef int PromotionTypes;
const int NO_PROMOTION = -1;
const int GAMEOPTION_PROMOTIONS_NATIVE = 0;
const int MODDERGAMEOPTION_BATTLEFIELD_PROMOTIONS = 0;
namespace PromotionRequirements { const int Battlefield = 512; }
namespace PromotionApply { const int Free = 1; }
struct Promo { int prerequisite; int getNativePrereqPromotion() const { return prerequisite; } };
struct Game {
    bool option, battlefield;
    bool isOption(int) const { return option; }
    bool getModderGameOption(int) const { return battlefield; }
};
struct Globals {
    Game game; Promo promo;
    Game& getGame() { return game; }
    const Promo& getPromotionInfo(int) const { return promo; }
} GC;
struct CvUnit {
    bool eligible, failNative; bool owned[3]; std::vector<int> awards;
    CvUnit() : eligible(true), failNative(false) { for(int i=0;i<3;++i) owned[i]=false; }
    bool canAcquirePromotion(int, int flags) const { assert(flags==PromotionRequirements::Battlefield); return eligible; }
    bool isHasPromotion(int id) const { return owned[id]; }
    void setHasPromotion(int id, bool value, int flags) {
        assert(value); assert(flags == (id==0 ? PromotionApply::Free : 0));
        if (id==0 && failNative) return;
        owned[id]=true; awards.push_back(id);
    }
    bool awardBattlefieldPromotion(int);
};
__AWARD__
int main() {
    BoolExpr predicate; CvGameObject object;
    IntExprIntegrateCount count = {0, 0, 1, &predicate};
    assert(count.evaluate(&object)==9);
    count.m_iData=0; assert(count.evaluate(&object)==1);
    count.m_iData=2; assert(count.evaluate(&object)==25);
    GC.promo.prerequisite=0; GC.game.option=true; GC.game.battlefield=false;
    CvUnit disabled; assert(!disabled.awardBattlefieldPromotion(1)); assert(disabled.awards.empty());
    GC.game.battlefield=true;
    CvUnit ineligible; ineligible.eligible=false; assert(!ineligible.awardBattlefieldPromotion(1)); assert(ineligible.awards.empty());
    CvUnit paired; assert(paired.awardBattlefieldPromotion(1));
    assert(paired.awards.size()==2 && paired.awards[0]==0 && paired.awards[1]==1);
    CvUnit alreadyNative; alreadyNative.owned[0]=true; assert(alreadyNative.awardBattlefieldPromotion(1));
    assert(alreadyNative.awards.size()==1 && alreadyNative.awards[0]==1);
    CvUnit failed; failed.failNative=true; assert(!failed.awardBattlefieldPromotion(1)); assert(!failed.owned[1]);
    GC.game.option=false;
    CvUnit vanilla; assert(vanilla.awardBattlefieldPromotion(1)); assert(!vanilla.owned[0] && vanilla.owned[1]);
    GC.game.option=true; GC.promo.prerequisite=NO_PROMOTION;
    CvUnit higher; assert(higher.awardBattlefieldPromotion(2)); assert(higher.awards.size()==1 && higher.owned[2]);
    puts("Production expression-radius and battlefield-award checks passed.");
}
'''
(OUT / 'NativePromotionsFeatureReview.cpp').write_text(source.replace('__COUNT__', count).replace('__AWARD__', award), encoding='ascii')
