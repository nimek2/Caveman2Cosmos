"""Run real Civilopedia list/navigation code with Civ4's Python 2.4 interpreter."""
from pathlib import Path
import os
import subprocess
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
common = Path(subprocess.check_output(['git', 'rev-parse', '--git-common-dir'], cwd=ROOT, text=True).strip())
if not common.is_absolute(): common = ROOT / common
deps = common.resolve().parent / 'Build/deps'
out = Path(os.environ.get('C2C_STACK_TEST_OUTPUT', str(ROOT / 'Build/StackPromotionsPedia')))
out.mkdir(parents=True, exist_ok=True)

def xml(path):
    root = ET.parse(ROOT / path).getroot()
    for element in root.iter(): element.tag = element.tag.split('}')[-1]
    return root

texts = {item.findtext('Tag'): item for item in xml('Assets/XML/GameText/StackPromotions_CIV4GameText.xml')}
key = texts['TXT_KEY_PEDIA_CATEGORY_STACK_PROMOTIONS']
assert all(item.text == 'Stack Promotions' for item in key if item.tag != 'Tag')
data = []
for path in (ROOT / 'Assets/XML/Units').glob('*PromotionInfos.xml'):
    for info in xml(path.relative_to(ROOT)).findall('.//PromotionInfo'):
        name = info.findtext('Type')
        is_stack = int(info.findtext('iStackSupportKind', '0')) != 0
        assert name.startswith('PROMOTION_STACK_') == is_stack, name
        if is_stack:
            data.append((name, texts[info.findtext('Description')].findtext('English')))
assert len(data) == 70
assert sum(name.startswith('PROMOTION_STACK_OVERCROWDED') for name, _ in data) == 4
# Test doubles use only verified bindings, including inherited CvInfoBase methods.
bindings = (ROOT / 'Sources/CyInfoInterface1.cpp').read_text()
for name in ('getType', 'getDescription', 'getPromotionLine', 'isEquipment', 'isStatus', 'isBuildUp'):
    assert '.def("' + name + '"' in bindings, name
dataset = out / 'promotions.py'
dataset.write_text('STACK_PROMOTIONS = ' + ascii(data) + '\n', encoding='ascii')
source = out / 'PediaPython24.cpp'
source.write_text(r'''
#include <Python.h>
int main(int argc, char** argv) {
    Py_NoSiteFlag = 1; Py_Initialize(); PySys_SetArgv(argc, argv);
    int result = PyRun_SimpleString("execfile('Test/StackPromotionsPediaUI24.py')");
    Py_Finalize(); return result != 0;
}
''', encoding='ascii')
toolkit = deps / 'Microsoft Visual C++ Toolkit 2003'
windows = deps / 'Microsoft SDKs/Windows/v6.0'
python = deps / 'Python24'
env = dict(os.environ)
env['PATH'] = str(toolkit / 'bin') + os.pathsep + str(python / 'libs') + os.pathsep + env['PATH']
args = [str(toolkit / 'bin/cl.exe'), '/nologo', '/MD', '/EHsc']
for include in (toolkit / 'include', windows / 'Include', python / 'include'):
    args.append('/I' + str(include))
args += [str(source), '/Fo' + str(out / 'PediaPython24.obj'), '/Fe' + str(out / 'PediaPython24.exe'),
         '/link', '/LIBPATH:' + str(toolkit / 'lib'), '/LIBPATH:' + str(windows / 'Lib'),
         '/LIBPATH:' + str(python / 'libs')]
subprocess.run(args, cwd=out, env=env, check=True)
result = subprocess.run([str(out / 'PediaPython24.exe'), str(dataset)], cwd=ROOT, env=env,
                        text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
(out / 'Python24.log').write_text(result.stdout, encoding='utf-8')
result.check_returncode()
print(result.stdout.splitlines()[-1])
