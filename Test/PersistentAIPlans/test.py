"""Run from any directory with Python 3 and g++."""
from pathlib import Path
import os
import subprocess
import shlex
import tempfile
import xml.etree.ElementTree as ET

here = Path(__file__).resolve().parent
root = here.parents[1]
sources = root / "Sources"
assets = root / "Assets"
key = "MainInterface__PersistentAIPlans"
config = ET.parse(assets / "Config/BUG Main Interface.xml")
entries = config.findall("./options[@id='MainInterface']/section[@id='Main']/option[@id='PersistentAIPlans']")
assert len(entries) == 1 and entries[0].get("default") == "False"
assert entries[0].get("type") == "boolean" and entries[0].get("key") == "PersistentAIPlans"
tab = (assets / "Python/BUG/Tabs/BugGeneralOptionsTab.py").read_text()
assert tab.count(key) == 1
assert 'self.addCheckbox(screen, right, "MainInterface__SmartTurnProcessing")\n\t\tself.addCheckbox(screen, right, "' + key + '")' in tab
text = ET.parse(assets / "XML/GameText/PersistentAIPlans_CIV4GameText.xml")
for suffix in ("TEXT", "HOVER"):
    tag = "TXT_KEY_BUG_OPT_" + key.upper() + "_" + suffix
    labels = [e for e in text.getroot() if e[0].text == tag]
    assert len(labels) == 1
    for lang in ("English", "Polish"):
        label = labels[0].findtext("{http://www.firaxis.com}" + lang)
        assert label and (suffix == "HOVER" or label == "Persistent AI Plans")

def source(name):
    return (sources / name).read_bytes().decode("latin1").replace("\r\n", "\n")

game = source("CvGame.cpp")
assert game.count('getBugOptionBOOL("' + key + '", false)') == 1
unit = source("CvUnitAI.cpp")
for function in ("AI_guardCityBestDefender", "AI_guardBonus", "AI_found", "AI_explore",
                 "AI_exploreRange", "AI_nextCityToImprove", "AI_pickTargetCity"):
    start = unit.index("CvUnitAI::" + function + "(")
    body = unit[start:unit.index("\n}", start)]
    assert "AI_recordPlan(" in body and "AI_plan" in body, function
for name in ("operator=", "AI_reset", "AI_setUnitAIType", "read"):
    start = unit.index("CvUnitAI::" + name + "(")
    assert "m_plan.clear();" in unit[start:unit.index("\n}", start)]
header = source("CvUnitAI.h")
decls = header[header.index("AIPlans::Plan m_plan;"):]
decls = decls[:decls.index("bool huntBarbs);")+len("bool huntBarbs);")]
guard = game[game.index("AIPlans::beginRound("):]
guard = guard[:guard.index(";")+1]
with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    (folder / "declarations.inc").write_text(decls)
    (folder / "boundary.inc").write_text(guard)
    binary = folder / "plans"
    subprocess.run([os.getenv("CXX", "g++"), "-std=c++03", "-Wall", "-Wextra", "-Werror",
                    "-O2", *shlex.split(os.getenv("CXXFLAGS", "")), "-I"+str(sources), "-I"+str(folder), str(here / "plans.cpp"),
                    "-o", str(binary)], check=True)
    path = folder / "hits.tsv"
    subprocess.run([str(binary), str(path)], check=True)
    results = [line.split("\t") for line in path.read_text().splitlines()]
    assert all(len(row) == 6 for row in results)
    assert {row[1] for row in results if int(row[4])} == {"siege", "worker", "explore", "settle", "garrison", "resource"}
print("PASS BUG wiring, defaults, localization, per-objective counters")
