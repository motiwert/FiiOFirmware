"""Run the new English UI code in a MIPS emulator, without DISC hardware."""
import hashlib
import json
import re
import struct
import subprocess
import sys
import unittest

from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_MIPS32, UC_MODE_LITTLE_ENDIAN
from unicorn.mips_const import UC_MIPS_REG_S5 as S5
import english_ui as ui
import test_menu as menu
from test_menu import A0, A1, A2, A3, SP, RA, PC, S1, STACK, EXIT


def contents(name):
    return subprocess.check_output(['unsquashfs', '-processors', '2', '-cat', IMAGE, name])


class EnglishTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = contents(ui.UI)
        if hashlib.sha256(cls.data).hexdigest() not in (menu.ENGLISH, menu.STORAGE):
            raise ValueError('Expected V2.73 English build')
        cls.rows = ui.translations()

    def setUp(self):
        self.c = c = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 | UC_MODE_LITTLE_ENDIAN)
        c.mem_map(0x400000, 0x600000)
        ph = ui.word(self.data, 28)
        stride, count = struct.unpack_from('<HH', self.data, 42)
        for p in range(ph, ph+stride*count, stride):
            kind, off, va, _, filesz, memsz, flags, align = struct.unpack_from('<8I', self.data, p)
            if kind == 1:
                self.assertEqual(off % align, va % align)
                self.assertLessEqual(filesz, memsz)
                self.assertLessEqual(off+filesz, len(self.data))
                c.mem_write(va, self.data[off:off+filesz])
                if va == ui.BASE:
                    self.assertEqual(flags, 5)
                    self.assertLessEqual(va+memsz, ui.RW)
                else:
                    self.assertEqual((va, flags, memsz), (ui.RW, 6, 0xb1ef4))
        c.reg_write(RA, EXIT)
        c.reg_write(SP, STACK)

    def run_to(self, start, end):
        self.c.emu_start(start, end, count=100)
        self.assertEqual(self.c.reg_read(PC), end)

    def select(self, lang):
        self.c.mem_write(ui.LANG, struct.pack('<I', lang))

    def string(self, addr):
        return bytes(self.c.mem_read(addr, 160)).split(b'\0')[0].decode()

    def display(self, addr, entry=ui.PLAIN):
        c = self.c
        c.reg_write(SP, STACK)
        c.reg_write(RA, EXIT)
        c.reg_write(A0, 0x960000)
        c.reg_write(A1, addr)
        c.reg_write(A2, 23)
        c.reg_write(A3, 19)
        c.reg_write(S1, 0x987654)
        self.run_to(entry, entry+8)
        frame = 40 if entry == ui.PLAIN else 48
        self.assertEqual(c.reg_read(SP), STACK-frame)
        self.assertEqual([c.reg_read(r) for r in (A0,A2,A3,RA,S1)],
                         [0x960000,23,19,EXIT,0x987654])
        self.assertEqual(self.c.mem_read(STACK-(8 if frame == 40 else 4),4),
                         struct.pack('<I', 0x987654 if frame == 40 else EXIT))
        return c.reg_read(A1)

    def test_language_switch(self):
        # Use the player's actual language setter up to the first menu reload.
        for key, name in [(0,'zh'), (1,'tw'), (2,'en'), (3,'ja'), (4,'krd'),
                          (5,'sp'), (6,'it'), (7,'ge'), (8,'fr'), (9,'ru'), (2,'en')]:
            self.c.reg_write(A0, key)
            self.c.reg_write(SP, STACK)
            self.run_to(0x47d7f0, 0x431d60)
            active = ui.word(self.c.mem_read(ui.LANG,4), 0)
            self.assertEqual(self.string(active), name)
            title = self.display(0x6afa64)
            self.assertEqual(self.string(title), 'Nothing playing' if name=='en' else '音乐乐无限')

    def test_dictionary_and_formats(self):
        self.assertEqual(len(self.rows), 266)
        self.assertEqual(len({addr for addr, _, _ in self.rows}), len(self.rows))
        for lang in (ui.EN, 0x6af004, 0x6af008, 0x6a3c74, 0, 0x999999):
            self.select(lang)
            for addr, source, english in self.rows:
                self.assertEqual(self.string(addr), source)
                self.assertEqual(re.findall(r'%[%d]', source), re.findall(r'%[%d]', english))
                for entry in ([ui.PLAIN, ui.FORMAT] if '%' in source else [ui.PLAIN]):
                    ptr = self.display(addr, entry)
                    if lang == ui.EN:
                        self.assertEqual(self.string(ptr), english)
                    else:
                        self.assertEqual(ptr, addr)

    def test_user_text_and_bounds(self):
        self.select(ui.EN)
        # Real metadata is a buffer, even when the bytes match the placeholder.
        self.c.mem_write(0x920000, '音乐乐无限'.encode()+b'\0')
        self.c.mem_write(0x920200, '未知'.encode()+b'\0')
        for arg in [0, 4, 0x400000, ui.FIRST-4, ui.FIRST, 0x6afa65, 0x6afa74,
                    ui.LIMIT, ui.LIMIT+4, 0x800000, 0x920000, 0x920200,
                    0x7ff01234, 0xfffffffc, 0xffffffff]:
            self.assertEqual(self.display(arg), arg)
        self.assertEqual(self.string(0x920000), '音乐乐无限')
        self.assertEqual(self.string(0x6afa74), 'FIIO')

    def test_player_and_panel(self):
        self.select(ui.EN)
        # Start at the actual title loads in the playback layouts and quick panel.
        for pc in (0x43a66c, 0x43f5d4, 0x47e86c, 0x480e58, 0x48610c, 0x490d6c):
            self.c.reg_write(SP, STACK)
            self.run_to(pc, ui.PLAIN+8)
            self.assertEqual(self.string(self.c.reg_read(A1)), 'Nothing playing')
        self.run_to(0x43a704, ui.PLAIN+8)
        self.assertEqual(self.string(self.c.reg_read(A1)), 'FIIO')

    def test_factory_labels_and_actions(self):
        self.select(ui.EN)
        self.run_to(0x4699bc, 0x476db4)
        self.assertEqual(self.string(self.display(self.c.reg_read(A1))), 'Factory tests')
        expected = ['Screen test', 'Touch test 1', 'Touch test 2', 'Max volume',
                    'Quick sleep', 'Wi-Fi signal', 'Serial number', 'Screen comparison',
                    'Copy logs', 'Crosshair', 'TP version', 'Lock screen theme', 'Enable ADB']
        for i, title in enumerate(expected):
            self.c.reg_write(SP, STACK)
            self.run_to(0x4699e0 + i*0x24, 0x496e7c)
            self.assertEqual(self.c.reg_read(A2), i)
            self.assertEqual(self.string(self.display(self.c.reg_read(A1))), title)

    def test_fallback_copies(self):
        for target, sites in ui.COPY_CALLS.items():
            for pc in sites:
                for lang in (ui.EN, 0x6af004):
                    self.select(lang)
                    # Run the actual call and its delay slot. Some sites finalize
                    # the literal address there and others already have it in a0.
                    delay = ui.word(self.data, pc + 4 - ui.BASE)
                    preloaded = {0x441e44:0x6b0188, 0x456574:0x6b0188,
                                 0x493778:0x6b5a8c, 0x47da00:0x6b41e8}
                    for reg in (S1, S5):
                        self.c.reg_write(reg, 0x6b0000)
                    self.c.reg_write(A0, preloaded.get(pc, 0x6b0000))
                    literal = preloaded.get(pc, 0x6b0000 + struct.unpack(
                        '<h', struct.pack('<H', delay & 0xffff))[0])
                    self.run_to(pc, target)
                    self.assertEqual(self.c.reg_read(RA), pc+8)
                    ptr = self.c.reg_read(A0)
                    expected = {a: (en if lang == ui.EN else src) for a,src,en in self.rows}
                    self.assertEqual(self.string(ptr), expected[literal])

    def test_english_files(self):
        folder = 'usr/project/config/ui/set_menu/'
        paths = subprocess.check_output(['unsquashfs', '-processors','2','-ls', IMAGE,
                                         folder.rstrip('/')], text=True)
        checked = 0
        for path in paths.splitlines():
            if not path.endswith('.json'):
                continue
            name = path.split('/', 1)[1]
            item = json.loads(contents(name))
            en = item.get('label', {}).get('en')
            if en:
                self.assertNotRegex(json.dumps(en, ensure_ascii=False), '[\u3400-\u9fff]')
                checked += 1
        self.assertEqual(checked, 12)
        settings = json.loads(contents(ui.SETTINGS))['label']
        self.assertEqual(settings['en']['obj_items'][12], 'Language')
        self.assertEqual(settings['zh']['obj_items'][12], 'Language/语言')
        self.assertEqual(settings['tw']['obj_items'][12], 'Language/語言')


if __name__ == '__main__':
    IMAGE = sys.argv.pop(1)
    unittest.main(verbosity=2)
