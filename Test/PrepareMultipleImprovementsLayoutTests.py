"""Compile real CvInitCore headers against master to preserve EXE field offsets."""
from pathlib import Path
import re
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
output = root / 'Build/MultipleImprovementsLayoutTests'
output.mkdir(parents=True, exist_ok=True)
legacy = subprocess.check_output(['git', 'show', 'master:Sources/CvInitCore.h'], cwd=root).decode('latin1')
legacy = legacy.replace('CIV4_INITCORE_H', 'CIV4_LEGACY_INITCORE_H')
legacy = re.sub(r'\bCvInitCore\b', 'LegacyCvInitCore', legacy)
(output / 'LegacyCvInitCore.h').write_bytes(legacy.encode('latin1'))
fields = []
for line in legacy.splitlines():
    match = re.search(r'\b(m_\w+)\s*;', line)
    if match and 'static ' not in line and '(' not in line and not line.lstrip().startswith('//'):
        fields.append(match.group(1))
candidate = (root / 'Sources/CvInitCore.h').read_bytes().decode('latin1')
if '--reproduce-before-fix' in sys.argv:
    candidate = candidate.replace('\tbool m_bMultipleImprovementsMissingFromSave;', '')
    candidate = candidate.replace('\tunsigned int m_uiSyncRandSeed;', '\tbool m_bMultipleImprovementsMissingFromSave;\n\tunsigned int m_uiSyncRandSeed;')
(output / 'CvInitCoreUnderTest.h').write_bytes(candidate.encode('latin1'))
source = '''#include "CvGameCoreDLL.h"
#include <stddef.h>
#define protected public
#include "CvInitCoreUnderTest.h"
#include "LegacyCvInitCore.h"
#undef protected
'''
for name in fields:
    source += 'typedef char Preserve_%s[(offsetof(CvInitCore, %s) == offsetof(LegacyCvInitCore, %s)) ? 1 : -1];\n' % (name, name, name)
(output / 'LayoutTests.cpp').write_text(source, encoding='ascii')
configuration = (root / 'Build/validation.bff').read_text()
configuration = configuration.replace(".SOURCE_DIR         = '$_WORKING_DIR_$'", ".SOURCE_DIR         = '%s'" % (root / 'Sources').as_posix())
configuration += '''
ObjectList('MultipleImprovements-layout')
{
    Using(.ConfigRelease)
    .CompilerInputFiles = { '%s/LayoutTests.cpp' }
    .CompilerOutputPath = '%s/objects'
    .CompilerOptions = '$CLOptions$ /c /Fo"%%2" "%%1"'
}
''' % (output.as_posix(), output.as_posix())
(output / 'layout.bff').write_text(configuration, encoding='utf-8')
print('Prepared compile-time checks for %d existing CvInitCore field offsets.' % len(fields))
