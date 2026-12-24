"""Package the V2.73 menu variant using the original installer as a template."""
import argparse
from copy import copy
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
import tempfile
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parent
TEMPLATE = ROOT / 'installer/FiiO-DISC-V2.73-WiFi-OFF-microSD.zip'
KIT = TEMPLATE.with_name('FiiO-DISC-V2.73-NoWiFiMenu-microSD.zip')
TEMPLATE_HASH = '8515b9e2dd06e310d3e9efe8cc7a7831bd5b461802701cfc104020127383cdc9'
MAIN_HASH = 'b53877c0068a788d5d76d9ab60fb272974a46c12c04c5c16940b6cc3a2256cc3'
MAIN = 'DISC273-NoWiFiMenu.squashfs'
APP = 'disc-custom-firmware-installer/'
REF = 'DISC273-reference/'
SOURCES = ('wifi_off.py', 'hide_wifi.py', 'pack_menu.py', 'test_image.py',
           'test_menu.py', 'startup-scripts.diff', 'BUILD.md', 'MENU-BUILD.md',
           'NO-WIFI-MENU.txt')


ENGLISH_SOURCES = ('english_ui.py', 'english_labels.json', 'test_english.py',
                   'ENGLISH-BUILD.md', 'ENGLISH-INSTALL.txt')


MONO_SOURCES = ('pcm_handoff.py','test_handoff.py','pipeline.c','mono_fix.py', 'test_player.py', 'decoder_probe.c',
                'MONOFIX2-BUILD.md', 'MONOFIX2-INSTALL.txt')


def sources(english, mono=False):
    stream = BytesIO()
    with ZipFile(stream, 'w') as archive:
        for name in SOURCES + (ENGLISH_SOURCES if english else ()) + (MONO_SOURCES if mono else ()):
            info = ZipInfo(name, (2026, 12, 23, 0, 0, 0))
            info.external_attr = 0o100644 << 16
            archive.writestr(info, (ROOT / name).read_bytes(), compress_type=ZIP_DEFLATED)
    return stream.getvalue()


def build(image, *, english=False, mono=False):
    if mono:
        english = True
        kit = TEMPLATE.with_name('FiiO-DISC-V2.73-MonoFix2-microSD.zip')
        main_hash = 'f901154e2747c663fea9043c4bb1f7dc2ca4b1774363a7edfc1e610b8f31f4f5'
        filename = 'DISC273-MonoFix2.squashfs'
        guide_name = 'MONOFIX2-INSTALL.txt'
        changes = b'Wi-Fi-off, menu, English UI and mono playback patches'
    elif english:
        kit = TEMPLATE.with_name('FiiO-DISC-V2.73-English-microSD.zip')
        main_hash = '5a80bd7c9b5ed32438ea6584395cdcdd2e2d28924eb96d5e0caa981948462eb5'
        filename = 'DISC273-English.squashfs'
        guide_name = 'ENGLISH-INSTALL.txt'
        changes = b'Wi-Fi-off, menu and English UI patches'
    else:
        kit, main_hash, filename = KIT, MAIN_HASH, MAIN
        guide_name = 'NO-WIFI-MENU.txt'
        changes = b'Wi-Fi-off and menu patches'

    if sha256(TEMPLATE.read_bytes()).hexdigest() != TEMPLATE_HASH:
        raise ValueError('Incorrect original V2.73 Wi-Fi-off kit')
    main = image.read_bytes()
    if sha256(main).hexdigest() != main_hash:
        raise ValueError('Incorrect MainOS image for selected kit')
    guide = (ROOT / guide_name).read_bytes()
    if main_hash.encode() not in guide:
        raise ValueError('Check installation guide fingerprint')
    files = {
        'START-HERE.txt': guide,
        APP + filename: main,
        APP + filename + '.sha256': f'{main_hash}  {filename}\n'.encode(),
        REF + 'WiFi-patch-source.zip': sources(english, mono),
    }
    checks = kit.with_suffix('.zip.sha256')
    if kit.exists() or checks.exists():
        raise FileExistsError('Move the previous menu kit and checksum before rebuilding')
    with tempfile.TemporaryDirectory(dir=kit.parent) as folder:
        output = Path(folder) / kit.name
        manifest = []
        with ZipFile(TEMPLATE) as old, ZipFile(output, 'w') as new:
            for item in old.infolist():
                info = copy(item)
                name = info.filename = item.filename.replace('DISC273-WiFi-OFF.squashfs', filename)
                if name in files:
                    body = files[name]
                elif name == REF + 'SHA256SUMS.txt':
                    if len(manifest) != 6:
                        raise ValueError('Unexpected installer layout')
                    body = ''.join(manifest).encode()
                elif name == REF + 'ORIGINS.txt':
                    body = old.read(item).replace(b'Wi-Fi-only patch', changes)
                else:
                    body = old.read(item)
                if name.startswith(APP):
                    manifest.append(f'{sha256(body).hexdigest()}  {name}\n')
                new.writestr(info, body, compresslevel=6)
        with ZipFile(output) as verify:
            if verify.testzip() or not files.keys() <= set(verify.namelist()):
                raise ValueError('Kit failed readback')
        digest = sha256(output.read_bytes()).hexdigest()
        os.link(output, kit)
        with checks.open('x') as f:
            f.write(f'{digest}  {kit.name}\n')
        print(checks.read_text(), end='')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image', type=Path)
    parser.add_argument('--english', action='store_true', help='Package the English build')
    parser.add_argument('--mono', action='store_true', help='Package the English build with mono playback fixes')
    args = parser.parse_args()
    build(args.image, english=args.english, mono=args.mono)
