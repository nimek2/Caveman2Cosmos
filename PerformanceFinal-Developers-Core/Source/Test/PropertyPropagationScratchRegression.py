"""Exercise both solver passes with the real formulas and both storage layouts."""

from pathlib import Path
import subprocess
from NativeRegression import ROOT, compile_and_run, function

source = Path(__file__).resolve().parents[1] / "Sources"

base = "c4cee04fd864b7e62dbf095890eecff430b8683c"


def previous(name):
    return subprocess.check_output(["git", "show", f"{base}:Sources/{name}"], cwd=ROOT).decode("latin1")


before = previous("CvPropertySolver.cpp")
stale_scratch = subprocess.check_output(
    ["git", "show", "4fb026c4f:Sources/CvPropertySolver.cpp"], cwd=ROOT).decode("latin1")
formulas = previous("CvPropertyPropagator.cpp")
after = (source / "CvPropertySolver.cpp").read_text(encoding="latin1")
header = (source / "CvPropertySolver.h").read_text(encoding="latin1")

fixture = r'''
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <deque>
#include <vector>
#define PROFILE_EXTRA_FUNC()
#define foreach_(decl, v) for(size_t idx=0;idx<(v).size();++idx) for(bool once=true;once;) for(decl=(v)[idx];once;once=false)
typedef int PropertyTypes;
struct CvGameObject {
    int id, amount;
    const CvGameObject* getPropertiesConst() const { return this; }
    int getValueByProperty(int p) const { assert(p==1); return amount; }
};
struct CvPropertyPropagator {
    std::vector<const CvGameObject*> targetList;
    bool active;
    mutable int targetVisits;
    CvPropertyPropagator(): active(true), targetVisits(0) {}
    virtual ~CvPropertyPropagator() {}
    bool isActive(const CvGameObject*) const { return active; }
    int getProperty() const { return 1; }
    void getTargetObjects(const CvGameObject* source, std::vector<const CvGameObject*>& targets) const {
        ++targetVisits;
        targets.push_back(source);
        targets.insert(targets.end(),targetList.begin(),targetList.end());
    }
    virtual void getPredict(const std::vector<int>&,std::vector<int>&) const=0;
    virtual void getCorrect(const std::vector<int>&,const std::vector<int>&,std::vector<int>&) const=0;
};
struct CvPropertyPropagatorSpread: CvPropertyPropagator { int m_iPercent;
    void getPredict(const std::vector<int>&,std::vector<int>&) const;
    void getCorrect(const std::vector<int>&,const std::vector<int>&,std::vector<int>&) const;
};
struct CvPropertyPropagatorGather: CvPropertyPropagator { int m_iAmountPerTurn;
    void getPredict(const std::vector<int>&,std::vector<int>&) const;
    void getCorrect(const std::vector<int>&,const std::vector<int>&,std::vector<int>&) const;
};
struct CvPropertyPropagatorDiffuse: CvPropertyPropagator { int m_iPercent;
    void getPredict(const std::vector<int>&,std::vector<int>&) const;
    void getCorrect(const std::vector<int>&,const std::vector<int>&,std::vector<int>&) const;
};
class CvPropertySolver;
'''
fixture += header[header.index("template <class T>"):header.index("\nclass CvPropertySolver\n{")]
fixture += r'''
struct CvPropertySolver {
    PropertyPropagationStorage<PropertyPropagatorContext> m_aPropagatorContexts;
    PropertyPropagatorTargets m_aPropagatorTargets;
    std::vector<const CvGameObject*> m_apPropagatorTargetScratch;
    std::vector<int> m_aiPropagatorAmountScratch, a, b, predictions, changes;
    std::vector<int>& getCache1() { return a; }
    std::vector<int>& getCache2() { return b; }
    int getPredictValue(const CvGameObject* o, int p) { assert(p==1); return predictions[o->id]; }
    void addChange(const CvGameObject* o, int p, int v) { assert(p==1); changes[o->id]+=v; }
    void instantiatePropagator(const CvGameObject*,CvPropertyPropagator*);
    void predictPropagators();
    void correctPropagators();
};
struct LegacyContext {
    CvPropertyPropagator* m_pPropagator;
    const CvGameObject* m_pObject;
    std::vector<const CvGameObject*> m_apTargetObjects;
    std::vector<int> m_aiCurrentAmount;
    LegacyContext(CvPropertyPropagator*,const CvGameObject*);
    void doPredict(CvPropertySolver*);
    void doCorrect(CvPropertySolver*);
    void doCorrectStaleScratch(CvPropertySolver*);
};
'''
for kind in ("Spread", "Gather", "Diffuse"):
    for method in ("getPredict", "getCorrect"):
        fixture += function(formulas, f"void CvPropertyPropagator{kind}::{method}(") + "\n"
for name in ("PropertyPropagatorContext", "doPredict", "doCorrect"):
    signature = f"PropertyPropagatorContext::{name}("
    fixture += function(before, ("" if name == "PropertyPropagatorContext" else "void ") + signature).replace(
        "PropertyPropagatorContext", "LegacyContext") + "\n"
fixture += function(stale_scratch, "void PropertyPropagatorContext::doCorrect(").replace(
    "PropertyPropagatorContext::doCorrect", "LegacyContext::doCorrectStaleScratch") + "\n"
for name in ("doPredict", "doCorrect"):
    fixture += function(after, f"void PropertyPropagatorContext::{name}(") + "\n"
for name in ("instantiatePropagator", "predictPropagators", "correctPropagators"):
    fixture += function(after, f"void CvPropertySolver::{name}(") + "\n"

fixture += r'''
int main() {
    CvPropertyPropagatorSpread spread; spread.m_iPercent=35;
    CvPropertyPropagatorGather gather; gather.m_iAmountPerTurn=9;
    CvPropertyPropagatorDiffuse diffuse; diffuse.m_iPercent=25;
    CvPropertyPropagator* methods[]={&spread,&gather,&diffuse};
    CvGameObject objects[257];
    for (int i=0;i<257;++i) objects[i].id=i;
    CvPropertySolver compact, legacy, stale;
    size_t jobs=0, targets=0, caughtStaleScratch=0;
    for (int round=0;round<80;++round) {
        std::vector<LegacyContext> old;
        for (int i=0;i<263;++i) {
            CvPropertyPropagator* rule=methods[i%3];
            rule->active=(i+round)%7!=0;
            for (int j=0;j<257;++j) objects[j].amount=(round+j*37)%203-(rule==&gather?0:50);
            rule->targetList.clear();
            const int count=(i+round)%4==0 ? 173 : (i+round)%17;
            for (int j=0;j<count;++j) rule->targetList.push_back(&objects[(i+j*23)%257]);
            const int queries=rule->targetVisits;
            compact.instantiatePropagator(&objects[i%257],rule);
            assert(rule->targetVisits==queries+(rule->active?1:0));
            if (rule->active) old.push_back(LegacyContext(rule,&objects[i%257]));
        }
        assert(compact.m_aPropagatorContexts.size()==old.size());
        jobs+=old.size(); targets+=compact.m_aPropagatorTargets.size();
        const int visits=spread.targetVisits+gather.targetVisits+diffuse.targetVisits;
        // Later property changes and conditions must not replace the snapshot.
        for (int i=0;i<257;++i) objects[i].amount=999;
        for (int k=0;k<3;++k) methods[k]->targetList.clear();
        compact.changes.assign(257,0); legacy.changes.assign(257,0);
        compact.predictPropagators();
        for (size_t i=0;i<old.size();++i) old[i].doPredict(&legacy);
        assert(compact.changes==legacy.changes);
        for (int i=0;i<257;++i) compact.changes[i]+=(i*7+round)%149-20;
        compact.predictions=legacy.predictions=compact.changes;
        compact.changes.assign(257,0); legacy.changes.assign(257,0);
        compact.correctPropagators();
        for (size_t i=0;i<old.size();++i) old[i].doCorrect(&legacy);
        assert(compact.changes==legacy.changes);
        stale.predictions=compact.predictions; stale.changes.assign(257,0);
        stale.a=compact.a;
        for (size_t i=0;i<old.size();++i) old[i].doCorrectStaleScratch(&stale);
        if (stale.changes!=compact.changes) ++caughtStaleScratch;
        stale.a.clear();
        assert(visits==spread.targetVisits+gather.targetVisits+diffuse.targetVisits);
        compact.m_aPropagatorContexts.clear(); compact.m_aPropagatorTargets.clear();
    }
    assert(caughtStaleScratch>0);
    printf("PASS %u contexts, %u target snapshots, identical prediction and correction across 80 turns\n",
        (unsigned)jobs,(unsigned)targets);
}
'''
compile_and_run(fixture, "property_propagation_storage")
