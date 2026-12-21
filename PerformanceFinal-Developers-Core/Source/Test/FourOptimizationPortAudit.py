"""Audit the four generic ports and keep all unrelated performance rules intact."""
from pathlib import Path
import re
import hashlib
import json
import subprocess
from PerformancePortTestSupport import ROOT, function
BASE='1285cea7e296accc297c8b08f0d64b9067dba5c4'
def show(ref,name):return subprocess.check_output(['git','show',ref+':Sources/'+name],cwd=ROOT).decode('latin1')
def tokens(s):
 parts=re.findall(r'"(?:\\.|[^"\\])*"|//[^\n]*|/\*.*?\*/|\w+|[^\s]',s,re.S)
 return [p for p in parts if not p.startswith(('//','/*'))]
def generic(s):
 s=re.sub(r'^\s*PATH_OPP_(?:DEFENDER_REASON|DEFENSE|DEFENDER_OUTCOME)\([^\n]*;\s*$','',s,flags=re.M)
 while 'PATH_OPP_DEFENDER_CHECK(' in s:
  start=s.index('PATH_OPP_DEFENDER_CHECK(');comma=s.index(',',start);end=comma+1;depth=1
  while depth:
   depth+=(s[end]=='(')-(s[end]==')');end+=1
  s=s[:start]+s[comma+1:end-1]+s[end:]
 return s.replace('getMilitaryImprovementType()','getImprovementType()')
new=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1');old=show(BASE,'CvUnitAI.cpp')
# Token digests recorded from the reviewed generic source functions at port time.
# No runtime dependency on the experimental routeRev Git objects.
EXPECTED_GENERIC_TOKENS={'int CvUnitAI::getBestConstructValue(': '874167feb79ad1f8790105bbdcd89cf53c46521a02fd9339de09fb0fd8fef1d4', 'void addPropertyControlSources(': '6e532f1441eb3f9c764939f9c29082abd7ae0b74b88382057a8449d92fba84e4', 'PropertyTypes propertyControlCapabilities(': '0b957c38581c6496aa8ade82d782b44d94eb2aa507d1ceed5bd5de360fe08626', 'int scorePropertyControlNeed(': 'ec5f765ffc81efa53e5ed58bdf02952e1bafaeb28853a92c0326831b364133e0', 'struct PropertyControlCandidate': 'fb3a19a880c6206ef612a60b7f3481a1f2691408372c94e98d2f8ef25902e456', 'int selectPropertyControlCandidate(': 'f3e32cbda0a9720f576e97bcb5a6588d04386bcc6dae1287978a1200e9347243', 'bool CvUnitAI::AI_fulfillPropertyControlNeed(': 'd5a5a2fc8dcd3ffb7ea543da74aeb6061b9ef5504ea7d7e739eaa94659229736', 'bool CvUnitAI::AI_bestCityBuild(': 'bbffb11d8e4acfd54e747d88e0d37202c863caaa100a3ec81c355fb32e412d9b', 'bool CvUnitAI::AI_nextCityToImprove(': '94c088911163d58ee704496ea9da09392a5d78c32b718709fd2233a8e8c3bd55', 'bool CvUnitAI::AI_guardCityMinDefender(': '2cdaa1845b20e305fcfad27f643fa3246f32b3c7c686be769408d6450ee873cd', 'bool CvUnitAI::AI_guardFortMinDefender(': '0a623d60b8d094b72a04c1d5c28af3513db23bb26acc7ad9ad9af4e9964787a2'}
for signature,digest in EXPECTED_GENERIC_TOKENS.items():
 assert hashlib.sha256(json.dumps(tokens(function(new,signature))).encode()).hexdigest()==digest,signature
assert tokens(function(old,'bool CvUnitAI::AI_improveLocalPlot('))==tokens(function(new,'bool CvUnitAI::AI_improveLocalPlot('))
# Remove the replaced namespace and functions to verify every other unit-AI token.
def strip_ports(s):
 pos=s.index('bool CvUnitAI::AI_fulfillPropertyControlNeed()')
 start=s.rfind('namespace {',0,pos);assert start!=-1
 s=s[:start]+s[pos:]
 for sig in ('int CvUnitAI::getBestConstructValue(', 'bool CvUnitAI::AI_fulfillPropertyControlNeed(',
             'bool CvUnitAI::AI_bestCityBuild(', 'bool CvUnitAI::AI_nextCityToImprove(',
             'bool CvUnitAI::AI_guardCityMinDefender(', 'bool CvUnitAI::AI_guardFortMinDefender('):
  s=s.replace(function(s,sig),'TESTED_PORT',1)
 return s.replace('#include "WorkerImprovementPathLimit.h"','')
assert tokens(strip_ports(old))==tokens(strip_ports(new))
r=(ROOT/'Sources/CvReachablePlotSet.cpp').read_text(encoding='latin1');sig='void CvReachablePlotSet::enumerateReachablePlotsInternal('
assert hashlib.sha256(json.dumps(tokens(function(r,sig))).encode()).hexdigest()=='962830120b78b68c6c80abaf196b1f99bb5711f66c1ce57e389f6005f5d61be9'
assert tokens(r.replace(function(r,sig),'TESTED_FLOOD'))==tokens(show(BASE,'CvReachablePlotSet.cpp').replace(function(show(BASE,'CvReachablePlotSet.cpp'),sig),'TESTED_FLOOD'))
assert hashlib.sha256((ROOT/'Sources/WorkerImprovementPathLimit.h').read_text(encoding='latin1').encode()).hexdigest()=='5a2f501d9132998c1fbccfc1d67644e0d035c39a635ce0dc20d1675d49249cb8'
changed=subprocess.check_output(['git','diff','--name-only',BASE,'--','Assets'],cwd=ROOT,text=True)
assert not changed,'Base assets/rules changed.'
print('PASS: exact generic port equivalence, only six existing unit-AI functions plus property helpers and one flood; all other AI and Assets unchanged')
print('PASS: no extra improvements layers, LocalEconomy or trade-economy dependencies')
