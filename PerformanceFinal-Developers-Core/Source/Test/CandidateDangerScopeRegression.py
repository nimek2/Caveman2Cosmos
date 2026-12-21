"""Audit read-only candidate scopes: scoring/policies identical, orders outside scope."""
from pathlib import Path
import re,subprocess
r=Path(__file__).resolve().parents[1]
old=subprocess.check_output(['git','show','0062e3cd5:Sources/CvUnitAI.cpp'],cwd=r).decode('latin1')
new=(r/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
def fn(s,sig):
 a=s.index(sig);b=s.index('{',a)+1;d=1
 while d:d+=(s[b]=='{')-(s[b]=='}');b+=1
 return s[a:b]
def tokens(s):return re.findall(r'\w+|[^\s]',re.sub(r'//[^\n]*|/\*.*?\*/','',s,flags=re.S))
def without_scope(body):
 mark='PlotDangerCacheScope candidateDangerCache(getOwner());'
 if mark not in body:return body
 pos=body.index(mark);start=body.rfind('{',0,pos);end=start+1;depth=1
 while depth:depth+=(body[end]=='{')-(body[end]=='}');end+=1
 return body[:start]+body[start+1:end-1].replace(mark,'')+body[end:]
worker_reference=subprocess.check_output(['git','show','dab41177c:Sources/CvUnitAI.cpp'],cwd=r).decode('latin1')
for name in ['AI_group','AI_safety','AI_nextCityToImprove']:
 sig='bool CvUnitAI::'+name+'(';body=fn(new,sig)
 mark='PlotDangerCacheScope candidateDangerCache(getOwner());';assert body.count(mark)==1
 pos=body.index(mark);start=body.rfind('{',0,pos);end=start+1;depth=1
 while depth:depth+=(body[end]=='{')-(body[end]=='}');end+=1
 block=body[start:end]
 assert not re.search(r'\b(?:pushMission\w*|joinGroup|mergeIntoGroup|AI_set\w*|kill|move)\s*\(',block)
 unwrapped=body[:start]+block[1:-1].replace(mark,'')+body[end:]
 # The worker incumbent bound was accepted after the original scope audit.
 # Its separate fixture verifies that bound; this audit checks that scopes
 # still surround only immutable evaluation, against the campaign baseline.
 reference=worker_reference if name=='AI_nextCityToImprove' else old
 assert tokens(unwrapped)==tokens(without_scope(fn(reference,sig))),name
 print('PASS:',name,'candidate order, filters and scoring unchanged; orders outside read-only scope')
