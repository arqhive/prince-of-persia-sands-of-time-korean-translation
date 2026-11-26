import argparse
import csv
import hashlib
import mmap
import os
import shutil
import struct
import tempfile
from contextlib import ExitStack
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import pyxdelta


ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / 'patcher'
VERSION = '0.9'
PACKAGE = f'GPTE_KPatch_v{VERSION}'
IMAGE = 'PopSoT-Korean-Warhaven.iso'
RELEASE = ROOT / '최종판'
CHUNK = 8 * 1024 * 1024
MANIFEST_FIELDS = ('kind', 'path', 'offset', 'size', 'sha256', 'delta', 'result_size', 'result_sha256')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file_table(image):
    offset, size = struct.unpack_from('>II', image, 0x424)
    table = image[offset:offset + size]
    count = struct.unpack_from('>I', table, 8)[0]
    files = {}
    directories = [('', count)]
    for index in range(1, count):
        word, start, length = struct.unpack_from('>III', table, index * 12)
        name_offset = count * 12 + (word & 0xFFFFFF)
        name = table[name_offset:table.index(b'\0', name_offset)].decode('ascii')
        while index >= directories[-1][1]:
            directories.pop()
        path = directories[-1][0] + '/' + name
        if word >> 24:
            directories.append((path, length))
        else:
            files[path] = start, length
    return (offset, size), files


def boot_ranges(image):
    apploader_size, trailer_size = struct.unpack_from('>II', image, 0x2454)
    dol = struct.unpack_from('>I', image, 0x420)[0]
    offsets = struct.unpack_from('>18I', image, dol)
    sizes = struct.unpack_from('>18I', image, dol + 0x90)
    dol_size = max(offset + size for offset, size in zip(offsets, sizes) if size)
    return [('부트 헤더 및 앱로더', 0, 0x2460 + apploader_size + trailer_size), ('main.dol', dol, dol_size)]


def require_same_range(before, after, start, end):
    for offset in range(start, end, CHUNK):
        stop = min(end, offset + CHUNK)
        if before[offset:stop] != after[offset:stop]:
            raise ValueError(f'Unexpected change outside disc file patches at {offset:#x}')


def build_manifest(original, final, package):
    with ExitStack() as stack:
        images = [stack.enter_context(mmap.mmap(stack.enter_context(path.open('rb')).fileno(), 0,
                                               access=mmap.ACCESS_READ)) for path in (original, final)]
        before, after = images
        if before[:8] != b'GPTE41\x00\x01' or before[:8] != after[:8] or len(before) != len(after):
            raise ValueError('Expected equal-sized GPTE41 Rev 1 disc images')
        table, original_files = file_table(before)
        final_table, final_files = file_table(after)
        if table != final_table or original_files.keys() != final_files.keys():
            raise ValueError('The file table must retain its position, length, and paths')

        data = package / 'data'
        data.mkdir()
        config = {
            'game_id': 'GPTE41', 'revision': 1, 'version': VERSION, 'disc_size': len(before),
            'data_end': max(offset + size for offset, size in original_files.values()),
            'result_sha256': digest(after),
        }
        manifest = []
        for name, offset, size in boot_ranges(before):
            manifest.append({'kind': 'boot', 'path': name, 'offset': offset, 'size': size,
                             'sha256': digest(before[offset:offset + size])})

        entries = [('/FST', *table, *final_table)]
        entries.extend((path, *original_files[path], *final_files[path]) for path in original_files)
        changed_ranges = []
        with tempfile.TemporaryDirectory(dir=package.parent) as temp:
            source = Path(temp) / 'source.bin'
            result = Path(temp) / 'result.bin'
            delta = Path(temp) / 'patch.xdelta'
            for path, offset, size, target_offset, target_size in entries:
                if offset != target_offset or target_size > size:
                    raise ValueError(f'File was moved or exceeds its original extent: {path}')
                old = before[offset:offset + size]
                new = after[offset:offset + target_size]
                entry = {'kind': 'fst' if path == '/FST' else 'file', 'path': path,
                         'offset': offset, 'size': size, 'sha256': digest(old)}
                if old != new:
                    tail = after[offset + target_size:offset + size]
                    if tail.count(b'\0') != len(tail):
                        raise ValueError(f'Nonzero bytes in truncated file extent: {path}')
                    patch_name = f'{len(changed_ranges):03d}.xdelta'
                    source.write_bytes(old)
                    result.write_bytes(new)
                    previous_directory = Path.cwd()
                    try:
                        os.chdir(temp)
                        if not pyxdelta.run(source.name, result.name, delta.name):
                            raise RuntimeError(f'Could not create delta for {path}')
                    finally:
                        os.chdir(previous_directory)
                    delta.replace(data / patch_name)
                    entry.update(delta=patch_name, result_size=target_size, result_sha256=digest(new))
                    changed_ranges.append((offset, offset + size))
                    print(f'{patch_name} {path}', flush=True)
                manifest.append(entry)

        end = 0
        for start, stop in sorted(changed_ranges):
            require_same_range(before, after, end, start)
            end = stop
        require_same_range(before, after, end, len(before))
        (data / 'config.txt').write_text(''.join(f'{key}={value}\n' for key, value in config.items()), encoding='utf-8')
        with (data / 'manifest.txt').open('w', encoding='utf-8', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=MANIFEST_FIELDS, delimiter='\t', lineterminator='\n')
            writer.writeheader()
            writer.writerows(manifest)
        return config


def write_package(output, image):
    output.mkdir(exist_ok=True)
    package = output / PACKAGE
    package.mkdir()
    config = build_manifest(ROOT / 'work' / 'original.iso', image, package)
    (package / 'patch.ps1').write_text((TEMPLATES / 'patch.ps1').read_text(encoding='utf-8'), encoding='utf-8-sig')
    readme = (TEMPLATES / 'README.txt').read_text(encoding='utf-8').format(version=config['version'])
    (package / 'README.txt').write_text(readme, encoding='utf-8-sig')
    (package / '패치하기.bat').write_text((TEMPLATES / '패치하기.bat').read_text(encoding='ascii'), encoding='ascii')

    binaries = package / 'bin'
    binaries.mkdir()
    shared_tools = ROOT.parent.parent / '한국어화' / '도구'
    xdelta = shared_tools / 'xdelta3' / '3.1.0' / 'xdelta3-3.1.0-x86_64.exe'
    shutil.copy2(xdelta, binaries / 'xdelta3.exe')
    wit = shared_tools / 'Wiimms ISO Tools' / '3.05a-r8638'
    for name in ('wit.exe', 'cygcrypto-1.1.dll', 'cygncursesw-10.dll', 'cygwin1.dll', 'cygz.dll'):
        shutil.copy2(wit / name, binaries / name)
    shutil.copy2(wit / 'GPL-2.0.txt', binaries / 'wit-gpl-2.0.txt')

    archive_path = output / f'{PACKAGE}.zip'
    with ZipFile(archive_path, 'x', compression=ZIP_DEFLATED) as archive:
        for path in sorted(package.rglob('*')):
            if path.is_file():
                archive.write(path, path.relative_to(output))
    with ZipFile(archive_path) as archive:
        if invalid := archive.testzip():
            raise ValueError(f'Generated ZIP failed CRC verification at {invalid}')
    with archive_path.open('rb') as stream:
        archive_hash = hashlib.file_digest(stream, 'sha256').hexdigest()
    (output / f'SHA256SUMS_v{VERSION}.txt').write_text(f'{archive_hash}  {archive_path.name}\n', encoding='ascii', newline='\n')
    print(f'{archive_path} ({archive_path.stat().st_size:,} bytes)', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Build the GPTE41 Warhaven file-based patch package.')
    parser.add_argument('output', type=Path)
    parser.add_argument('--image', type=Path, default=RELEASE / IMAGE)
    args = parser.parse_args()
    write_package(args.output, args.image)
