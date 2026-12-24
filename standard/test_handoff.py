"""Replay DISC V2.73 local PCM configuration up through the output resampler."""
import hashlib, struct, sys
from pathlib import Path
from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_MIPS32, UC_MODE_LITTLE_ENDIAN, UC_HOOK_CODE
from unicorn.mips_const import (UC_MIPS_REG_A0 as A0, UC_MIPS_REG_A1 as A1, UC_MIPS_REG_A2 as A2,
    UC_MIPS_REG_A3 as A3, UC_MIPS_REG_SP as SP, UC_MIPS_REG_RA as RA, UC_MIPS_REG_PC as PC,
    UC_MIPS_REG_V0 as V0, UC_MIPS_REG_S0 as S0, UC_MIPS_REG_S1 as S1, UC_MIPS_REG_S2 as S2,
    UC_MIPS_REG_S3 as S3, UC_MIPS_REG_S4 as S4, UC_MIPS_REG_S6 as S6)
from pcm_handoff import PLAYER_IN, PLAYER_OUT

def run(data, route, rate, channels, direct=False, limits=(44100,384000)):
    c=Uc(UC_ARCH_MIPS,UC_MODE_MIPS32|UC_MODE_LITTLE_ENDIAN)
    c.mem_map(0x400000,0x900000)
    for p in range(52,52+11*32,32):
        kind, off, addr, _, size=struct.unpack_from('<5I',data,p)
        if kind==1: c.mem_write(addr,data[off:off+size])
    def put(a,*v):c.mem_write(a,struct.pack('<%dI'%len(v),*v))
    def read(a):return struct.unpack('<I',c.mem_read(a,4))[0]
    def string(a):return bytes(c.mem_read(a,32)).split(b'\0')[0] if a else None
    def execute(entry,stop):
        try: c.emu_start(entry,stop,count=13000)
        except Exception:
            print('Stopped at',hex(c.reg_read(PC)),'ra',hex(c.reg_read(RA)))
            raise
        assert c.reg_read(PC)==stop,hex(c.reg_read(PC))
    def skip(cpu,addr,size,user):
        ret=1 if addr==0x873810 else 0
        if addr==0x872850:
            c.mem_write(c.reg_read(A0),bytes(c.reg_read(A2)))
            ret=c.reg_read(A0)
        if addr==0x872730: assert string(c.reg_read(A0))==string(c.reg_read(A1))==b'LOCAL'
        if addr==0x8714c0:
            opened.append((string(c.reg_read(A1)),c.reg_read(A3)))
        cpu.reg_write(V0,ret)
        cpu.reg_write(PC,cpu.reg_read(RA))
    opened=[]
    # Stand in for file I/O, playback controls, threads, locks, device
    # programming and formatting. Retain the real channel/rate selection.
    for pc in (0x873810,0x872520,0x872850,0x872730,0x8714c0,0x4589fc,0x473814,0x45757c,
               0x8718f0,0x8730e0,0x49a848,0x4940c0,0x45dde8,0x4966f4,0x45874c,
               0x45d4a4,0x42802c,0x4fb9bc,0x476994,0x871fc0,0x872c90,0x873a60,0x873020,
               0xab0000,0x871db0,0x4531c0,0x4532a8,0x4559fc,0x4572f8):
        c.hook_add(UC_HOOK_CODE,skip,begin=pc,end=pc)
    track,out,info,params,path,local,cb,mode,raw=range(0xa00000,0xa90000,0x10000)
    stack=0xc00000
    put(0x890000-20012,track)
    put(0x890000-20016,mode)
    put(0x890000-20020,local)
    put(0x890000-20024,0xa90000)
    put(0x890000-19996,out)
    put(local+1056,0xaa0000,cb)
    put(cb,0xab0000,0,0,read(0x885c7c))
    put(out+92,route)
    put(0x8b5170+80,1)
    put(out+184*route+116,limits[1],limits[0])
    c.mem_write(path,b'/tmp/sdcard/file.mp3\x00')
    c.reg_write(SP,stack)
    # Use the real firmware's MediaInfo-to-song conversion, with the
    # decoder's source sample rate, channel count, bit rate and width.
    put(raw,rate,channels,32000,16,133)
    put(info,path,0,0)
    c.reg_write(S0,info);c.reg_write(S1,raw);c.reg_write(V0,1)
    execute(0x450adc,0x450b3c)
    assert read(info+60)==rate and read(info+68)==channels
    if direct:
        c.reg_write(S0,info);c.reg_write(S3,path);put(stack+296,params)
        execute(0x4581bc,0x462f64)
    else:
        c.reg_write(A0,info);c.reg_write(A1,2);c.reg_write(A2,0)
        execute(0x457878,0x462f64)
    assert read(info+68)==channels
    assert len(opened)==1
    args=[c.reg_read(i) for i in (A1,A2,A3)]
    execute(0x462f64,0x873120)
    thread=c.reg_read(A2)
    assert thread==0x466d50 and c.reg_read(A3)==track
    c.reg_write(A0,track)
    execute(thread,0x872aa0)
    pcm=[read(track+i) for i in (12,16,20,28,32)]
    return opened[0],args,pcm,bool(read(0x885ba8))

def verify(old_path, new_path):
    old=Path(old_path).read_bytes()
    new=Path(new_path).read_bytes()
    assert hashlib.sha256(old).hexdigest()==PLAYER_IN
    assert hashlib.sha256(new).hexdigest()==PLAYER_OUT
    for path in (old,new):
        assert not any(path[0x473bc0:0x474000])
    count=0
    for route,limits in [(1,(44100,384000)),(2,(44100,48000)),(2,(44100,44100)),(2,(48000,48000))]:
        for direct in (True,False):
            for rate in (8000,11025,16000,22050,24000,32000,44100,48000,96000):
                for channels in (1,2):
                    old_config=run(old,route,rate,channels,direct,limits)
                    new_config=run(new,route,rate,channels,direct,limits)
                    request,args,pcm,convert=new_config
                    assert request==old_config[0]
                    if rate<=32000 and channels==1:
                        target=request[1]
                        assert request[0]==b'RESAMPLE_FFMPEG' and target>rate
                        assert old_config[1:]==([target,32,1],[target,1,32,target,2],True)
                        assert args==[target,32,2] and pcm==[target,2,32,target,2] and not convert
                    else:
                        assert old_config==new_config
                    count+=1
    print('Passed',count,'local track setup comparisons')

if __name__=='__main__':
    verify(sys.argv[1],sys.argv[2])
