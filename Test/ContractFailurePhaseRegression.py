"""Actual dispatch phase: reservations/partial priorities remain unchanged."""
import ast,subprocess
from NativeRegression import ROOT,function,compile_and_run
t=ast.parse((ROOT/'Test/EmptyContractMatchingRegression.py').read_text())
fixture=next(ast.literal_eval(n.value)for n in t.body if isinstance(n,ast.Assign)and any(isinstance(x,ast.Name)and x.id=='fixture'for x in n.targets)and isinstance(n.value,ast.Constant))
fixture=fixture.replace('#include <vector>','#include <vector>\n#include "ReadOnlyPathFailures.h"',1)
fixture=fixture.replace('struct CvContractBroker {','struct CvContractBroker {\n static bool isTransportCommitted(const CvUnit*){return false;}')
fixture=fixture.replace('bool before(CvUnit*', 'advertisingUnit*findBestUnit(const workRequest&r,bool same,const std::vector<int>&c,ReadOnlyPathFailures&){return findBestUnit(r,same,c);}\n bool before(CvUnit*')
old=subprocess.check_output(['git','show','6294da822:Sources/CvContractBroker.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvContractBroker.cpp').read_text(encoding='latin1')
for sig in ['const workRequest* CvContractBroker::findWorkRequest(','int\tCvContractBroker::lowerPartiallyFulfilledRequestPriority(']:fixture+=function(new,sig)+'\n'
for source,label in [(old,'before'),(new,'after')]:fixture+=function(source,'bool CvContractBroker::makeContract(').replace('::makeContract','::'+label)+'\n'
main=next(ast.literal_eval(n.value)for n in t.body if isinstance(n,ast.AugAssign)and isinstance(n.value,ast.Constant))
main=main.replace('assert(newFind<oldFind&&roleReads>0);','assert(newFind==oldFind&&roleReads>0);')
compile_and_run(fixture+main,'contract_failure_phase')
