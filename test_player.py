"""Exercise the V2.73 stock player's real sample selection and track-open calls."""
import struct, sys, hashlib
from pathlib import Path
from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_MIPS32, UC_MODE_LITTLE_ENDIAN, UC_HOOK_CODE
from unicorn.mips_const import UC_MIPS_REG_A0 as A0, UC_MIPS_REG_A1 as A1, UC_MIPS_REG_A2 as A2, UC_MIPS_REG_A3 as A3, UC_MIPS_REG_SP as SP, UC_MIPS_REG_RA as RA, UC_MIPS_REG_PC as PC, UC_MIPS_REG_V0 as V0
def check(path):
    data=Path(path).read_bytes()
    from pcm_handoff import PLAYER_IN, PLAYER_OUT
    if hashlib.sha256(data).hexdigest() not in (PLAYER_IN,PLAYER_OUT):
        raise ValueError('Expected Wi-Fi-off V2.73 mq_player')
    c=Uc(UC_ARCH_MIPS,UC_MODE_LITTLE_ENDIAN | UC_MODE_MIPS32)
    c.mem_map(0x400000,0x800000)
    for p in range(52,52+11*32,32):
        kind,off,addr,_,size=struct.unpack_from('<5I',data,p)
        if kind==1:c.mem_write(addr,data[off:off+size])
    out,info,params,path,stack,stop=0xa10000,0xa20000,0xa30000,0xa40000,0xb00000,0xb10000
    def set32(a,v): c.mem_write(a,struct.pack('<I',v))
    def text(addr):return bytes(c.mem_read(addr,32)).split(b'\x00')[0] if addr else None
    def skip(cpu,address,size,opaque):
        cpu.reg_write(V0,1)
        cpu.reg_write(PC,cpu.reg_read(RA))
    for pc in [0x873810,0x872520]: # path prefix test and formatting only
        c.hook_add(UC_HOOK_CODE,skip,begin=pc,end=pc)
    set32(0x890000-20012,0xa00000)
    set32(0x890000-20024,0xa08000)
    set32(0x890000-19996,out)
    set32(out+92,0)
    set32(out+120,44100)
    set32(out+116,384000)
    c.mem_write(path,b'/tmp/sdcard/example.mp3\x00')
    for entry in [0x454378,0x454dcc]:
        for sr in (8000,11025,16000,22050,24000,32000,44100,48000,96000):
            c.mem_write(params,bytes(64))
            set32(info+60,sr)
            c.reg_write(A0,params);c.reg_write(A1,info);c.reg_write(A2,0)
            c.reg_write(RA,stop);c.reg_write(SP,stack)
            c.emu_start(entry,stop,count=2000)
            assert c.reg_read(PC)==stop and c.reg_read(V0)==0
            for openpc in (0x450d50,0x4512cc):
                c.reg_write(A0,path);c.reg_write(A1,params)
                c.reg_write(RA,stop);c.reg_write(SP,stack)
                c.emu_start(openpc,0x8714c0,count=2000)
                assert c.reg_read(PC)==0x8714c0
                assert c.reg_read(A0)==path
                mode,rate=text(c.reg_read(A1)),c.reg_read(A3)
                expected={8000:48000,11025:44100,16000:48000,22050:44100,24000:48000,32000:48000}.get(sr,0)
                print(hex(entry),hex(openpc),sr,mode,rate)
                assert rate==expected and mode==(b'RESAMPLE_FFMPEG' if expected else None)
if __name__=='__main__':check(sys.argv[1])
