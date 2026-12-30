#!/usr/bin/env python3
"""Compare the exact original Settings action with the new launcher action.

Run either from stock mq_ui + config/icon files, or the exact MonoFix2 image.
QEMU executes the actual MIPS instructions; display/timer/IPC calls are mocked.
No device, USB cable, flash, or real storage mount is used by these tests.
"""
import argparse
from pathlib import Path
import json
import shutil
import struct
import subprocess
import tempfile
from zipfile import ZipFile
from io import BytesIO

import storage_menu as p
import english_ui
import hide_wifi

LOG = 0x910000
STATE = 0x9006b8
TIMER = 0x8fcd00
ENTRY = 0x83eb00
REG = {'zero':0, 'v0':2, 'a0':4, 'a1':5, 'a2':6, 'a3':7,
       't0':8, 't1':9, 's0':16, 'sp':29, 'ra':31}


def op_i(op, rs, rt, n):
    return op << 26 | REG[rs] << 21 | REG[rt] << 16 | (n & 0xffff)


def li(reg, value):
    return [op_i(15,'zero',reg,value >> 16), op_i(13,reg,reg,value)]


def lw(reg, base, offset=0):
    return op_i(35,base,reg,offset)


def sw(reg, base, offset=0):
    return op_i(43,base,reg,offset)


def jal(addr):
    return [p.jump(addr, True), 0]


def put(code, pos, words):
    struct.pack_into('<%dI' % len(words), code, pos - p.BASE, *words)


def mock(address, slot, result=0):
    # Count calls and save the last a0/a1/a2 values without touching s-registers.
    words = li('t0', LOG + slot * 16)
    words += [lw('t1','t0'), op_i(9,'t1','t1',1), sw('t1','t0'),
              sw('a0','t0',4),sw('a1','t0',8),sw('a2','t0',12)]
    words += li('v0', result) + [0x03e00008, 0]
    return address, words


def emulate(ui, qemu, action, mode, flag, present, usb_flag, directory):
    # Build a static test ELF using the same virtual addresses as the real UI.
    # The original binary on disk is never edited; mocks live only in this fixture.
    cut = 0x44f000
    code = bytearray(ui[:cut] + bytes(4096))
    struct.pack_into('<I',code,24,ENTRY)
    struct.pack_into('<I',code,32,0)
    struct.pack_into('<H',code,44,2)
    struct.pack_into('<HH',code,48,0,0)
    ph = struct.unpack_from('<I',code,28)[0]
    struct.pack_into('<8I',code,ph,1,0,p.BASE,p.BASE,cut,cut,5,0x1000)
    struct.pack_into('<8I',code,ph+32,1,cut,0x84f000,0x84f000,4096,
                     0x920000-0x84f000,6,0x1000)

    # Replace unused UI services. Mocks are just long enough for each real
    # routine's available entry space; use tail trampolines in free RX padding
    # to avoid overwriting adjacent production routines.
    mocks = [
        mock(0x461e14,0),                    # stock playback preparation
        mock(0x537540,1,0x910100),           # create a timer
        mock(0x537684,2),                    # restart existing timer
        mock(0x474aec,3),                    # switching overlay
        mock(0x49c8dc,4),                    # firmware IPC
        mock(0x5375dc,5),                    # delete timer
        mock(0x4f541c,6,4),                  # synthetic Settings event user data
        mock(0x476d70,7),                    # Settings row highlighting
        mock(0x444154,8),                    # Library
        mock(0x49eec8,9),                    # Settings/files/playing route
        mock(0x47e0b0,10),                   # original Streaming
    ]
    cursor = 0x83ec00
    for addr, words in mocks:
        put(code,addr,[p.jump(cursor),0])
        put(code,cursor,words)
        cursor += len(words)*4
    assert cursor <= 0x83ef00

    # Initialize the settings struct and timer, then dispatch a real action.
    words = li('t0',STATE)
    words += li('t1',mode) + [sw('t1','t0',12)]
    words += li('t1',flag) + [op_i(40,'t0','t1',84)]
    words += li('t1',usb_flag) + [op_i(40,'t0','t1',106)]
    words += li('t0',TIMER) + li('t1',0x910100 if present else 0) + [sw('t1','t0')]
    if action == 'settings':
        words += jal(0x474e50)
    else:
        words += li('a0',int(action)) + jal(0x43399c)
    # Stock timer callback sends mode 4 via the real firmware message wrapper.
    if action in ('settings','4') and mode != 4:
        words += jal(0x474d18)
    words += li('t0',STATE) + li('t1',LOG+192)
    words += [lw('v0','t0',12),sw('v0','t1'),lw('v0','t0',96),sw('v0','t1',4)]
    # write(1, LOG, 200), exit(0)
    words += li('v0',4004) + li('a0',1) + li('a1',LOG) + li('a2',200) + [0x0000000c]
    words += li('v0',4001) + li('a0',0) + [0x0000000c]
    assert ENTRY+4*len(words) <= 0x83ec00
    put(code,ENTRY,words)
    file = directory / 'ui-test.elf'
    file.write_bytes(code)
    file.chmod(0o755)
    proc = subprocess.run([qemu,'-cpu','P5600',str(file)],capture_output=True,check=True,timeout=10)
    if len(proc.stdout) != 200:
        raise AssertionError(f'Bad MIPS result: {proc.stdout!r} {proc.stderr!r}')
    return struct.unpack('<50I',proc.stdout)


def validate(ui, app, audio, icon, qemu):
    patched = p.patch_ui(ui)
    assert len(ui)==len(patched)
    allowed = set(range(0x4339d0-p.BASE,0x4339d4-p.BASE))
    allowed.update(range(0x6af1d8-p.BASE,0x6af1dc-p.BASE))
    allowed.update(range(p.STUB-p.BASE,p.STUB-p.BASE+4*len(p.STUB_WORDS)))
    assert all(a==b or i in allowed for i,(a,b) in enumerate(zip(ui,patched)))
    assert p.sha(patched)==p.PATCHED_UI_SHA
    orig, changed, stock = json.loads(app),json.loads(p.patch_labels(app,audio)),json.loads(audio)
    assert len(orig['label'])==11
    for lang,row in orig['label'].items():
        a=row['obj_items']; b=changed['label'][lang]['obj_items']
        assert a[:4]==b[:4] and a[5:]==b[5:]
        assert b[4]==stock['label'][lang]['obj_items'][14]
    assert p.sha(icon)==p.ICON_SHA
    new_icon=(p.ROOT/'storage_menu/storage-icon.png').read_bytes()
    assert icon[:8]==new_icon[:8]==b'\x89PNG\r\n\x1a\n'
    assert icon[16:24]==new_icon[16:24]==struct.pack('>II',146,143)
    for fn, data in [(p.patch_ui,patched),(lambda x:p.patch_labels(x,audio),app+b' ')]:
        try: fn(data)
        except ValueError: pass
        else: raise AssertionError('Expected exact input rejection')

    cases=0
    with tempfile.TemporaryDirectory() as folder:
        d=Path(folder)
        for mode in (0,1,3,4,5):
            for flag in (0,1):
                for present in (0,1):
                    for usb in (0,1):
                        a=emulate(ui,qemu,'settings',mode,flag,present,usb,d)
                        b=emulate(patched,qemu,'4',mode,flag,present,usb,d)
                        # Only compare meaningful parameters: mocks record
                        # all raw args, some unused registers are caller scratch.
                        for slot, used in [(0,1),(1,4),(2,2),(3,1),(4,4),(5,2)]:
                            assert a[slot*4:slot*4+used]==b[slot*4:slot*4+used], (mode,flag,present,usb,slot,a,b)
                        assert a[48:]==b[48:], (mode,flag,present,usb,a,b)
                        assert b[48]==4
                        if mode!=4:
                            assert b[16]==1 and b[17:20]==(0x6b3a24,4,0),b
                            assert b[49]&0xffffff==(0x010804 if usb else 0x010806)
                        else:
                            assert not any(b[i] for i in (0,4,8,12,16,20))
                        cases+=1
        for index in range(4):
            a=emulate(ui,qemu,str(index),0,0,0,0,d)
            b=emulate(patched,qemu,str(index),0,0,0,0,d)
            assert a==b,(index,a,b)
    print(f'{cases} Settings-vs-launcher comparisons, four untouched launcher actions, 11 localizations passed.')


def packaging_fixture():
    # Exercise the actual ZIP repacker without requiring the large device image.
    # Input fingerprint is temporarily substituted solely inside this test.
    old_hash=p.BASE_IMAGE_SHA
    with tempfile.TemporaryDirectory() as folder:
        folder=Path(folder)
        base=b'fixture base image'
        new=b'fixture new image'
        p.BASE_IMAGE_SHA=p.sha(base)
        img=folder/p.NEW_MAIN
        img.write_bytes(new)
        kit=folder/'old.zip'
        output=folder/'new.zip'
        source=BytesIO()
        with ZipFile(source,'w') as z:
            z.writestr('old.py','original source')
        try:
            with ZipFile(kit,'w') as z:
                for name in ['app.json','disc-custom-firmware-installer','icon.png','recovery-rootfs.squashfs']:
                    z.writestr(p.APP_DIR+name,name.encode())
                z.writestr(p.APP_DIR+p.OLD_MAIN,base)
                z.writestr(p.APP_DIR+p.OLD_MAIN+'.sha256',p.BASE_IMAGE_SHA+'  '+p.OLD_MAIN+'\n')
                guide=(p.ROOT/'MONOFIX2-INSTALL.txt').read_text().replace(old_hash,p.BASE_IMAGE_SHA)
                z.writestr('START-HERE.txt',guide)
                z.writestr(p.SOURCE_ZIP,source.getvalue())
                z.writestr(p.REF_DIR+'SHA256SUMS.txt','old manifest')
                z.writestr(p.REF_DIR+'ORIGINS.txt','original origins')
            p.pack_kit(kit,img,output)
            with ZipFile(output) as z:
                assert z.read(p.APP_DIR+p.NEW_MAIN)==new
                assert p.APP_DIR+p.OLD_MAIN not in z.namelist()
                assert p.sha(new).encode() in z.read('START-HERE.txt')
                manifest=z.read(p.REF_DIR+'SHA256SUMS.txt').decode().splitlines()
                assert len(manifest)==6
                for line in manifest:
                    checksum,name=line.split('  ',1)
                    assert checksum==p.sha(z.read(name))
                with ZipFile(BytesIO(z.read(p.SOURCE_ZIP))) as src:
                    assert src.read('old.py')==b'original source'
                    assert src.read('storage_menu.py')==(p.ROOT/'storage_menu.py').read_bytes()
            assert output.with_suffix('.zip.sha256').read_text().split()[0]==p.wifi_off.file_hash(output)
        finally:
            p.BASE_IMAGE_SHA=old_hash
    print('Installer repacking fixture passed; original installer and recovery preserved.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--qemu',default=shutil.which('qemu-mipsel') or shutil.which('qemu-mipsel-static'))
    parser.add_argument('--image',type=Path,help='Exact MonoFix2 squashfs')
    parser.add_argument('--stock-dir',type=Path,help='Folder containing mq_ui.stock, app.stock.json, audio_setting.stock.json, streaming.stock.png')
    args=parser.parse_args()
    if not args.qemu or (not args.image and not args.stock_dir):
        parser.error('Supply QEMU and either --image or --stock-dir')
    if args.image:
        assert p.wifi_off.file_hash(args.image)==p.BASE_IMAGE_SHA
        with tempfile.TemporaryDirectory() as folder:
            files=p.wifi_off.read_fs(args.image,Path(folder)/'files.pseudo')
            values=[files[name][1] for name in (p.UI,p.APP_JSON,p.AUDIO_JSON,p.ICON)]
    else:
        values=[(args.stock_dir/name).read_bytes() for name in
                ('mq_ui.stock','app.stock.json','audio_setting.stock.json','streaming.stock.png')]
        values[0]=english_ui.translate(hide_wifi.remove_wifi(values[0]))
    validate(*values,args.qemu)
    packaging_fixture()
