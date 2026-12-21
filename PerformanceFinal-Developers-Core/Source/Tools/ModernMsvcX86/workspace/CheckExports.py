"""Check whether the modern build supplies the original Civ4 DLL imports."""

from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
DUMPBIN = HERE / 'msvc/bin/Hostx64/x86/dumpbin.exe'
ENGINE_IMPORT = re.compile(r'^\s+[0-9A-F]{8}\s+[0-9A-F]{8}\s+[0-9A-F]+\s+(\S+)', re.M)
DLL_EXPORT = re.compile(r'^\s+\d+\s+[0-9A-F]+\s+(?:[0-9A-F]{8}\s+)?(\?\S+|[A-Za-z_]\w+)', re.M)


def main():
    dll = Path(sys.argv[1]).resolve()
    imports = set(ENGINE_IMPORT.findall((HERE / 'civ4-imports.txt').read_text(encoding='utf-8-sig')))
    if len(imports) < 100:
        raise ValueError('Civ4 delay-import table was not read')
    result = subprocess.check_output([DUMPBIN, '/exports', dll], text=True, encoding='cp1252')
    (HERE / 'native/exports.txt').write_text(result, encoding='utf-8')
    exports = set(DLL_EXPORT.findall(result))
    missing = sorted(imports - exports)
    (HERE / 'native/missing-exports.txt').write_text(''.join(name + '\n' for name in missing))
    print(f'Civ4 imports {len(imports)} symbols; DLL exports {len(exports)}; missing {len(missing)}')
    for name in missing[:30]:
        print(name)
    return bool(missing)


if __name__ == '__main__':
    raise SystemExit(main())
