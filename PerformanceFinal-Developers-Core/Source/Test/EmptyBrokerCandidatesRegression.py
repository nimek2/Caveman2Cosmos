# Actual ordinary broker vs the pre-port performance selector, plus demand dispatch.
import subprocess
from NativeRegression import ROOT,function,compile_and_run
adapter=(ROOT/'Test/CitySupportSearchRegression.py').read_text()
ns={};exec(compile(adapter[:adapter.index('compile_and_run(code,')],'support-adapter','exec'),ns)
code=ns['code'];code=code[:code.index('int main(){')]
code='static int lookupQueries=0,defenseQueries=0;\n'+code
code=code.replace('advertisingUnit* before(const workRequest&,bool);','advertisingUnit* before(const workRequest&,bool,const std::vector<int>&,ReadOnlyPathFailures&);')
code=code.replace('findDemandDefender(const workRequest&,bool,ReadOnlyPathFailures&){return NULL;}','findDemandDefender(const workRequest&,bool,ReadOnlyPathFailures&){++defenseQueries;return NULL;}')
needle='CvUnit* findUnit(int id) const {'
assert needle in code
code=code.replace(needle,needle+'++lookupQueries;')
old=subprocess.check_output(['git','show','995adba2e:Sources/CvContractBroker.cpp'],cwd=ROOT).decode('latin1')
code+=function(old,'advertisingUnit* CvContractBroker::findBestUnit(').replace('::findBestUnit(','::before(')+'\n'
code+=r'''
int main(){
 reset();candidates.clear();ReadOnlyPathFailures failures;lookupQueries=defenseQueries=0;
 assert(!b.before(request,false,candidates,failures)&&lookupQueries>0);
 lookupQueries=0;assert(!b.after(request,false,candidates,failures)&&lookupQueries==0&&pathCalls==0);
 request.bDefenseDemand=true;assert(!b.after(request,false,candidates,failures)&&defenseQueries==1);
 reset();request.bDefenseDemand=false;b.units[0].reachable=true;
 assert(b.before(request,false,candidates,failures)==b.after(request,false,candidates,failures));
 reset();candidates.clear();lookupQueries=0;
 for(int n=0;n<500000;++n)assert(!b.before(request,false,candidates,failures));assert(lookupQueries==500000);
 lookupQueries=0;for(int n=0;n<500000;++n)assert(!b.after(request,false,candidates,failures));assert(lookupQueries==0);
 puts("PASS actual empty ordinary broker avoids target lookups, defense demand still dispatches and populated requests retain selection; 500000 calls per variant");
}
'''
compile_and_run(code,'EmptyBrokerCandidatesRegression')
