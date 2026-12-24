"""Build the V2.73 MonoFix variant from the known English MainOS image."""
import argparse
import hashlib
import os
from pathlib import Path
import struct
import tempfile

import wifi_off

BASE = '5a80bd7c9b5ed32438ea6584395cdcdd2e2d28924eb96d5e0caa981948462eb5'
DECODER = 'usr/lib/libfiio_decoder.so'
BEFORE = '2607e7936712c7e6e88aa181ede2e327b02da0f813b1899d3a98e1e4ba0c4d0e'
AFTER = '4bd0eeb958f84cee55d5a8b21007db9591f7821f3034cde31844fb09622aa7cf'

def fix_decoder(original):
    if hashlib.sha256(original).hexdigest() != BEFORE:
        raise ValueError('Expected original V2.73 decoder')
    data = bytearray(original)
    # AudioCodecOpen. The handle is in s8. Match a 1-channel stream at
    # <= 32000 Hz. For valid streams the channel count is always positive.
    # The flag at sp+216 and target at sp+220 belong to the existing mode
    # parser. Rejoin its normal target selection instead of hardcoding 48 kHz.
    struct.pack_into('<7I', data, 0x4cec,
        0x8fc20060,  # lw v0,96(s8)     AVCodecContext
        0x8c43015c,  # lw v1,348(v0)    channels
        0x8fc2006c,  # lw v0,108(s8)    input rate
        0x2c427d01,  # sltiu v0,v0,32001
        0x144301e2,  # bne v0,v1,5488   use native rate
        0x8fa200d8,  # lw v0,216(sp)    resample request flag
        0x100001df)  # b 5484           choose existing target or native
    # Delay slot 4d08 calculates s6 from s2 and s0. It is repeated on
    # reentry at 4d08. Neither 5484 path consumes the previous s6.
    # Preserve the original native path for a nonzero high channel mask.
    struct.pack_into('<I', data, 0x544c, 0x16c0000e)  # bnez s6,5488

    # AudioCodecRead. s7 already addresses the active handle. If the
    # resampler has expanded a frame beyond the caller's buffer, let the
    # next read drain its pending samples before prefetch can latch EOF.
    # Keep the packet byte count separate from the conditional branch.
    struct.pack_into('<17I', data, 0x58f8,
        0x8ee9007c,  # lw t1,124(s7)    pending output
        0x8ee6006c,  # lw a2,108(s7)    input rate
        0x3c078000,  # lui a3,0x8000
        0x8ee200a0,  # lw v0,160(s7)    output rate
        0x00c2102b,  # sltu v0,a2,v0
        0x0002480a,  # movz t1,zero,v0  gate only on upsampling
        0x02e08825,  # move s1,s7
        0x8e23002c,  # lw v1,44(s1)
        0x8e240028,  # lw a0,40(s1)
        0xae200020,  # sw zero,32(s1)
        0x007e1823,  # subu v1,v1,s8
        0x009e1021,  # addu v0,a0,s8
        0xae23002c,  # sw v1,44(s1)
        0x00691825,  # or v1,v1,t1
        0xae220028,  # sw v0,40(s1)
        0xae270024,  # sw a3,36(s1)
        0xae200018)  # sw zero,24(s1)
    if len(data) != len(original) or hashlib.sha256(data).hexdigest() != AFTER:
        raise RuntimeError('Unexpected decoder output')
    return bytes(data)

def build(source, output):
    if wifi_off.file_hash(source) != BASE:
        raise ValueError('Expected V2.73 English MainOS. See MONOFIX-BUILD.md.')
    if os.path.lexists(output):
        raise FileExistsError(output)
    with tempfile.TemporaryDirectory(dir=output.parent) as folder:
        work = Path(folder)
        pseudo = work / 'files.pseudo'
        files = wifi_off.read_fs(source, pseudo)
        pseudo.unlink()
        meta, old = files[DECODER]
        files[DECODER] = (meta, fix_decoder(old))
        image = work / 'test.squashfs'
        with source.open('rb') as f:
            timestamp = struct.unpack_from('<I', f.read(12), 8)[0]
        wifi_off.write_fs(files, pseudo, image, timestamp)
        pseudo.unlink()
        if image.stat().st_size > 81620992:
            raise ValueError('Larger than stock MainOS')
        if wifi_off.read_fs(image, pseudo) != files:
            raise ValueError('MainOS readback failed')
        print('Verified',len(files),'entries, only',DECODER,'changed from English.')
        print(wifi_off.file_hash(image),image.stat().st_size)
        os.link(image, output)

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('english', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    build(args.english, args.output)
