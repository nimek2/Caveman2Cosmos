"""Internal native comparisons of actual civic building loops; never starts Civ4."""
import json
import struct
import subprocess
from NativeRegression import ROOT, function, compile_and_run

REFERENCE = '7de6f177d1f3a8846195176a7df876701e641271'

def previous(path):
    return subprocess.check_output(['git', 'show', REFERENCE + ':' + path], cwd=ROOT).decode('latin1')

current = (ROOT/'Sources/CvPlayerAI.cpp').read_text('latin1')
original = previous('Sources/CvPlayerAI.cpp')
globals_source = (ROOT/'Sources/CvGlobals.cpp').read_text('latin1')
globals_header = (ROOT/'Sources/CvGlobals.h').read_text('latin1')

def blocks(text):
    civic = function(text, 'int CvPlayerAI::AI_civicValue(')
    start = civic.index('\tif (pCapital != NULL)\n\t{\n\t\t//\tWarm up')
    end = civic.index('\n\t\t//TB Note:', start)
    prereq = civic[start:end] + '\n\t}'
    start = civic.index('\tbool bFinancialTrouble = AI_isFinancialTrouble();')
    end = civic.index('\n\tiTempValue = 0;\n\tfor (int iJ = 0; iJ < GC.getNumImprovementInfos();', start)
    commerce = civic[start:end]
    happiness = function(civic, '\tif (kCivic.isAnyBuildingHappinessChange())')
    return [prereq, commerce, happiness]

def evaluator(name, parts):
    result = []
    for stage, block in enumerate(parts):
        # Count only outer candidate visits, not the unchanged valuation loops.
        marker = ['\t\t\tbool bValidCivicsWith = true;', '\n\t\tfor (int iJ = 0; iJ < NUM_COMMERCE_TYPES;', '\n\t\t\tiTempValue = kCivic.getBuildingHappinessChanges(iI);'][stage]
        assert block.count(marker) == 1
        block = block.replace(marker, '\n if (Count) ++work[' + str(stage) + '];\n' + marker, 1)
        result.append('template<bool Count> int CvPlayerAI::' + name + str(stage) + '(CivicTypes eCivic, bool bCivicOptionVacuum) const {\n'
                      'const CvCivicInfo& kCivic=GC.getCivicInfo(eCivic); const Team& pTeam=team;\n'
                      'Capital* pCapital=capital?&city:NULL; int iValue=0,iTempValue=12345;\n' + block + '\nreturn iValue;\n}\n')
    return '\n'.join(result)

# Require the existing XML replacement and post-load rebuild hooks, including
# replacements that keep the same number of definitions.
assert globals_source.count('\tcacheBonusAssociatedBuildings();') == 2
replacement = globals_source.index('m_CivicInfoReplacements.updateReplacements(')
assert replacement < globals_source.index('\tcacheBonusAssociatedBuildings();', replacement)

parts = {
    'ENUM': function(globals_header, '\tenum CivicBuildingAssociation'),
    'FACTORY': function(globals_source, 'void cvInternalGlobals::cacheBonusAssociatedBuildings(').replace('{', '{\n ++indexBuildCalls;', 1),
    'OLD_FACTORY': function(previous('Sources/CvGlobals.cpp'), 'void cvInternalGlobals::cacheBonusAssociatedBuildings(').replace('cvInternalGlobals::', 'ReferenceGlobals::'),
    'GETTER': function(globals_source, 'const std::vector<BuildingTypes>& cvInternalGlobals::getCivicAssociatedBuildings('),
    'BONUS_GETTER': function(globals_source, 'const std::vector<BuildingTypes>& cvInternalGlobals::getBonusAssociatedBuildings('),
    'VALUATION': evaluator('baseline', blocks(original)) + evaluator('indexed', blocks(current)),
}
source = (ROOT/'Test/CivicBuildingIndexFixture.cpp.in').read_text()
for key, value in parts.items():
    source = source.replace('@' + key + '@', value)
assert '@VALUATION@' not in source
compile_and_run(source, 'CivicBuildingIndexRegression', architecture='x86')
path = ROOT/'Build/NativeAIRegression/CivicBuildingIndexRegression.bin'
raw = path.read_bytes()
counts = struct.unpack_from('<15Q', raw)
times = struct.unpack_from('<8d', raw, 15*8)
names = ['comparisons', 'buildingTypes', 'civicTypes', 'queriesPerStage',
         'prereqVisitsBefore', 'prereqVisitsAfter', 'commerceVisitsBefore', 'commerceVisitsAfter',
         'happinessVisitsBefore', 'happinessVisitsAfter', 'buildingValueCallsEach',
         'indexEntries', 'indexPayloadBytes', 'indexAllocatedBytes', 'queryIndexRebuilds']
data = dict(zip(names, counts))
data.update(zip(['prereqMsBefore', 'prereqMsAfter', 'commerceMsBefore', 'commerceMsAfter',
                 'happinessMsBefore', 'happinessMsAfter', 'indexBuildMsBefore', 'indexBuildMsAfter'], times))
data.update(passed=True, reference=REFERENCE, gameStarted=False, architecture='x86', compiler='Clang 23 /O2',
            scope='Synthetic XML/player/team/capital inputs; extracted production builders, getters and all three complete affected valuation blocks. Not full AI_civicValue, real loaded XML, game-state audit, or a game timing claim.',
            sameValuesAndOrderedDynamicCalls=True, xmlReloadSameSize=True,
            timing='Median of seven alternating-order batches, uninstrumented candidate loops; work counted in separate instantiations.')
data['addedIndexBuildMs'] = data['indexBuildMsAfter'] - data['indexBuildMsBefore']
data['evaluationMsBefore'] = sum(data[k+'MsBefore'] for k in ('prereq', 'commerce', 'happiness'))
data['evaluationMsAfter'] = sum(data[k+'MsAfter'] for k in ('prereq', 'commerce', 'happiness'))
data['netSavedMsIncludingOneBuild'] = data['evaluationMsBefore'] - data['evaluationMsAfter'] - data['addedIndexBuildMs']
assert all(data[k+'VisitsAfter'] <= data[k+'VisitsBefore'] for k in ('prereq', 'commerce', 'happiness'))
assert data['comparisons'] > 10000 and data['queryIndexRebuilds'] == 0
path.with_suffix('.json').write_text(json.dumps(data, indent=2))
print(json.dumps(data, indent=2))
