"""Run with python test_image.py PATH.squashfs. See README for prerequisites."""

from pathlib import Path
import sqlite3
import struct
import subprocess
import sys
import tempfile
import unittest

from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_MIPS32, UC_MODE_LITTLE_ENDIAN, UC_HOOK_CODE
from unicorn.mips_const import (
    UC_MIPS_REG_SP, UC_MIPS_REG_RA, UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_PC,
)

import wifi_off as mod

IMAGE = None


def contents(path):
    return subprocess.check_output(["unsquashfs", "-processors", "2", "-cat", IMAGE, path])


def run_handler(player, tag, route=6, flags=b"\1\1"):
    """Exercise only the dispatch stub and selected handler, with external calls mocked."""
    addr = player.index(tag + b"\0") + 0x400000
    entry = player.index(struct.pack("<I", addr), 0x4749c0, 0x47b170)
    target = struct.unpack_from("<I", player, entry + 4)[0]
    cpu = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 | UC_MODE_LITTLE_ENDIAN)
    cpu.mem_map(0x400000, 0x600000)
    cpu.mem_write(0x400000, player[:0x474000])
    cpu.mem_write(0x884000, player[0x474000:0x47b1bc])
    cpu.mem_write(0x887935, flags)  # Wi-Fi, Bluetooth
    cpu.mem_write(0x88790e, bytes([route]))
    cpu.reg_write(UC_MIPS_REG_A0, 0x9f0000)  # zero-filled command with value 0
    cpu.reg_write(UC_MIPS_REG_SP, 0x9fff00)
    cpu.reg_write(UC_MIPS_REG_RA, 0x9ff000)
    calls = []
    externals = {0x4ff0bc, 0x4eefa8, 0x442e30, 0x412144, 0x52a8f8, 0x52ac54, 0x52837c, 0x4120b8}

    def monitor(machine, pc, size, context):
        if pc in externals:
            calls.append((pc, machine.reg_read(UC_MIPS_REG_A0), machine.reg_read(UC_MIPS_REG_A1)))
            machine.reg_write(UC_MIPS_REG_PC, machine.reg_read(UC_MIPS_REG_RA))
        elif not (0x415da0 <= pc < 0x415dc0 or 0x415ee0 <= pc < 0x415f00 or
                  0x415e00 <= pc < 0x415e20 or 0x532e8c <= pc < 0x532ebc or
                  0x532dc0 <= pc < 0x532e3c or 0x533b50 <= pc < 0x533b8c):
            raise AssertionError(f"Unexpected control flow to {pc:#x}")

    cpu.hook_add(UC_HOOK_CODE, monitor)
    cpu.emu_start(target, 0x9ff000, count=100)
    if cpu.reg_read(UC_MIPS_REG_PC) != 0x9ff000:
        raise AssertionError("Handler did not return")
    return bytes(cpu.mem_read(0x887935, 2)), cpu.mem_read(0x88790e, 1)[0], calls


BLOCK_LOG = b"ifconfig wlan0 down\nrfkill block wifi\n"


def mock_radios(snippet, *args):
    # Never invoke interface or RF controls on the test host.
    shell = snippet.replace(b"/sbin/ifconfig ", b"echo ifconfig ")
    shell = shell.replace(b"/usr/sbin/rfkill ", b"echo rfkill ")
    return subprocess.run(["sh", "-s", "--", *args], input=shell,
                          capture_output=True, timeout=4)


class ImageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.player = contents(mod.PLAYER)
        # Test only the known player build in the emulator.
        if mod.digest(cls.player) not in {
            "6683770849bcdc177d650ad2ddc792890f2ad6c7648af01e9f07d7296991fb68",
            "5b365c2f525f1fbfaf15a548c1e0f5562d0d009c4d480c276c161f46c0ef1405",
        }:
            raise ValueError("Unexpected player build")

    def test_driver_and_helpers(self):
        listing = subprocess.check_output(["unsquashfs", "-l", IMAGE], text=True)
        paths = {line.removeprefix("squashfs-root/") for line in listing.splitlines()}
        self.assertFalse(paths & mod.REMOVED)
        self.assertIn("usr/bin/sqlite3", paths)
        self.assertEqual(mod.digest(contents("module_driver/soc_msc.ko")),
                         "20fb6c7ee70466bb5e51ae1cb0597b9a6621814d2534eb5fbb7506d7df1486eb")
        self.assertEqual(mod.digest(contents("module_driver/soc_msc.sh")),
                         "539da302c12a91fbed6158c0da119ec4c8faffd3c733e9963bc729ffafe5ef76")
        drivers = contents(mod.DRIVERS)
        self.assertIn(b"sh soc_msc.sh\n", drivers)
        self.assertIn(b"sh bcmdhd.sh\n" + mod.BLOCK, drivers)
        self.assertNotIn(b"rfkill unblock wifi", self.player)
        self.assertNotIn(b"ifconfig wlan0 up", self.player)
        for path in mod.START_WIFI:
            script = contents(path)
            self.assertEqual(script, mod.DENY)
            result = mock_radios(script)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout, BLOCK_LOG)
        for script in (drivers, contents(mod.STARTUP)):
            subprocess.run(["sh", "-n"], input=script, check=True)

    def test_wifi_on_and_off(self):
        on = run_handler(self.player, b"0701")
        self.assertEqual(on, run_handler(self.player, b"0700"))
        status, route, calls = on
        self.assertEqual((status, route), (b"\0\1", 6))
        self.assertIn((0x442e30, 40, 0), calls)  # save WIFI_STATUS=0

    def test_original_bluetooth_components(self):
        stock = {
            "module_driver/bcmdhd.ko": "628b421d4f2ca47aac4a0447ffe54ee1693286b8742043760b737c39c9ba8000",
            "module_driver/bcmdhd.sh": "1d86b79e774174d1e12ec398bf589eaf6c27acb9245d848625762d7ad7f1cbda",
            "usr/bin/brcm_patchram_plus": "04aab29df2a151ea1405456f822b1d93f5959d41e43a02920fb13426bd2cd5b6",
            "usr/bin/bluealsa": "773320d3c61f35ece83becdada68e7417068e81dbd48b22bedc63a985404dd9d",
            "usr/bin/fiio_bluetoothctl": "aa73d9f3651cfd4e1ce83d3954837125aa9ba5f32a10b81e5d928e51314b5fc6",
            "usr/project/bluetoothd": "6b6248257c167cd8ab18c218cbfea5f28f4c8df5de041fb4d59a17c6a2e3ab18",
            "lib/firmware/bt_bcm/BCM4343A1_001.002.009.1026.1055.hcd":
                "c67310d23cc99a92bd9767fd3dce6e7df909acd443968c3572649287a62a54ba",
        }
        for path, sha in stock.items():
            self.assertEqual(mod.digest(contents(path)), sha, path)

    def test_bluetooth_controls_independent_of_wifi(self):
        for route in (2, 4, 6):
            on = run_handler(self.player, b"06c1", route, b"\0\0")
            self.assertEqual(on[0], b"\0\1")
            self.assertEqual(on[1], route)
            self.assertEqual(on[2][0][0], 0x4120b8)
            off = run_handler(self.player, b"06c0", route, b"\0\1")
            self.assertEqual(off[0], b"\0\0")
            self.assertEqual(off[1], 6 if route == 2 else route)
            wifi_attempt = run_handler(self.player, b"0701", route, b"\0\1")
            self.assertEqual(wifi_attempt[:2], (b"\0\1", route))

    def test_reject_modified_player(self):
        with self.assertRaises(ValueError):
            mod.route_off(self.player)

    def test_reject_wrong_input_and_existing_output(self):
        with tempfile.TemporaryDirectory(dir=".") as work:
            src, dst = Path(work) / "in", Path(work) / "out"
            src.write_bytes(b"wrong release")
            with self.assertRaises(ValueError):
                mod.build(src, dst)
            self.assertFalse(dst.exists())
            dst.write_bytes(b"existing")
            with self.assertRaises(FileExistsError):
                mod.build(src, dst)
            self.assertEqual(dst.read_bytes(), b"existing")


class StartupTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=".")
        self.addCleanup(self.tmp.cleanup)
        self.db = Path(self.tmp.name) / "sysconfig.db"
        self.assertIn(b"start_fiio() {\n" + mod.RESET + b"    local startup_reason", contents(mod.STARTUP))

    def run_reset(self):
        # Use only our known snippet, with a temporary DB and host sqlite3.
        block = mod.RESET.replace(b"/usr/data/fiio/db/sysconfig.db", b'"$1"')
        block = block.replace(b"/usr/bin/sqlite3 ", b"sqlite3 ")
        shell = b'run() {\n' + block + b'}\nrun "$1"\n'
        result = mock_radios(shell, self.db)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, BLOCK_LOG)
        return result.stderr

    def test_each_saved_state_and_restart(self):
        db = sqlite3.connect(self.db)
        self.addCleanup(db.close)
        db.executescript("""
            CREATE TABLE SYSCONFIG(ID INTEGER PRIMARY KEY, WIFI_STATUS, BT_STATUS, VOLUME);
            INSERT INTO SYSCONFIG VALUES(1,1,1,19),(2,1,1,27);
        """)
        for flags in [(0, 0), (1, 1), (0, 1), (1, 0), (None, None)]:
            db.execute("UPDATE SYSCONFIG SET WIFI_STATUS=?,BT_STATUS=? WHERE ID=1", flags)
            db.commit()
            self.assertEqual(self.run_reset(), b"")
            self.assertEqual(db.execute("SELECT * FROM SYSCONFIG ORDER BY ID").fetchall(),
                             [(1, 0, flags[1], 19), (2, 1, 1, 27)])
            before = self.db.read_bytes()
            self.assertEqual(self.run_reset(), b"")
            self.assertEqual(self.db.read_bytes(), before)

    def test_missing_empty_or_unrecognized(self):
        self.assertEqual(self.run_reset(), b"")
        self.assertFalse(self.db.exists())
        self.db.touch()
        self.assertEqual(self.run_reset(), b"")
        self.assertEqual(self.db.stat().st_size, 0)
        self.db.write_bytes(b"unrecognized database")
        self.assertIn(b"could not reset", self.run_reset())
        self.assertEqual(self.db.read_bytes(), b"unrecognized database")

    def test_locked_database(self):
        db = sqlite3.connect(self.db)
        self.addCleanup(db.close)
        db.execute("CREATE TABLE SYSCONFIG(ID, WIFI_STATUS, BT_STATUS)")
        db.execute("BEGIN EXCLUSIVE")
        self.assertIn(b"could not reset", self.run_reset())
        db.rollback()


if __name__ == "__main__":
    IMAGE = Path(sys.argv.pop(1)).resolve()
    unittest.main(verbosity=2)
