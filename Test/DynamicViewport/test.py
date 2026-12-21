"""Run the Dynamic Viewport regressions with Python 3 and CXX."""
from pathlib import Path
import subprocess
import sys

here = Path(__file__).resolve().parent
failed = []
for script in sorted(here.glob('*.py')):
    if script.name not in ('test.py', 'NativeRegression.py'):
        if subprocess.call([sys.executable, '-B', str(script)]):
            failed.append(script.name)
if failed:
    sys.exit('Failed ' + ', '.join(failed))
