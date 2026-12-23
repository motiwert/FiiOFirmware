"""Remove the two Wi-Fi menu entries from the exact SNOWSKY DISC V2.73 UI."""
import hashlib
import struct

STOCK_UI = '4565f76f84e90f1db5fd1c23dd3f64ad949d157e080b7dc823951bbbc6a73589'
BASE = 0x400000


def branch(pc, target):
    """Unconditional MIPS32 branch. Keep the original delay slot."""
    displacement = target - (pc + 4)
    if displacement % 4 or not -32768 <= displacement // 4 <= 32767:
        raise ValueError('Branch outside the current procedure')
    return 0x10000000 | ((displacement // 4) & 0xffff)


# Each tuple is (virtual address, original little-endian word, new word).
# The stock Settings rows have action IDs 0..7. Omit 2, retaining every other
# ID and its original localization key. ID 7 (app management) becomes child 6.
SETTINGS = (
    (0x4771b0, 0x8e420008, branch(0x4771b0, 0x4771ec)),  # localized layout
    (0x4774d8, 0x8e02cd74, branch(0x4774d8, 0x477514)),  # fallback layout
    (0x47732c, 0x24050007, 0x24050006),  # style app management at child 6
    (0x4776e0, 0x24120007, 0x24120006),  # refresh six localized labels

    # On a language change the original code indexes the strings by visible
    # row. Use five words vacated above for an index correction, within .text.
    # a1 = byte offset into the label array. a0 already holds the label object.
    (0x4776f4, 0x8e230008, branch(0x4776f4, 0x4771b8)),
    (0x4771b8, 0x26276940, 0x2ca20008),  # sltiu v0,a1,8
    (0x4771bc, 0x8c450008, 0x24a80004),  # addiu t0,a1,4
    (0x4771c0, 0x27a2005c, 0x0102280a),  # movz a1,t0,v0 (skip Wi-Fi)
    (0x4771c4, 0xafa20010, branch(0x4771c4, 0x4776fc)),
    (0x4771c8, 0x3c02006b, 0x8e230008),  # lw v1,8(s1), original table load
)

# The pull-down creates its own buttons. Omit Wi-Fi (action 0) entirely
# including its press and long-press listeners. Keep Bluetooth and Home
# centered in the first row. Ignore only the obsolete button's icon updater.
QUICK = (
    (0x49097c, 0x0c123d2f, 0x00000000),
    (0x4909a4, 0xac62de48, 0x00000000),
    (0x49099c, 0x24050094, 0x24050062),  # Bluetooth x = 98
    (0x4909c0, 0x240500f7, 0x240500c6),  # Home x = 198
    (0x491a38, 0x27bdffe0, 0x03e00008),  # jr ra
    (0x491a3c, 0x3c020090, 0x00001025),  # move v0,zero
)


def remove_wifi(ui):
    if hashlib.sha256(ui).hexdigest() != STOCK_UI:
        raise ValueError('Expected original V2.73 mq_ui')
    result = bytearray(ui)
    for addr, old, new in SETTINGS + QUICK:
        if struct.unpack_from('<I', result, addr - BASE)[0] != old:
            raise ValueError(f'Unexpected UI instruction at {addr:#x}')
        struct.pack_into('<I', result, addr - BASE, new)
    return bytes(result)
