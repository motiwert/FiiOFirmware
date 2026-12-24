"""DISC V2.73. Match the local player's PCM channel count to the decoded buffers."""
from hashlib import sha256
from pathlib import Path
import struct
from mono_fix import fix_decoder, DECODER, BASE
import wifi_off
import tempfile
import os

PLAYER = 'usr/bin/mq_player'
PLAYER_IN = '6683770849bcdc177d650ad2ddc792890f2ad6c7648af01e9f07d7296991fb68'
PLAYER_OUT = '5b365c2f525f1fbfaf15a548c1e0f5562d0d009c4d480c276c161f46c0ef1405'
# Entries in the two local track-open routines. The original load following
# each jump remains in its delay slot. Return to the next instruction.
SITES = [(0x4579e0,6,0x8e060044,0x8e040060), (0x4581f8,8,0x8e080044,0x8ca70008)]

def player_patch(source):
    if sha256(source).hexdigest()!=PLAYER_IN:
        raise ValueError('Expected the V2.73 Wi-Fi-off player')
    data=bytearray(source)
    ph=struct.unpack_from('<I',data,28)[0]
    stride,count=struct.unpack_from('<HH',data,42)
    loads=[p for p in range(ph,ph+stride*count,stride) if struct.unpack_from('<I',data,p)[0]==1]
    rx,rw=loads
    off,base,_,end,mem,flags=struct.unpack_from('<6I',data,rx+4)
    limit=struct.unpack_from('<I',data,rw+4)[0]
    if (off,base,end,mem,flags,limit)!=(0,0x400000,0x473af0,0x473af0,5,0x474000):
        raise ValueError('Unexpected executable segments')
    def jump(pc):return 0x08000000|(pc>>2)
    for where,dest,orig,slot in SITES:
        if struct.unpack_from('<II',data,where-base)!=(orig,slot):
            raise ValueError('Unexpected handoff instructions')
        # The song object stays untouched. Only set a2 or t0 for the local
        # playback stream. t5, t6, t7, t8 are temporary, dead after the call.
        code=[
            orig,            # lw dest,68(s0)  original channel count
            0x8e0d003c,      # lw t5,60(s0)    source sample rate
            0x8e0e0024,      # lw t6,36(s0)    DSD flag
            0x25afFFFF,      # addiu t7,t5,-1
            0x2def7d00,      # sltiu t7,t7,32000   1..32000
            0x39ef0001,      # xori t7,t7,1
            0x01cf7025,      # or t6,t6,t7      nonzero means bypass
            0x240fffff|(dest<<21), # addiu t7,dest,-1
            0x01cf7025,      # or t6,t6,t7      require mono
            0x8e0f0040,      # lw t7,64(s0)     PCM width
            0x39ef0020,      # xori t7,t7,32
            0x01cf7025,      # or t6,t6,t7
            0x27b80128 if dest==6 else 0x00a0c025, # sp+296 or a1 points at params
            0x8f0f0000,      # lw t7,0(t8)      decoder mode
            0x39ef0002,      # xori t7,t7,2     RESAMPLE_FFMPEG
            0x01cf7025,      # or t6,t6,t7
            0x8f0f0004,      # lw t7,4(t8)      explicit request
            0x39ef0001,      # xori t7,t7,1
            0x01cf7025,      # or t6,t6,t7
            0x8f0f0008,      # lw t7,8(t8)      output sample rate
            0x01af782b,      # sltu t7,t5,t7    require target > source
            0x39ef0001,      # xori t7,t7,1
            0x01cf7025,      # or t6,t6,t7
            0x240f0002,      # li t7,2
            jump(where+8),
            0x01ee000a|(dest<<11) # movz dest,t7,t6
        ]
        patch=struct.pack('<%dI'%len(code),*code)
        if end+len(patch)>limit or any(data[end:end+len(patch)]):
            raise ValueError('Unexpected mapping or occupied padding')
        struct.pack_into('<I',data,where-base,jump(base+end))
        data[end:end+len(patch)]=patch
        end+=len(patch)
    # Use existing zero padding. Keep both virtual addresses, both file
    # offsets, segment permissions and the total file size unchanged.
    struct.pack_into('<II',data,rx+16,end,end)
    if len(data)!=len(source) or sha256(data).hexdigest()!=PLAYER_OUT:
        raise ValueError('Unexpected patch output')
    return bytes(data)

def build(source,output):
    if wifi_off.file_hash(source)!=BASE:
        raise ValueError('Start with the V2.73 English MainOS')
    if os.path.lexists(output): raise FileExistsError(output)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        work=Path(temp)
        pseudo=work/'files.pseudo'
        files=wifi_off.read_fs(source,pseudo)
        pseudo.unlink()
        for name,fn in [(DECODER,fix_decoder),(PLAYER,player_patch)]:
            meta,content=files[name]
            files[name]=(meta,fn(content))
        image=work/'pcm.squashfs'
        with source.open('rb') as f: stamp=struct.unpack_from('<I',f.read(12),8)[0]
        wifi_off.write_fs(files,pseudo,image,stamp)
        pseudo.unlink()
        if image.stat().st_size>81620992 or wifi_off.read_fs(image,pseudo)!=files:
            raise ValueError('Image size or readback mismatch')
        print('Verified',len(files),'entries')
        print(wifi_off.file_hash(image),image.stat().st_size)
        os.link(image,output)

if __name__=='__main__':
    import sys
    build(Path(sys.argv[1]),Path(sys.argv[2]))
