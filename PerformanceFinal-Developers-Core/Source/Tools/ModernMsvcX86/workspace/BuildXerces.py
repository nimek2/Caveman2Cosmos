"""Build the original Xerces release-static target with the x86 MSVC 19.44 tools."""

import os
from pathlib import Path
import shutil
import subprocess
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
XERCES = HERE / 'xerces-c-3.1.1'
PROJECT = XERCES / 'projects/Win32/VC7.1/xerces-all/XercesLib/XercesLib.vcproj'
BUILD = HERE / 'xerces-build'
BIN = HERE / 'msvc/bin/Hostx64/x86'
NINJA = ROOT / 'Build/OpenCiv4/deps/ninja/ninja.exe'
TOOLKIT = ROOT / 'Build/deps/Microsoft Visual C++ Toolkit 2003'
SDK = ROOT / 'Build/deps/Microsoft SDKs/Windows/v6.0'


def ninja_path(path):
    return Path(path).as_posix().replace(':', '$:').replace(' ', '$ ')


def main():
    project = ET.parse(PROJECT).getroot()
    configurations = project.find('Configurations')
    release = next(entry for entry in configurations
                   if 'Release' in entry.get('Name', '') and entry.get('ConfigurationType') == '4')
    name = release.get('Name')
    compiler = release.find("Tool[@Name='VCCLCompilerTool']")
    definitions = compiler.get('PreprocessorDefinitions').split(';')
    if 'XERCES_STATIC_LIBRARY' not in definitions:
        raise ValueError('Expected a static Xerces library')
    sources = []
    for entry in project.findall('.//Files//File'):
        path = (PROJECT.parent / entry.get('RelativePath')).resolve()
        if path.suffix.lower() != '.cpp':
            continue
        setting = entry.find(f"FileConfiguration[@Name='{name}']")
        if setting is not None and setting.get('ExcludedFromBuild') == 'TRUE':
            continue
        if not path.is_file() or not path.is_relative_to(XERCES):
            raise ValueError(f'Invalid Xerces source path: {path}')
        sources.append(path)

    util = XERCES / 'src/xercesc/util'
    config = (util / 'Xerces_autoconf_config.msvc.hpp').read_bytes()
    config = config.replace(b'#if (_MSC_VER >= 1400)', b'#if 0 /* Match the original VC 7.1 feature set. */')
    (util / 'Xerces_autoconf_config.hpp').write_bytes(config)
    BUILD.mkdir(exist_ok=True)
    (BUILD / 'obj').mkdir(exist_ok=True)
    flags = ['/nologo', '/c', '/O1', '/Ob2', '/MD', '/GR', '/EHsc', '/GL', '/Zc:wchar_t-',
             '/permissive', '/Zc:forScope-', '/Zc:sizedDealloc-', '/Zc:threadSafeInit-']
    flags += [f'/I{path}' for path in (XERCES / 'src', TOOLKIT / 'include', SDK / 'Include')]
    flags += [f'/D{definition}' for definition in definitions if definition]
    lines = [
        'rule compile',
        f'  command = "{BIN / "cl.exe"}" {subprocess.list2cmdline(flags)} /Fo$out $in',
        '  description = CL $in',
        'rule library',
        f'  command = "{BIN / "lib.exe"}" /nologo /OUT:$out @$out.rsp',
        '  rspfile = $out.rsp',
        '  rspfile_content = $in',
        '  description = LIB $out',
    ]
    objects = []
    for index, path in enumerate(sources):
        obj = f'obj/{index:03d}-{path.stem}.obj'
        lines.append(f'build {obj}: compile {ninja_path(path)}')
        objects.append(obj)
    lines.append(f"build XercesLib-modern.lib: library {' '.join(objects)}")
    (BUILD / 'build.ninja').write_text('\n'.join(lines) + '\n')
    print(f'{name}: {len(sources)} translation units', flush=True)
    environment = dict(os.environ)
    environment['PATH'] = str(BIN) + os.pathsep + environment['PATH']
    ninja = NINJA if NINJA.is_file() else shutil.which('ninja')
    if not ninja:
        raise FileNotFoundError('Ninja is required on PATH or in Build/OpenCiv4/deps/ninja')
    with (BUILD / 'build.log').open('w') as log:
        process = subprocess.run([ninja, '-j6'], cwd=BUILD, env=environment, stdout=log, stderr=subprocess.STDOUT)
    print('\n'.join((BUILD / 'build.log').read_text(errors='replace').splitlines()[-18:]))
    raise SystemExit(process.returncode)


if __name__ == '__main__':
    main()
