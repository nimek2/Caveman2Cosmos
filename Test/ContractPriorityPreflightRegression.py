"""Check that inexpensive priority rejection preserves the broker's candidates."""
from NativeRegression import ROOT, compile_and_run, function

source = (ROOT / 'Sources/CvContractBroker.cpp').read_text(encoding='latin1')
matcher = function(source, 'advertisingUnit* CvContractBroker::findBestUnit(')
marker = 'if (unitInfo.iMinPriority <= request.iPriority'
start = matcher.index(marker)
new = matcher[start:matcher.index('\n', matcher.index('unitX->meetsUnitSelectionCriteria(', start))]
new = new.replace(', &failedPaths.propertyValues()', '')
old = 'if (unitX->meetsUnitSelectionCriteria(&request.criteria) && unitInfo.iMinPriority <= request.iPriority)'

fixture = r'''
#include <cassert>
#include <cstdio>
int evaluations = 0;
struct Criteria { int role; };
struct Unit {
    int role;
    bool meetsUnitSelectionCriteria(const Criteria* criteria) const {
        ++evaluations;
        return role == criteria->role;
    }
};
struct Advertiser { int iMinPriority; };
struct Request { int iPriority; Criteria criteria; };
bool reference(const Unit* unitX, Advertiser unitInfo, Request request) {
    ORIGINAL return true;
    return false;
}
bool current(const Unit* unitX, Advertiser unitInfo, Request request) {
    CURRENT return true;
    return false;
}
int main() {
    int oldEvaluations=0, newEvaluations=0;
    for (int priority=0; priority<=40; ++priority)
        for (int minimum=0; minimum<=40; ++minimum)
            for (int role=0; role<3; ++role) {
                Unit unit={role};
                Advertiser info={minimum};
                Request request={priority, {1}};
                evaluations=0;
                const bool expected=reference(&unit, info, request);
                oldEvaluations+=evaluations;
                evaluations=0;
                assert(current(&unit, info, request)==expected);
                assert(evaluations==(minimum<=priority ? 1 : 0));
                newEvaluations+=evaluations;
            }
    printf("PASS %d equal broker eligibility decisions; costly evaluations %d -> %d\n",
           oldEvaluations, oldEvaluations, newEvaluations);
}
'''
compile_and_run(fixture.replace('ORIGINAL', old).replace('CURRENT', new),
                'contract_priority_preflight')
