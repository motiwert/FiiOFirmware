"""English-only display fixes for the exact DISC V2.73 NoWiFiMenu image."""
import hashlib
import json
from pathlib import Path
import re
import struct

MENU_HASH = '398d061b7098a5beb30b55bcd7bbd31987d3a34bef5a0bb811c51283f38cc249'
SETTINGS_HASH = '855303dd67dbf4c3a81bae3ff6bb3b0b32eb174007485437fd46d8393e783d90'
SETTINGS = 'usr/project/config/ui/set_menu/system_setting.json'
UI = 'usr/bin/mq_ui'
BASE, RX_END, RW, SHIFT = 0x400000, 0x83e650, 0x84f000, 0x10000
FIRST, LIMIT, DELTA = 0x6aef00, 0x6b7d10, 0x190000
LANG, EN = 0x84f6d0, 0x6b2590  # Getter 47d7e4 and English selection 47d918
PLAIN, FORMAT = 0x5430fc, 0x543208
# UI sites that make a copy BEFORE drawing, losing the original address.
# Restrict these to the fallback literals, never translate by matching text.
COPY_CALLS = {
    0x83d870: (0x441e44, 0x441e8c, 0x44289c, 0x442938, 0x4429b4,
               0x456574, 0x4565bc, 0x456b04, 0x49349c, 0x493778, 0x493898),
    0x43cd90: (0x43bb3c, 0x440934, 0x47f448),
    0x43cdd0: (0x43bc84,),
    0x43ce10: (0x43bc70,),
    0x425b78: (0x47d99c, 0x47d9b0, 0x47d9c4, 0x47d9d8, 0x47d9ec, 0x47da00),
}


def translations():
    data = Path(__file__).with_name('english_labels.json').read_text('utf-8')
    return [(int(p, 16), src, dst) for p, src, dst in json.loads(data)]


def settings(data):
    if hashlib.sha256(data).hexdigest() != SETTINGS_HASH:
        raise ValueError('Expected original V2.73 system settings')
    before = json.loads(data)
    before['label']['en']['obj_items'][12] = 'Language'
    i = data.index('"Language/语言"'.encode(), data.index(b'"en"'))
    result = data[:i] + data[i:].replace('"Language/语言"'.encode(), b'"Language"', 1)
    if json.loads(result) != before:
        raise ValueError('Unexpected language edit')
    return result


def word(data, pos):
    return struct.unpack_from('<I', data, pos)[0]


def put(data, pos, value):
    struct.pack_into('<I', data, pos, value)


def jump(addr, link=False):
    if addr % 4 or not BASE <= addr < RW:
        raise ValueError('Invalid jump target')
    return (0x0c000000 if link else 0x08000000) | (addr >> 2)


def lookup(arg):
    """MIPS32r2 o32 leaf sequence. Only t0/t1 and the text argument change.
    Skip non-literal, unaligned, non-English and unmapped pointers. Never
    dereference the incoming pointer. All branches target the original code.
    """
    if arg not in (4, 5):
        raise ValueError('Expected a0 or a1')
    return [
        0x3c08006b,                       # lui t0,0x6b
        0x25080000 | (FIRST & 0xffff),    # addiu t0,t0,-4352
        0x00084823 | arg << 21,           # subu t1,arg,t0
        0x34080000 | (LIMIT - FIRST),     # ori t0,zero,range (unsigned 16-bit)
        0x0128402b,                       # sltu t0,t1,t0
        0x1100000c,                       # beqz t0,done
        0x31280003,                       # andi t0,t1,3
        0x1500000a,                       # bnez t0,done
        0x3c080085,                       # lui t0,0x85
        0x8d080000 | (LANG & 0xffff),     # lw t0,-2352(t0)
        0x3c09006b,                       # lui t1,0x6b
        0x25290000 | (EN & 0xffff),       # addiu t1,t1,0x2590
        0x15090005,                       # bne t0,t1,done
        0x3c080000 | (DELTA >> 16),       # lui t0,0x19
        0x01004021 | arg << 16,           # addu t0,t0,arg
        0x8d090000,                       # lw t1,0(t0)
        0,                                # nop
        0x0129000b | arg << 11,           # movn arg,t1,t1
    ]


def extend_rx(ui, end):
    """Use the existing virtual gap between the two ELF load segments.

    Insert one 64 KiB alignment unit in the file. Original virtual addresses,
    entry point, load permissions, data and BSS layout stay unchanged.
    """
    ph, sh = word(ui, 28), word(ui, 32)
    phsize, phnum, shsize, shnum = struct.unpack_from('<4H', ui, 42)
    headers = range(ph, ph + phsize * phnum, phsize)
    rx, rw = [p for p in headers if word(ui, p) == 1]
    cut = word(ui, rw + 4)
    if (word(ui, rx + 8) != BASE or word(ui, rx + 16) != RX_END - BASE
            or word(ui, rw + 8) != RW or cut + SHIFT != RW - BASE
            or not RX_END < end <= RW or any(ui[RX_END - BASE:cut])):
        raise ValueError('Unexpected load layout')
    result = bytearray(ui[:cut] + bytes(SHIFT) + ui[cut:])
    put(result, 32, sh + SHIFT)
    for p in headers:
        offset = word(ui, p + 4)
        if offset >= cut:
            put(result, p + 4, offset + SHIFT)
    for p in range(sh, sh + shsize * shnum, shsize):
        offset = word(ui, p + 16)
        if offset >= cut:
            put(result, p + SHIFT + 16, offset + SHIFT)
    for field in (16, 20):
        put(result, rx + field, end - BASE)
    return result


def translate(ui):
    if hashlib.sha256(ui).hexdigest() != MENU_HASH:
        raise ValueError('Expected the V2.73 NoWiFiMenu UI')
    table = bytearray(LIMIT - FIRST)
    pool = bytearray()
    strings = {}
    for addr, source, target in translations():
        if (not FIRST <= addr < LIMIT or addr % 4 or word(table, addr-FIRST)
                or not ui.startswith(source.encode() + b'\0', addr-BASE)
                or not target or not target.isascii() or '\0' in target
                or re.findall(r'%[%diusf]', source) != re.findall(r'%[%diusf]', target)):
            raise ValueError(f'Invalid translation for {addr:x}')
        if target not in strings:
            strings[target] = LIMIT + DELTA + len(pool)
            pool.extend(target.encode('ascii') + b'\0')
            pool.extend(bytes(-len(pool) % 4))
        put(table, addr - FIRST, strings[target])
    end = LIMIT + DELTA + len(pool)
    result = extend_rx(ui, end)
    result[FIRST + DELTA - BASE:end - BASE] = table + pool

    cursor = RX_END
    def emit(instructions):
        nonlocal cursor
        start = cursor
        cursor += 4 * len(instructions)
        if cursor > FIRST + DELTA:
            raise ValueError('UI code exceeds available space')
        struct.pack_into(f'<{len(instructions)}I', result, start - BASE, *instructions)
        return start

    # Replay each original function prologue exactly once. No frame of our own.
    for entry, prologue in [(PLAIN, (0x27bdffd8, 0xafb10020)),
                            (FORMAT, (0x27bdffd0, 0xafbf002c))]:
        if struct.unpack_from('<II', ui, entry-BASE) != prologue:
            raise ValueError('Unexpected label prologue')
        start = emit(lookup(5) + [prologue[0], jump(entry+8), prologue[1]])
        struct.pack_into('<II', result, entry-BASE, jump(start), 0)
    for target, callers in COPY_CALLS.items():
        start = emit(lookup(4) + [jump(target), 0])
        for pc in callers:
            if word(ui, pc-BASE) != jump(target, True):
                raise ValueError(f'Unexpected UI call at {pc:x}')
            put(result, pc-BASE, jump(start, True))
    return bytes(result)
