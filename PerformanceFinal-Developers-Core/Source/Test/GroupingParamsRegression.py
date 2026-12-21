"""Compile the real fluent grouping configuration; flags must be independent."""
from pathlib import Path
from NativeRegression import ROOT, compile_and_run

header = (ROOT/'Sources/GroupingParams.h').read_text(encoding='utf-8-sig')
compile_and_run(r'''
#include <cassert>
#include <cstdio>
#include <climits>
enum UnitAITypes {NO_UNITAI=-1, UNITAI_ATTACK_CITY};
enum MissionAITypes {NO_MISSIONAI=-1};
const int MAX_INT=INT_MAX;
''' + header.replace('#pragma once','').replace('#include "CvEnums.h"','') + r'''
int main() {
 for(int a=0;a<2;++a)for(int b=0;b<2;++b)for(int order=0;order<2;++order) {
  GroupingParams p;
  if(order) p.biggerGroupOnly(a!=0).mergeWholeGroup(b!=0);
  else p.mergeWholeGroup(b!=0).biggerGroupOnly(a!=0);
  assert(p.bBiggerGroupOnly==(a!=0));assert(p.bMergeWholeGroup==(b!=0));
  p.mergeWholeGroup(false);assert(!p.bMergeWholeGroup);assert(p.bBiggerGroupOnly==(a!=0));
 }
 GroupingParams siege;
 siege.withUnitAI(UNITAI_ATTACK_CITY).biggerGroupOnly().mergeWholeGroup().ignoreOwnUnitType().maxPathTurns(10);
 assert(siege.bBiggerGroupOnly && siege.bMergeWholeGroup);
 puts("PASS: actual fluent setters independent in both orders, true/false and siege call chain");
}
''', 'grouping_params')
