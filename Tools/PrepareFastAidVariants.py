"""Small reproducible overlay; production branches remain unchanged.

Mode1: twofold margin from warm generic unaided strength or base/HP fallback.
Mode2: omit derived Aid throughout AI estimates, exact mechanics and UI.
Both modes share one DLL and differ only in a process environment variable.
"""
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
REF='3b46e99c54a3d747622701119c944cade441b805'

def function(text, signature):
    start=text.index(signature);end=text.index('{',start)+1;depth=1
    while depth:
        depth+=(text[end]=='{')-(text[end]=='}');end+=1
    return text[start:end]

def sources():
    names=['StackPromotions.cpp','StackPromotions.h','CvUnit.cpp','CvUnit.h',
           'CvSelectionGroupAI.cpp','CvSelectionGroup.cpp','CvDLLWidgetData.cpp']
    data={n:subprocess.check_output(['git','show',REF+':Sources/'+n],cwd=ROOT).decode('latin1')for n in names}
    s=data['StackPromotions.cpp']
    anchor='        static __declspec(thread) bool detailedEvaluation = true;'
    s=s.replace(anchor,anchor+'''
        static __declspec(thread) int mechanicsDepth = 0;
        static __declspec(thread) unsigned long long strengthPeekHits = 0, strengthPeekMisses = 0;
        int experimentMode()
        {
            static const int mode = getenv("C2C_FAST_AID_EXPERIMENT")
                ? atoi(getenv("C2C_FAST_AID_EXPERIMENT")) : 0;
            return mode;
        }
''')
    s=s.replace(function(s,'bool detailed()'),'''bool detailed()
    {
        return mechanicsDepth > 0 || (detailedEvaluation && !simplifiedCombat
            && (experimentMode() != 2 || !planningEvaluation));
    }''')
    s=s.replace(function(s,'bool detailedForCombat('),'''bool detailedForCombat(bool concreteOpponent)
    {
        return mechanicsDepth > 0 || (!simplifiedCombat && (detailedEvaluation || concreteOpponent)
            && (experimentMode() != 2 || !planningEvaluation));
    }''')
    anchor='    bool dominantEstimate('
    at=s.index(anchor)
    s=s[:at]+'''    MechanicsScope::MechanicsScope() { ++mechanicsDepth; }
    MechanicsScope::~MechanicsScope() { --mechanicsDepth; }

    long long initialStrength(const CvUnit& unit)
    {
        int strength = 0;
        if (unit.cachedUnaidedCurrCombatStr(strength)) { ++strengthPeekHits; return strength; }
        ++strengthPeekMisses;
        // Same strength scale as maxCombatStr; no city/terrain/opponent scan.
        const int scale = GC.getGame().isOption(GAMEOPTION_COMBAT_SIZE_MATTERS) ? 1 : 100;
        return (long long)unit.baseCombatStr() * scale * unit.getHP() / std::max(1, unit.getMaxHP());
    }

'''+s[at:]
    anchor='        ++dominanceQueries;'
    s=s.replace('if (!planningEvaluation || !enabled() || simplifiedCombat) return false;',
        'if (!planningEvaluation || !enabled() || simplifiedCombat || mechanicsDepth > 0) return false;',1)
    s=s.replace(anchor,anchor+'''
        if (experimentMode() == 2) return false; // all AI estimates already omit Aid
        if (experimentMode() == 1)
        {
            if (attacker.AI_getPredictedHitPoints() != -1 || defender.AI_getPredictedHitPoints() != -1
                || !attacker.plot() || !defender.plot()
                || attacker.getDomainType() != defender.getDomainType()
                || !eligible(attacker) || !eligible(defender)
                || attacker.combatLimit(&defender) < defender.getMaxHP()) return false;
            EvaluationScope unaided(false);
            ++dominanceChecks;
            const long long attack = initialStrength(attacker), defense = initialStrength(defender);
            const bool dominant = attack > 0 && defense > 0 && (attack >= 2 * defense || defense >= 2 * attack);
            if (dominant) ++dominanceSkipped;
            return dominant;
        }
''',1)
    s=s.replace('dominanceSkipped=%I64u",','dominanceSkipped=%I64u strengthPeekHits=%I64u strengthPeekMisses=%I64u experimentMode=%d",')
    s=s.replace('dominanceQueries, dominanceChecks, dominanceSkipped);','dominanceQueries, dominanceChecks, dominanceSkipped, strengthPeekHits, strengthPeekMisses, experimentMode());')
    s=s.replace('        dominanceQueries = dominanceChecks = dominanceSkipped = 0;','        dominanceQueries = dominanceChecks = dominanceSkipped = 0;\n        strengthPeekHits = strengthPeekMisses = 0;')
    data['StackPromotions.cpp']=s
    h=data['StackPromotions.h'];anchor='    bool detailed();'
    h=h.replace(anchor,'''    class MechanicsScope
    {
        MechanicsScope(const MechanicsScope&);
        MechanicsScope& operator=(const MechanicsScope&);
    public:
        MechanicsScope();
        ~MechanicsScope();
    };
'''+anchor)
    data['StackPromotions.h']=h
    method='''bool CvUnit::cachedUnaidedCurrCombatStr(int& strength) const
{
    // Peek only. Do not flush, fill, retag or promote an entry on a miss.
    if (CombatStrCacheInitializedTurn != GC.getGame().getGameTurn()) return false;
    for (int i = 0; i < COMBATSTR_CACHE_SIZE; ++i)
    {
        const CombatStrCacheEntry& entry = CombatStrCache[i];
        if (entry.iLRUIndex <= 0 || entry.pForUnit != this || entry.exactAid
            || entry.pPlot != NULL || entry.pAttackedPlot != NULL || entry.pAttacker != NULL) continue;
        const int maximum = GC.getGame().isOption(GAMEOPTION_COMBAT_SIZE_MATTERS) ? entry.iResult / 100 : entry.iResult;
        const long long current = (long long)maximum * getHP() / std::max(1, getMaxHP());
        const long long adjusted = current + current * currentStrAdjperRndTotal() / 100;
        strength = int(std::min((long long)MAX_INT, std::max(0LL, adjusted)));
        return true;
    }
    return false;
}

'''
    data['CvUnit.cpp']=data['CvUnit.cpp'].replace('static void FlushCombatStrCache(',method+'static void FlushCombatStrCache(',1)
    data['CvUnit.h']=data['CvUnit.h'].replace('\tint currCombatStr(', '\tbool cachedUnaidedCurrCombatStr(int& strength) const;\n\tint currCombatStr(',1)
    # Exact scopes only at mechanics/UI roots. getDefenderCombatValues is shared
    # with AI estimates and deliberately does not override the planning mode.
    roots={
        'CvUnit.cpp':['void CvUnit::attack(','void CvUnit::resolveCombat(','void CvUnit::updateCombat(',
            'void CvUnit::resolveAirCombat(','void CvUnit::updateAirCombat(','void CvUnit::doHeal(',
            'bool CvUnit::airStrike(','bool CvUnit::rangeStrike(','bool CvUnit::interceptTest('],
        'CvSelectionGroup.cpp':['bool CvSelectionGroup::groupAttack('],
        'CvDLLWidgetData.cpp':['void CvDLLWidgetData::parseHelp(']}
    for name, signatures in roots.items():
        for signature in signatures:
            at=data[name].index('{',data[name].index(signature))+1
            data[name]=data[name][:at]+'\n    StackPromotions::MechanicsScope exactMechanics;'+data[name][at:]
    # The group's cache crosses AI estimation and actual execution. Keep modes
    # separate as in the existing pair/strength/defender-score caches.
    s=data['CvSelectionGroupAI.cpp']
    body=function(s,'int CvSelectionGroupAI::AI_attackOdds(')
    updated=body.replace('static const CvSelectionGroupAI*', 'static bool g_attackOddsCacheExactAid = true;\n\tstatic const CvSelectionGroupAI*',1)
    updated=updated.replace('if ( g_attackOddsCacheGroup != this )','if ( g_attackOddsCacheGroup != this || g_attackOddsCacheExactAid != StackPromotions::detailed() )',1)
    updated=updated.replace('g_attackOddsCacheGroup = this;','g_attackOddsCacheGroup = this;\n        g_attackOddsCacheExactAid = StackPromotions::detailed();',1)
    assert body != updated
    data['CvSelectionGroupAI.cpp']=s.replace(body,updated,1)
    return {'Sources/'+n:s.encode('latin1') for n,s in data.items()}

if __name__=='__main__':
    import zipfile,json,hashlib,difflib
    import argparse
    parser=argparse.ArgumentParser(__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'Build/FastAidVariants_2026-10-27')
    p=parser.parse_args().output
    p.mkdir(parents=True,exist_ok=True)
    overlay=sources()
    with zipfile.ZipFile(p/'variant-source-overlay.zip','w',zipfile.ZIP_DEFLATED)as z:
        for n,b in overlay.items():z.writestr(n,b)
    patch=[]
    for n,b in overlay.items():
        old=subprocess.check_output(['git','show',REF+':'+n],cwd=ROOT).decode('latin1')
        patch.extend(difflib.unified_diff(old.splitlines(True),b.decode('latin1').splitlines(True),fromfile='a/'+n,tofile='b/'+n))
    (p/'variant-source.patch').write_text(''.join(patch),encoding='latin1')
    (p/'variant-source.json').write_text(json.dumps(dict(base=REF,environment='C2C_FAST_AID_EXPERIMENT',modes={'1':'twofold cached/base HP','2':'always fast for AI; exact mechanics/UI'},hashes={n:hashlib.sha256(b).hexdigest()for n,b in overlay.items()}),indent=2))
    print('Prepared seven small source overlays, no full export or branch edits.')
