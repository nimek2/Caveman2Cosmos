"""National school/founder contracts and executable tests of the production rules."""
from pathlib import Path
import xml.etree.ElementTree as E
import json,re,struct,sys

W=Path(__file__).resolve().parents[1]
P=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else W/'Build/DoctrinePromotionsTests'
P.mkdir(parents=True,exist_ok=True)
def read(path):
    r=E.parse(W/path).getroot()
    for n in r.iter():n.tag=n.tag.rsplit('}',1)[-1]
    return r
def infos(path,tag):return {n.findtext('Type'):n for n in read(path).iter(tag)}
keys='FLAMING IMPERIAL ATTRITION COASTAL HOLYWAR CHIVALRY GREEKFIRE MARKSMAN MANOUEVER PATRIOTIC SEAMANSHIP ENGINEERCORPS TRENCH BLITZKRIEG PROJECTION GUERILLAWAR ARTILLERY'.split()
sea={'COASTAL','GREEKFIRE','SEAMANSHIP','PROJECTION'}
module='Assets/Modules/DoctrinePromotions/'
promos=infos(module+'Doctrine_CIV4PromotionInfos.xml','PromotionInfo')
buildings=infos(module+'Doctrine_CIV4BuildingInfos.xml','BuildingInfo')
lines=infos(module+'Doctrine_CIV4PromotionLineInfos.xml','PromotionLineInfo')
assert (len(promos),len(buildings),len(lines))==(68,17,17)
assert read('Assets/Modules/MLF_CIV4ModularLoadingControls.xml').find(".//Module[Directory='DoctrinePromotions']/bLoad").text=='1'
units=infos('Assets/XML/Units/U_Land_CIV4UnitInfos.xml','UnitInfo')
general={x.text for x in units['UNIT_GREAT_GENERAL'].findall('Buildings/BuildingType') if x.text.startswith('BUILDING_DOCTRINE_')}
admiral={x.text for x in units['UNIT_GREAT_ADMIRAL'].findall('Buildings/BuildingType') if x.text.startswith('BUILDING_DOCTRINE_')}
assert general=={'BUILDING_DOCTRINE_'+k for k in keys if k not in sea}
assert admiral=={'BUILDING_DOCTRINE_'+k for k in sea}
for typ,n in units.items():
    if typ not in ['UNIT_GREAT_GENERAL','UNIT_GREAT_ADMIRAL']:
        assert not any(x.text.startswith('BUILDING_DOCTRINE_') for x in n.findall('Buildings/BuildingType')),typ
techs=infos('Assets/XML/Technologies/CIV4TechInfos.xml','TechInfo')
combats=infos('Assets/XML/Units/CIV4UnitCombatInfos.xml','UnitCombatInfo')
terrains=infos('Assets/XML/Terrain/CIV4TerrainInfos.xml','TerrainInfo')
features=infos('Assets/XML/Terrain/CIV4FeatureInfos.xml','FeatureInfo')
texts={n.findtext('Tag'):n.findtext('English') for n in read('Assets/XML/GameText/DoctrinePromotions_CIV4GameText.xml')}
assert len(texts)==193
for key in keys:
    b=buildings['BUILDING_DOCTRINE_'+key]
    assert b.findtext('iCost')=='-1' and b.findtext('iMaxPlayerInstances')=='1'
    assert b.findtext('iMaxGlobalInstances','-1')=='-1' and b.findtext('bNeverCapture')=='1'
    assert b.findtext('PrereqTech') in techs
    for rank in range(4):
        n=promos['PROMOTION_DOCTRINE_%s_%d'%(key,rank)]
        assert n.findtext('PromotionLine') in lines
        assert not n.findtext('TechPrereq') and not n.findtext('ObsoleteTech')
        assert n.findtext('Description') in texts and n.findtext('Help') in texts
        assert n.findtext('bStatus','0')==('1' if rank==0 else '0')
        if rank==0:
            assert n.findtext('bQuick')=='1' and n.find('PromotionPrereq') is None
        else:
            assert n.findtext('PromotionPrereq')=='PROMOTION_DOCTRINE_%s_%d'%(key,rank-1)
        for c in n.iter():
            if c.tag=='UnitCombatType':assert c.text in combats,c.text
            elif c.tag=='TerrainType':assert c.text in terrains,c.text
            elif c.tag=='FeatureType':assert c.text in features,c.text
        data=(W/'Assets'/n.findtext('Button')).read_bytes()
        assert data[:4]==b'DDS ' and struct.unpack_from('<II',data,12)==(64,64)
assert buildings['BUILDING_DOCTRINE_HOLYWAR'].findtext('bNeedStateReligionInCity')=='1'
assert buildings['BUILDING_DOCTRINE_GREEKFIRE'].findtext('ConstructCondition/Has/ID')=='TECH_SHIP_BUILDING'
assert buildings['BUILDING_DOCTRINE_MARKSMAN'].findtext('ConstructCondition/Has/ID')=='TECH_ARCHERY'
assert buildings['BUILDING_DOCTRINE_TRENCH'].findtext('iAllCityDefense')=='10'
# Independent contracts for the agreed small foundations and representative
# cumulative RI specialties; these are intentionally separate from generation.
for key,tag,value in [('ATTRITION','iWithdrawalChange','5'),('HOLYWAR','iCityAttack','5'),('CHIVALRY','iEnemyHealChange','3'),('PATRIOTIC','iCityDefense','5'),('ENGINEERCORPS','iExperiencePercent','10'),('TRENCH','iCollateralDamageProtection','5'),('PROJECTION','iEnemyHealChange','2'),('PROJECTION','iNeutralHealChange','2')]:
    assert promos['PROMOTION_DOCTRINE_'+key+'_0'].findtext(tag)==value
assert [promos['PROMOTION_DOCTRINE_HOLYWAR_'+str(r)].findtext('iCombatPercent') for r in [1,2,3]]==['20','30','40']
assert sum(int(promos['PROMOTION_DOCTRINE_ENGINEERCORPS_'+str(r)].findtext('iBombardRateChange')) for r in [1,2,3])==20
assert sum(int(promos['PROMOTION_DOCTRINE_GUERILLAWAR_'+str(r)].find('UnitCombatMods/UnitCombatMod/iUnitCombatMod').text) for r in [1,2,3])==100
assert len({n.findtext('Button') for n in promos.values()})==68
# Artillery is a cumulative XP chain for actual gunpowder siege units.
assert buildings['BUILDING_DOCTRINE_ARTILLERY'].findtext('PrereqTech')=='TECH_ARTILLERY'
assert [promos['PROMOTION_DOCTRINE_ARTILLERY_'+str(r)].findtext('iCombatPercent') for r in [1,2,3]]==['5','5','5']
assert sum(int(promos['PROMOTION_DOCTRINE_ARTILLERY_'+str(r)].findtext('iCollateralDamageProtection','0')) for r in range(4))==80
assert promos['PROMOTION_DOCTRINE_ARTILLERY_1'].findtext('bEnemyRoute')=='1'
assert promos['PROMOTION_DOCTRINE_ARTILLERY_2'].findtext('bImmuneToFirstStrikes')=='1'
assert promos['PROMOTION_DOCTRINE_ARTILLERY_3'].findtext('iChanceFirstStrikesChange')=='3'
for typ in ['UNIT_BOMBARD','UNIT_CULVERIN','UNIT_CANNON','UNIT_LIGHT_ARTILLERY','UNIT_ARTILLERY']:
    assert units[typ].findtext('Combat')=='UNITCOMBAT_SIEGE'
    assert 'UNITCOMBAT_SIEGE_GUNPOWDER' in [n.text for n in units[typ].findall('SubCombatTypes/SubCombatType')]
for typ in ['UNIT_CATAPULT','UNIT_TREBUCHET']:
    assert 'UNITCOMBAT_SIEGE_GUNPOWDER' not in [n.text for n in units[typ].findall('SubCombatTypes/SubCombatType')]
# All module fields must be read by the actual current schema (BoolExpr
# ConstructCondition is a declared open extension used elsewhere in C2C).
for file,schema in [('Doctrine_CIV4PromotionInfos.xml','C2C_CIV4UnitSchema.xml'),('Doctrine_CIV4BuildingInfos.xml','C2C_CIV4BuildingsSchema.xml'),('Doctrine_CIV4PromotionLineInfos.xml','C2C_CIV4UnitSchema.xml')]:
    known={n.get('name') for n in read('Assets/XML/Schema/'+schema) if n.tag=='ElementType'}
    for n in read(module+file).iter():
        if n.tag not in ['Has','GOMType','ID']:assert n.tag in known,(file,n.tag)
    root=E.parse(W/module/file).getroot();ref=root.tag.split('}')[0].removeprefix('{x-schema:')
    assert (W/module/ref).resolve().is_file(),ref

source=(W/'Sources/DoctrinePromotions.cpp').read_text()
source='\n'.join(s for s in source.splitlines() if not s.startswith('#include'))
stub=(W/'Test/DoctrinePromotionsRulesStub.h').read_text()
tests=(W/'Test/DoctrinePromotionsRulesCases.cpp').read_text()
def function(text,sig):
    start=text.index(sig);at=text.index('{',start);end=at+1;depth=1
    while depth:depth+=(text[end]=='{')-(text[end]=='}');end+=1
    return text[start:end]
transition=function((W/'Sources/CvGame.cpp').read_text(),'void CvGame::setOption(')
migration=function((W/'Sources/CvInitCore.cpp').read_text(),'void CvInitCore::readDoctrinePromotionsOption(')
(P/'DoctrineRules.cpp').write_text(stub+'\n#include "DoctrinePromotions.h"\n'+source+'\n'+transition+'\n'+migration+'\n'+tests)
unit=(W/'Sources/CvUnit.cpp').read_text();city=(W/'Sources/CvCity.cpp').read_text();plot=(W/'Sources/CvPlot.cpp').read_text();ai=(W/'Sources/CvUnitAI.cpp').read_text()
assert 'DoctrinePromotions::allows(*this, ePromotion, bForFree, bForStatus, bBattlefield)' in unit
assert 'if (bKeepCheck) return true;' in unit and 'if (!DoctrinePromotions::enabled()) return false;' in unit
def extracted(text, signature):
    start=text.index(signature);end=text.index('{',start)+1;depth=1
    while depth:depth+=(text[end]=='{')-(text[end]=='}');end+=1
    return text[start:end]
assert 'DoctrinePromotions::train' not in extracted(unit,'void CvUnit::doTurn()')
assert 'if (!bInit && isPromotionReady() && pNewPlot && pNewPlot->getPlotCity() && pNewPlot->getPlotCity()->getOwner() == getOwner())' in unit
ready=extracted(unit,'void CvUnit::setPromotionReady(')
assert 'if (isPromotionReady() != bNewValue)' in ready and 'if (bNewValue) DoctrinePromotions::train(*this);' in ready
assert 'if (DoctrinePromotions::isFoundation(eBuilding)) DoctrinePromotions::schoolFounded(*this);' in extracted(unit,'bool CvUnit::construct(')
assert 'if (!isPromotionReady()) return false;' in extracted(ai,'bool CvUnitAI::AI_promote()')
assert 'DoctrinePromotions::train(*pUnit)' not in city
assert unit.count('DoctrinePromotions::featureDamage(')==1 and plot.count('DoctrinePromotions::featureDamage(')==1
assert 'DoctrinePromotions::barbarianCap(*this, pVictim, bBarb, iMaxValue)' in unit
assert ai.count('DoctrinePromotions::canFoundAny(*this)')==2
assert ai.count('AI_construct(MAX_INT, MAX_INT, 0, false, true, true)) return;')==2
assert 'if (doctrinesOnly && !DoctrinePromotions::isFoundation(eBuilding)) continue;' in ai
assert 'DoctrinePromotions::foundingValue(*this, eBuilding)' in ai
assert 'if (DoctrinePromotions::isBase(eStatus)) continue;' in ai
assert 'DoctrinePromotions::cache();' in (W/'Sources/CvGlobals.cpp').read_text()
assert 'bool doctrinesOnly = false' in (W/'Sources/CvUnitAI.h').read_text()
assert 'DoctrinePromotions::isFoundation(eBuilding) && (!DoctrinePromotions::enabled() || pCity->getOwner() != getOwner())' in unit
assert not any(s in source for s in ['CyCity','WRAPPER_READ','WRAPPER_WRITE','getSorenRandNum']), 'No Python, new save fields or unsynchronized random choice'
(P/'xml-results.json').write_text(json.dumps({'schools':17,'promotions':68,'icons':68,'generalSchools':13,'admiralSchools':4,'executable':'pending'},indent=2))
print('PASS: 17 national foundations; 13 General / 4 Admiral; 68 promotion/icon/reference contracts; small bases; XP chains; damage/cap/upgrade integration.')
