# Execute the actual Civilopedia module and list/navigation paths in Python 2.4.
import sys
execfile(sys.argv[1]) # XML-derived STACK_PROMOTIONS supplied by the host runner.

class Promotion:
    def __init__(self, name, description, equipment=False, status=False, buildup=False):
        self.name, self.description = name, description
        self.equipment, self.status, self.buildup = equipment, status, buildup
    def getType(self): return self.name
    def getDescription(self): return self.description
    def getPromotionLine(self):
        assert not self.name.startswith('PROMOTION_STACK_')
        return int(self.buildup)
    def isEquipment(self): return self.equipment
    def isStatus(self): return self.status

class PromotionLine:
    def __init__(self, buildup): self.buildup = buildup
    def isBuildUp(self): return self.buildup

infos = [Promotion(name, description) for name, description in STACK_PROMOTIONS]
stackCount = len(infos)
for equipment in (False, True):
    for status in (False, True):
        for buildup in (False, True):
            infos.append(Promotion('PROMOTION_REGULAR_%d' % len(infos),
                                   'Regular %d' % len(infos), equipment, status, buildup))

class Context:
    def getNumPromotionInfos(self): return len(infos)
    def getPromotionInfo(self, index): return infos[index]
    def getPromotionLineInfo(self, index): return PromotionLine(index == 1)

class Translator:
    def getText(self, key, args):
        if key == 'TXT_KEY_PEDIA_CATEGORY_STACK_PROMOTIONS': return 'Stack Promotions'
        return key

class Widgets:
    WIDGET_PEDIA_JUMP_TO_PROMOTION = 42

extension = type(sys)('CvPythonExtensions')
extension.CyGlobalContext = Context
extension.CyTranslator = Translator
extension.WidgetTypes = Widgets
sys.modules['CvPythonExtensions'] = extension
for name in ('HandleInputUtil', 'UnitUpgradesGraph'):
    sys.modules[name] = type(sys)(name)
helper = type(sys)('HelperFunctions')
helper.HelperFunctions = lambda args: object()
sys.modules['HelperFunctions'] = helper
source = open('Assets/Python/Screens/Pedia/Pedia.py', 'rb').read().replace('\r', '')
scope = {'__name__': 'StackPediaUnderTest'}
exec compile(source, 'Pedia.py', 'exec') in scope
Pedia = scope['Pedia']
pedia = Pedia(0)
draws = []
def placeItems(widget, getter):
    assert widget == Widgets.WIDGET_PEDIA_JUMP_TO_PROMOTION
    assert getter(0) is infos[0]
    draws.append(list(pedia.aList))
pedia.placeItems = placeItems

# Execute the real label/subcategory registration statements, preserving indices.
registration = {'TRNSLTR': Translator()}
for line in source.splitlines():
    if line.startswith('\t\tszCat') and '= TRNSLTR.getText(' in line:
        exec line.strip() in registration
    elif line.startswith('\t\tPEDIA_SUB_PROMOTIONS\t'):
        exec line.strip() in registration
categories = registration['PEDIA_SUB_PROMOTIONS']
assert len(categories) == 6 and categories[5] == 'Stack Promotions'
dispatch = [line for line in source.splitlines()
            if 'szCatStackPromotions' in line and ': self.' in line]
assert len(dispatch) == 1
assert eval('{' + dispatch[0].strip() + '}', {'self': pedia}, registration)['Stack Promotions'] == pedia.placeStackPromotions

pedia.placeStackPromotions()
expected = sorted([(info.getDescription(), i) for i, info in enumerate(infos[:stackCount])])
assert draws[-1] == expected and len(expected) == stackCount
assert len(dict([(i, True) for name, i in draws[-1]])) == stackCount
for category in range(5):
    assert not [i for name, i in pedia.getPromotionList(category) if i < stackCount]
for info in infos[stackCount:]:
    expectedType = 0
    if info.equipment: expectedType = 3
    elif info.status: expectedType = 2
    elif info.buildup: expectedType = 1
    assert pedia.getPromotionType(info) == expectedType
# Stack entries take precedence even when they also have a status/equipment flag.
infos[0].equipment = infos[0].status = infos[0].buildup = True
assert pedia.getPromotionType(infos[0]) == 5
assert pedia.getPromotionList(5) == expected

# Actual promotion link branch: links from the index/unit/tech use this path.
start = source.index('\t\telif iCategory == self.PEDIA_PROMOTIONS:')
end = source.index('\n\t\telif ', start + 1)
navigation = '\n'.join([line[2:] for line in source[start:end].splitlines()])
navigation = navigation.replace('elif ', 'if ', 1)
pedia.PEDIA_PROMOTIONS = 4
pedia.mapSubCat = {4: categories}
for index in range(stackCount):
    local = {'self': pedia, 'GC': scope['GC'], 'iCategory': 4,
             'szSubCat': '', 'iObjectType': index}
    exec navigation in local
    assert local['bFuncByCat'] and local['szSubCat'] == 'Stack Promotions'
print 'PASS Python 2.4: %d Stack entries, list separation, existing categories and promotion links' % stackCount
