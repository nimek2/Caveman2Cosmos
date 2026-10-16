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
for name in ['AI_group','AI_safety','AI_nextCityToImprove']:
 sig='bool CvUnitAI::'+name+'(';body=fn(new,sig)
 mark='PlotDangerCacheScope candidateDangerCache(getOwner());';assert body.count(mark)==1
 pos=body.index(mark);start=body.rfind('{',0,pos);end=start+1;depth=1
 while depth:depth+=(body[end]=='{')-(body[end]=='}');end+=1
 block=body[start:end]
 assert not re.search(r'\b(?:pushMission\w*|joinGroup|mergeIntoGroup|AI_set\w*|kill|move)\s*\(',block)
 unwrapped=body[:start]+block[1:-1].replace(mark,'')+body[end:]
 assert tokens(unwrapped)==tokens(fn(old,sig)),name
 print('PASS:',name,'candidate order, filters and scoring unchanged; orders outside read-only scope')
