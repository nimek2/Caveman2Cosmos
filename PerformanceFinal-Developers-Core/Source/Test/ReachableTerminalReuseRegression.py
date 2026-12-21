"""Actual old/new floods: preserve results and edge order, reduce terminal fallback calls."""
import ast,re,subprocess
from NativeRegression import ROOT, function, compile_and_run

tree=ast.parse((ROOT/'Test/ReachableExpansionRegression.py').read_text())
fixture=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign)
             and any(isinstance(t,ast.Name) and t.id=='fixture' for t in n.targets))
old=subprocess.check_output(['git','show','586d12af6:Sources/CvReachablePlotSet.cpp'],cwd=ROOT).decode('latin1').replace('\r\n','\n')
new=(ROOT/'Sources/CvReachablePlotSet.cpp').read_text(encoding='latin1')
header=(ROOT/'Sources/CvReachablePlotSet.h').read_text(encoding='latin1')
header=re.sub(r'^#(?:pragma once|ifndef CvReachablePlotSet_h__|define CvReachablePlotSet_h__|endif[^\n]*)\s*$','',header,flags=re.M)
oldHeader=subprocess.check_output(['git','show','586d12af6:Sources/CvReachablePlotSet.h'],cwd=ROOT).decode('latin1')
oldHeader=re.sub(r'^#(?:pragma once|ifndef CvReachablePlotSet_h__|define CvReachablePlotSet_h__|endif[^\n]*)\s*$','',oldHeader,flags=re.M)

def actual(text,name):
 text=re.sub(r'^#include [^\n]+\n','',text,flags=re.M)
 text=text.replace(function(text,'bool CvReachablePlotSet::canMoveBetweenWithFlags('),'')
 text=re.sub(r'foreach_\(CvPlot\* pAdjacentPlot, \(\*itr\).first->adjacent\(\)\)\s*\{',
  'for(size_t ai=0;ai<(*itr).first->adjacent().size();++ai){CvPlot* pAdjacentPlot=(*itr).first->adjacent()[ai];',text)
 return 'namespace '+name+' {\n'+(header if name=='New' else oldHeader).replace('class CvPlot;','').replace('class CvSelectionGroup;','')+'\n'+text+'\n}\n'
helpers=r'''
unsigned long oldFallbacks=0,newFallbacks=0;
std::vector<int> edges(const std::vector<int>& t){std::vector<int> r;for(size_t i=0;i<t.size();++i)if(t[i]>=0)r.push_back(t[i]);return r;}
unsigned long destinations(const std::vector<int>& t){return (unsigned long)(t.size()-edges(t).size());}
'''
fixture=fixture.replace('ACTUAL',helpers+actual(old,'Old')+actual(old,'Iterative')+actual(old,'Pilot')+actual(new,'New'))
fixture=fixture.replace('assert(trace==expected);','assert(edges(trace)==edges(expected));')
fixture=fixture.replace('New::CvReachablePlotSet c(&groups[k],flags,range,cache,border);',
 'New::CvReachablePlotSet c(&groups[k],flags,range,cache,border);oldFallbacks+=destinations(expected);newFallbacks+=destinations(trace);assert(destinations(trace)<=destinations(expected));')
fixture=fixture.replace('c.Populate(range);assert(edges(trace)==edges(expected));',
 'c.Populate(range);oldFallbacks+=destinations(expected);newFallbacks+=destinations(trace);assert(destinations(trace)<=destinations(expected));assert(edges(trace)==edges(expected));')
fixture=fixture.replace('clear();printf("MEMORY',
 'assert(newFallbacks<oldFallbacks);printf("FALLBACKS old=%lu new=%lu; identical reachability, discovery/iteration order, per-edge checks and metadata\\n",oldFallbacks,newFallbacks);\n clear();printf("MEMORY')
fixture=fixture.replace('clear();puts("PASS: correctness-only',
 'assert(newFallbacks<oldFallbacks);printf("FALLBACKS old=%lu new=%lu\\n",oldFallbacks,newFallbacks);clear();puts("PASS: correctness-only')
compile_and_run(fixture,'ReachableTerminalReuseRegression')
