"""Upgrade pass keeps all decisions except using the proven membership query."""
import subprocess
from NativeRegression import ROOT, function
old=subprocess.check_output(['git','show','5d74bf2a2:Sources/CvPlayerAI.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvPlayerAI.cpp').read_text(encoding='latin1')
sig='void CvPlayerAI::AI_doTurnUnitsPost('
a=function(old,sig);b=function(new,sig)
assert a.replace('unitPlot->getBestDefender(getID()) == unitX','unitPlot->isBestDefender(unitX)',1)==b
assert 'foreach_(CvUnit* unitX, units())' in a
print('PASS actual upgrade pass unchanged except owned-unit defender membership query; native selector equivalence covered by BestDefenderMembershipRegression.py')
