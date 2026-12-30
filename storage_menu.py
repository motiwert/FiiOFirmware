#!/usr/bin/env python3
"""Add the Storage mode launcher tile to the exact V2.73 MonoFix2 firmware.

Creates a new image/kit on the computer; never modifies an attached device.
"""
import argparse
from copy import copy
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

import wifi_off

ROOT = Path(__file__).resolve().parent
BASE = 0x400000
UI = 'usr/bin/mq_ui'
APP_JSON = 'usr/project/config/ui/set_menu/app.json'
AUDIO_JSON = 'usr/project/config/ui/set_menu/audio_setting.json'
ICON = 'usr/project/config/img/apps/launcher/streaming_media_p.png'
BASE_IMAGE_SHA = 'f901154e2747c663fea9043c4bb1f7dc2ca4b1774363a7edfc1e610b8f31f4f5'
BASE_KIT_SHA = '14ef30f37e982fba2cb1356292a37ebf2fad8d45f2b50e216a28197cd097ac61'
UI_SHA = '32079caa9899550e1e9ed7e86d03078f40a5b6bad451311de537c2223886f573'
PATCHED_UI_SHA = 'd9f4fa7af084e510fb2681b9d86e31d1eefd22f0a13bf65275f887798dbcd7f9'
APP_SHA = '4238c6fce0a6e2c17bef8697722d034002d35a94c533cd9e17ab592cbc984263'
AUDIO_SHA = 'c2840df963dada0e7dc345b395659e23dff8dcd6481434f586592e246e089b70'
ICON_SHA = 'c34642ad61534ea05344bfad4b99497c15909a2c2b787a66b68fb452572aed04'
MAX_IMAGE_SIZE = 81620992
STUB = 0x83e900  # mapped RX padding after English lookup code, before its table
OLD_MAIN = 'DISC273-MonoFix2.squashfs'
NEW_MAIN = 'DISC273-MonoFix2-Storage.squashfs'
APP_DIR = 'disc-custom-firmware-installer/'
REF_DIR = 'DISC273-reference/'
SOURCE_ZIP = REF_DIR + 'WiFi-patch-source.zip'
NEW_KIT = 'FiiO-DISC-V2.73-MonoFix2-Storage-microSD.zip'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(data, expected, label):
    if sha(data) != expected:
        raise ValueError(f'Expected exact MonoFix2 {label}')


def jump(target, link=False):
    return (0x0c000000 if link else 0x08000000) | (target >> 2)


# The stock launcher handler at 43399c selects one of five built-in
# actions. Index 4 reaches 4339d0 (Streaming). Leave all other entries,
# event callbacks and the number of tiles alone.
# Stock Settings' Storage mode action (474f68) tests the playback flag
# at +84, calls 461e14 if needed, then changes mode, pending USB fields,
# and schedules the mode command. Native 4756d4(mode=4) performs the same
# latter sequence, including transition animation and delayed 06d5.
# Use a normal o32 stack frame and preserve RA across both native calls.
STUB_WORDS = (
    0x27bdffe0, 0xafbf001c,          # addiu sp,-32; sw ra,28(sp)
    0x3c080090, 0x250806b8,          # t0 = 0x9006b8 (settings)
    0x8d09000c, 0x240a0004,          # t1 = current mode; t2 = Storage
    0x112a0008, 0,                   # if already mode 4, return
    0x91090054, 0x11200003, 0,       # if playback flag clear, skip stop
    jump(0x461e14, True), 0,         # same stock preparation
    jump(0x4756d4, True), 0x24040004,# native switch to mode 4
    0x8fbf001c, 0x03e00008, 0x27bd0020,
)


def patch_ui(ui):
    require(ui, UI_SHA, 'UI')
    out = bytearray(ui)
    # Match the original instruction, its delay slot and the actual launcher
    # tables. The icon file is replaced in place, so its path is unchanged.
    for address, old, new in (
        (0x4339d0, jump(0x47e0b0), jump(STUB)),
        (0x6af1d8, 0x6af06c, 0x6b3a7c),  # fallback: native Storage label
    ):
        if struct.unpack_from('<I', out, address - BASE)[0] != old:
            raise ValueError(f'Unexpected launcher word at {address:#x}')
        struct.pack_into('<I', out, address - BASE, new)
    if struct.unpack_from('<I', ui, 0x4339d4 - BASE)[0] != 0:
        raise ValueError('Unexpected launcher delay slot')
    if struct.unpack_from('<I', ui, 0x6af1b0 - BASE)[0] != 0x4339d0:
        raise ValueError('Unexpected action table')
    if struct.unpack_from('<I', ui, 0x6af1c4 - BASE)[0] != 0x6af154:
        raise ValueError('Unexpected icon table')
    code = struct.pack('<%dI' % len(STUB_WORDS), *STUB_WORDS)
    ph = struct.unpack_from('<I', ui, 28)[0]
    stride, count = struct.unpack_from('<HH', ui, 42)
    loads = [struct.unpack_from('<8I', ui, p) for p in
             range(ph, ph + stride * count, stride)
             if struct.unpack_from('<I', ui, p)[0] == 1]
    start = STUB - BASE
    if (len(loads) != 2 or loads[0][1:3] != (0, BASE)
            or loads[0][6] != 5 or start + len(code) > loads[0][4]
            or STUB + len(code) > 0x83ef00 or any(ui[start:start+len(code)])):
        raise ValueError('No verified free mapped space for launcher routine')
    out[start:start+len(code)] = code
    # No ELF relocation, resize or new segment needed.
    if sha(out) != PATCHED_UI_SHA:
        raise ValueError("Unexpected patched UI hash")
    return bytes(out)


def patch_labels(app, audio):
    require(app, APP_SHA, 'launcher labels')
    require(audio, AUDIO_SHA, 'audio settings labels')
    data, labels = json.loads(app), json.loads(audio)['label']
    if set(data['label']) != set(labels):
        raise ValueError('Unexpected localization tables')
    for lang, row in data['label'].items():
        if len(row['obj_items']) != 6:
            raise ValueError(f'Unexpected launcher layout: {lang}')
        row['obj_items'][4] = labels[lang]['obj_items'][14]
    if data['label']['en']['obj_items'][4] != 'Storage mode':
        raise ValueError('Unexpected English storage label')
    return (json.dumps(data, ensure_ascii=False, indent=4) + '\n').encode()


def modify(files):
    result = files.copy()
    icon = (ROOT / 'storage_menu/storage-icon.png').read_bytes()
    require(files[ICON][1], ICON_SHA, 'launcher icon')
    replacements = {
        UI: patch_ui(files[UI][1]),
        APP_JSON: patch_labels(files[APP_JSON][1], files[AUDIO_JSON][1]),
        ICON: icon,
    }
    for name, content in replacements.items():
        result[name] = (files[name][0], content)
    return result


def build_image(source, output):
    if wifi_off.file_hash(source) != BASE_IMAGE_SHA:
        raise ValueError('Start with the exact MonoFix2 MainOS, not stock/Standard')
    if os.path.lexists(output):
        raise FileExistsError(output)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        work = Path(temp)
        pseudo = work / 'files.pseudo'
        original = wifi_off.read_fs(source, pseudo)
        pseudo.unlink()
        result = modify(original)
        changed = {p for p in original if original[p] != result[p]}
        if changed != {UI, APP_JSON, ICON} or result.keys() != original.keys():
            raise ValueError('Unexpected changed filesystem entries')
        with source.open('rb') as f:
            timestamp = struct.unpack_from('<I', f.read(12), 8)[0]
        image = work / NEW_MAIN
        wifi_off.write_fs(result, pseudo, image, timestamp)
        pseudo.unlink()
        if image.stat().st_size > MAX_IMAGE_SIZE or wifi_off.read_fs(image, pseudo) != result:
            raise ValueError('MainOS size or readback mismatch')
        os.link(image, output)
        print(f'Verified {len(result)} entries; only {sorted(changed)} changed.')
        print(f'{wifi_off.file_hash(output)}  {output}')


def updated_guide(guide, digest):
    text = guide.decode('utf-8')
    text = text.replace('MonoFix2, English UI, Wi-Fi off',
                        'MonoFix2 + Storage, English UI, Wi-Fi off', 1)
    text = text.replace('The Streaming tile and factory diagnostics remain.',
                        'The Streaming tile is replaced with Storage mode. The original\n'
                        'Working mode selection remains available; factory diagnostics remain.')
    text = text.replace('NoWiFiMenu, English or first MonoFix kits',
                        'NoWiFiMenu, English, first MonoFix or MonoFix2 kits')
    text = text.replace(OLD_MAIN, NEW_MAIN).replace(BASE_IMAGE_SHA, digest)
    if NEW_MAIN not in text or digest not in text or 'The Streaming tile and factory diagnostics remain.' in text:
        raise ValueError('Unexpected original installation guide')
    return text.encode('utf-8')


def patch_source_zip(data):
    out = BytesIO()
    names = ('storage_menu.py', 'storage_menu/storage-icon.png', 'STORAGE-MENU-BUILD.md',
             'test_storage_menu.py')
    updated_tests = {'test_menu.py', 'test_english.py'}
    with ZipFile(BytesIO(data), 'r') as before, ZipFile(out, 'w') as after:
        if set(names) & set(before.namelist()):
            raise ValueError('Expected original source kit')
        for item in before.infolist():
            body = (ROOT / item.filename).read_bytes() if item.filename in updated_tests else before.read(item)
            after.writestr(copy(item), body)
        for name in names:
            item = ZipInfo(name, (2026, 12, 30, 0, 0, 0))
            item.external_attr = 0o100644 << 16
            after.writestr(item, (ROOT / name).read_bytes(), compress_type=ZIP_DEFLATED)
    return out.getvalue()


def pack_kit(template, image, output):
    digest = wifi_off.file_hash(image)
    image_bytes = image.read_bytes()
    checks = output.with_suffix(output.suffix + '.sha256')
    if os.path.lexists(output) or os.path.lexists(checks):
        raise FileExistsError('Output ZIP or checksum already exists')
    with ZipFile(template) as old:
        expected = {APP_DIR + OLD_MAIN, APP_DIR + OLD_MAIN + '.sha256',
                    'START-HERE.txt', SOURCE_ZIP, REF_DIR + 'SHA256SUMS.txt'}
        if not expected <= set(old.namelist()) or len(set(old.namelist())) != len(old.infolist()):
            raise ValueError('Unexpected installer layout')
        if sha(old.read(APP_DIR + OLD_MAIN)) != BASE_IMAGE_SHA:
            raise ValueError('Original embedded MainOS hash mismatch')
        replacement = {
            APP_DIR + NEW_MAIN: image_bytes,
            APP_DIR + NEW_MAIN + '.sha256': f'{digest}  {NEW_MAIN}\n'.encode(),
            'START-HERE.txt': updated_guide(old.read('START-HERE.txt'), digest),
            SOURCE_ZIP: patch_source_zip(old.read(SOURCE_ZIP)),
        }
        origins = REF_DIR + 'ORIGINS.txt'
        if origins in old.namelist():
            replacement[origins] = old.read(origins) + b'\nAdditional patch: replace Streaming launcher tile with Storage mode.\n'
        manifest = []
        mapped = []
        for item in old.infolist():
            info = copy(item)
            info.filename = item.filename.replace(OLD_MAIN, NEW_MAIN)
            body = replacement[info.filename] if info.filename in replacement else old.read(item)
            if info.filename.startswith(APP_DIR) and not info.is_dir():
                manifest.append(f'{sha(body)}  {info.filename}\n')
            mapped.append((info, body))
        replacement[REF_DIR + 'SHA256SUMS.txt'] = ''.join(manifest).encode()
        if len(manifest) != 6:
            raise ValueError('Unexpected installer file count')
        with tempfile.TemporaryDirectory(dir=output.parent) as temp:
            staged = Path(temp) / output.name
            with ZipFile(staged, 'w') as new:
                for info, body in mapped:
                    new.writestr(info, replacement.get(info.filename, body), compresslevel=6)
            with ZipFile(staged) as verify:
                if verify.testzip() or not replacement.keys() <= set(verify.namelist()):
                    raise ValueError('Kit failed readback')
                if sha(verify.read(APP_DIR + NEW_MAIN)) != digest:
                    raise ValueError('Output MainOS checksum mismatch')
                # Confirm the installer app and recovery bytes were unchanged.
                for item in old.infolist():
                    if item.filename.startswith(APP_DIR) and OLD_MAIN not in item.filename:
                        if old.read(item) != verify.read(item.filename):
                            raise ValueError(f'Unexpected installer change: {item.filename}')
            checksum = wifi_off.file_hash(staged)
            os.link(staged, output)
            with checks.open('x') as f:
                f.write(f'{checksum}  {output.name}\n')
    print(checks.read_text(), end='')


def build_kit(source, output):
    if wifi_off.file_hash(source) != BASE_KIT_SHA:
        raise ValueError('Expected the exact original V2.73 MonoFix2 microSD kit')
    if os.path.lexists(output) or os.path.lexists(output.with_suffix(output.suffix + '.sha256')):
        raise FileExistsError(output)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        work = Path(temp)
        base = work / OLD_MAIN
        with ZipFile(source) as archive:
            base.write_bytes(archive.read(APP_DIR + OLD_MAIN))
        image = work / NEW_MAIN
        build_image(base, image)
        pack_kit(source, image, output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='Original MonoFix2 installer ZIP or its exact MainOS')
    parser.add_argument('output', type=Path, help='New firmware ZIP or .squashfs')
    parser.add_argument('--image', action='store_true', help='Build only the standalone MainOS image')
    args = parser.parse_args()
    try:
        (build_image if args.image else build_kit)(args.source.resolve(), args.output.absolute())
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        sys.exit(f'Build failed: {exc}')
