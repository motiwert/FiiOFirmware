"""Exercise the DISC V2.73 menu code with LVGL calls recorded instead of drawn."""
import hashlib
import json
import struct
import subprocess
import sys
import unittest

from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_LITTLE_ENDIAN, UC_MODE_MIPS32, UC_HOOK_CODE
from unicorn.mips_const import (
    UC_MIPS_REG_A0 as A0, UC_MIPS_REG_A1 as A1, UC_MIPS_REG_A2 as A2,
    UC_MIPS_REG_A3 as A3, UC_MIPS_REG_PC as PC, UC_MIPS_REG_SP as SP,
    UC_MIPS_REG_RA as RA, UC_MIPS_REG_V0 as V0, UC_MIPS_REG_S1 as S1,
)
import hide_wifi

EXIT = 0x9ff000
STACK = 0x9fe000
EXPECTED = '398d061b7098a5beb30b55bcd7bbd31987d3a34bef5a0bb811c51283f38cc249'
ENGLISH = '32079caa9899550e1e9ed7e86d03078f40a5b6bad451311de537c2223886f573'
STORAGE = 'd9f4fa7af084e510fb2681b9d86e31d1eefd22f0a13bf65275f887798dbcd7f9'
TEXT = 0x920000
ROWS = [0, 1, 3, 4, 5, 6, 7]


def contents(path):
    return subprocess.check_output(['unsquashfs', '-processors', '2', '-cat', IMAGE, path])


class MenuTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ui = contents('usr/bin/mq_ui')
        if hashlib.sha256(cls.ui).hexdigest() not in (EXPECTED, ENGLISH, STORAGE):
            raise ValueError('Test expects the V2.73 no-Wi-Fi-menu build')
        cls.labels = json.loads(contents('usr/project/config/ui/set_menu/system.json'))['label']

    def setUp(self):
        self.cpu = c = Uc(UC_ARCH_MIPS, UC_MODE_LITTLE_ENDIAN | UC_MODE_MIPS32)
        c.mem_map(0x400000, 0x600000)
        ph = struct.unpack_from('<I', self.ui, 28)[0]
        size, count = struct.unpack_from('<HH', self.ui, 42)
        for offset in range(ph, ph + size * count, size):
            kind, pos, va, _, length = struct.unpack_from('<5I', self.ui, offset)
            if kind == 1:
                c.mem_write(va, self.ui[pos:pos+length])
        c.hook_add(UC_HOOK_CODE, self.trace)
        self.rows = []
        self.quick = []
        self.routes = []
        self.refresh = {}
        self.fallback = False
        self.write(0x900000-8704, 0x930000)  # quick panel
        self.write(TEXT+8, TEXT+0x80)
        for i in range(7):
            self.write(TEXT+0x80+4*i, TEXT+256*(i+1))

    def write(self, addr, value):
        self.cpu.mem_write(addr, struct.pack('<I', value))

    def word(self, addr):
        return int.from_bytes(self.cpu.mem_read(addr, 4), 'little')

    def string(self, addr):
        return bytes(self.cpu.mem_read(addr, 160)).split(b'\0')[0].decode()

    def trace(self, c, pc, size, user):
        if (0x476f5c <= pc < 0x4777b8 or 0x476940 <= pc < 0x476a2c or
                0x490960 <= pc < 0x490aa0 or 0x491a38 <= pc < 0x491ab0):
            return
        a, b, d, e, sp = (c.reg_read(r) for r in (A0, A1, A2, A3, SP))
        result = 0
        if pc == 0x431d60:  # menu JSON loader
            result = 0 if self.fallback else TEXT
        elif pc == 0x48bb00:
            result = 0x9000
        elif pc == 0x496d80:
            result = 0x9100
        elif pc == 0x45e54c:
            result = TEXT + 2048
        elif pc == 0x496e7c:  # construct row, keep its actual callback ID and image
            self.assertEqual((a, e), (0x9100, 0x476940))
            img = self.string(self.word(self.word(sp+16)+8))
            self.rows.append((d, self.string(b), img.split('/')[-1]))
        elif pc == 0x50a320:  # get child by visible position
            if a == 0x9100:
                self.assertLess(b, len(self.rows))
                result = 0x9400 + b
            elif 0x9400 <= a < 0x9400 + len(self.rows):
                result = 0x9500 + a - 0x9400 if b else 0x9600 + a - 0x9400
            elif (a, b) == (0x9000, 0):
                result = 0x9700
            elif (a, b) == (0x9700, 0):
                result = 0x9800
            else:
                self.fail(f'Unexpected child {a:x} / {b}')
        elif pc == 0x5430fc:
            self.refresh[a] = self.string(b)
        elif pc == 0x4f541c:
            result = self.action
        elif pc in (0x475258, 0x4613b8, 0x49eec8):
            self.routes.append((pc, a if pc == 0x49eec8 else None))
        elif pc == 0x48f4bc:
            self.assertEqual(a, 0x930000)
            key = self.word(sp+16)
            self.quick.append((key, b, d, self.string(e).split('/')[-1]))
            result = 0x9900 + key
        elif pc not in (0x4975a4, 0x47d7e4, 0x476db4, 0x432230, 0x486af0,
                         0x498064, 0x4900b0) and not 0x4f0000 <= pc < 0x540000:
            self.fail(f'Unexpected instruction at {pc:x}')
        c.reg_write(V0, result)
        c.reg_write(PC, c.reg_read(RA))

    def run_code(self, start, end=EXIT):
        c = self.cpu
        c.reg_write(SP, STACK)
        c.reg_write(RA, EXIT)
        c.emu_start(start, end, count=3000)
        self.assertEqual(c.reg_read(PC), end)
        self.assertEqual(c.reg_read(SP), STACK)

    def language(self, lang):
        words = self.labels[lang]['obj_items'] + ['Apps']
        for i, text in enumerate(words):
            self.cpu.mem_write(TEXT+256*(i+1), text.encode()+b'\0')
        return [words[i] for i in ROWS]

    def test_settings_and_actions(self):
        words = self.language('en')
        self.run_code(0x476f5c)
        self.assertEqual([r[0] for r in self.rows], ROWS)
        self.assertEqual([r[1] for r in self.rows], words)
        self.assertEqual(self.rows[2][2], 'BluethooleSet.png')
        self.assertNotIn('wifiSet.png', [r[2] for r in self.rows])
        self.assertEqual(self.word(0x900000-12944), 0x9506)
        for self.action, _, _ in self.rows:
            self.run_code(0x476940)
        self.assertEqual(self.routes, [(0x475258,None), (0x49eec8,15), (0x4613b8,None),
                                      (0x49eec8,17), (0x49eec8,16), (0x49eec8,19), (0x49eec8,57)])

    def test_fallback(self):
        self.language('en')
        self.fallback = True
        self.run_code(0x476f5c)
        self.assertEqual([r[0] for r in self.rows], ROWS)
        self.assertEqual(self.rows[2][1], '蓝牙')
        self.assertNotIn('wifiSet.png', [r[2] for r in self.rows])

    def test_language_changes(self):
        self.assertEqual(len(self.labels), 11)
        for lang in self.labels:
            with self.subTest(lang=lang):
                words = self.language(lang)
                self.rows.clear()
                self.run_code(0x476f5c)
                self.assertEqual([r[1] for r in self.rows], words)
                self.refresh.clear()
                self.run_code(0x47760c)
                self.assertEqual([self.refresh[0x9500+i] for i in range(7)], words)

    def test_quick_buttons_and_updates(self):
        self.cpu.reg_write(S1, 0x900000)
        self.run_code(0x490960, 0x490aa0)
        self.assertEqual([r[0] for r in self.quick], list(range(1,9)))
        self.assertEqual(self.quick[:2], [(1,98,0,'lanya_n.png'),(2,198,0,'home_n.png')])
        self.assertEqual([(x,y) for _,x,y,_ in self.quick[2:]],
                         [(x,y) for y in [84,168] for x in [49,148,247]])
        self.assertEqual(self.word(0x900000-8636), 0x9901)
        self.assertEqual(self.word(0x900000-8632), 0)
        for value in (0, 1):
            self.cpu.reg_write(A0, value)
            self.run_code(0x491a38)

    def test_reject_other_build(self):
        with self.assertRaises(ValueError):
            hide_wifi.remove_wifi(self.ui)


if __name__ == '__main__':
    IMAGE = sys.argv.pop(1)
    unittest.main(verbosity=2)
