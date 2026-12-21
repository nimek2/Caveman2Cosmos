"""Restore the exact Microsoft x86 tool packages and Xerces source used for the build."""

import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import urllib.request
import zipfile


HERE = Path(__file__).resolve().parent
MSVC_PREFIX = 'Contents/VC/Tools/MSVC/14.44.35207/'
XERCES_NAME = 'xerces-c-3.1.1.zip'
XERCES_URL = f'https://archive.apache.org/dist/xerces/c/3/sources/{XERCES_NAME}'
XERCES_SHA256 = '9f819de1fe453d42946f9e82fa7835a456fa2369c11304111aeb088bf5b70b2c'


def fetch(url, checksum):
    with urllib.request.urlopen(url, timeout=120) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != checksum.lower():
        raise ValueError(f'Unexpected package SHA-256: {url}')
    return data


def extract_entry(archive, entry, root, relative):
    path = Path(relative)
    if path.is_absolute() or path.drive or '..' in path.parts:
        raise ValueError(f'Unexpected archive entry: {entry}')
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(archive.read(entry))


def restore_tools():
    packages = json.loads((HERE / 'packages.lock.json').read_text(encoding='utf-8'))['packages']
    for package in packages:
        with zipfile.ZipFile(BytesIO(fetch(package['url'], package['sha256']))) as archive:
            for relative in package['files']:
                extract_entry(archive, MSVC_PREFIX + relative, HERE / 'msvc', relative)
        print(package['id'], len(package['files']), flush=True)


def restore_xerces():
    download = HERE / XERCES_NAME
    data = download.read_bytes() if download.exists() else fetch(XERCES_URL, XERCES_SHA256)
    if hashlib.sha256(data).hexdigest() != XERCES_SHA256:
        raise ValueError(f'Unexpected local archive SHA-256: {download}')
    with zipfile.ZipFile(BytesIO(data)) as archive:
        for entry in archive.namelist():
            if entry.startswith('xerces-c-3.1.1/') and not entry.endswith('/'):
                extract_entry(archive, entry, HERE, entry)
    download.write_bytes(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('component', choices=('all', 'tools', 'xerces'), default='all', nargs='?')
    component = parser.parse_args().component
    if component in ('all', 'tools'):
        restore_tools()
    if component in ('all', 'xerces'):
        restore_xerces()


if __name__ == '__main__':
    main()
