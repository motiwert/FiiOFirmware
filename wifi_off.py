#!/usr/bin/env python3
"""Build a Wi-Fi-disabled DISC V2.73 main rootfs. No device access or flashing."""

import argparse
import hashlib
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile

STOCK_SHA = "a6d97396d265c9df9ae7fcedc23df34fd1b1f7da30f2e0100f887380007f0073"
ZIP_SHA = "cda3e49d1f45f58f981e899c6d61979d306d741a92899fad8cefc628d97e85ce"
PLAYER_SHA = "6e26f341f19a341d2944e17be690f4fa710017bd1dbe15451bdfd95d7059c07a"
DRIVERS = "module_driver/driver_default_init_script.sh"
STARTUP = "usr/project/fiio_init.sh"
PLAYER = "usr/bin/mq_player"
# Keep bcmdhd.ko, the firmware and the Bluetooth UART tools intact. Both
# radios rely on this driver. Only the Wi-Fi station/AP services are omitted.
REMOVED = {"usr/sbin/wpa_supplicant", "usr/sbin/hostapd"}
START_WIFI = ("usr/bin/wifi_up.sh", "usr/bin/wifi_ap_mode_start.sh")
BLOCK = b'''/sbin/ifconfig wlan0 down 2>/dev/null
/usr/sbin/rfkill block wifi
'''
DENY = b'#!/bin/sh\n' + BLOCK + b'exit 1\n'

# The launcher calls start_fiio on boot, player restart and return from an app.
# No permanent triggers, schema changes, new databases or writes to pairing data.
RESET = b'''    # Reapply the Wi-Fi block after device setup and on every player restart.
    /sbin/ifconfig wlan0 down 2>/dev/null
    /usr/sbin/rfkill block wifi
    local radio_db=/usr/data/fiio/db/sysconfig.db
    if [ -f "$radio_db" ] && [ -s "$radio_db" ]; then
        /usr/bin/sqlite3 -batch -cmd '.timeout 500' "$radio_db" \\
            'UPDATE SYSCONFIG SET WIFI_STATUS=0
             WHERE ID=1 AND WIFI_STATUS IS NOT 0' ||
            echo 'DISC: could not reset saved Wi-Fi setting' >&2
    fi
'''

# V2.73 mq_player .data entries are (tag string address, handler address).
# Verify both stock entries, then route ON to the native OFF command.
WIFI_ON = (0x474CD0, b"0701", 0x415EC0)
WIFI_OFF = (0x474CD8, b"0700", 0x415EE0)

# The player can also issue shell commands outside the settings dispatch.
# Use equal or shorter NUL-terminated strings without moving any ELF data.
PLAYER_COMMANDS = (
    (0x2FAB90, b"rfkill unblock wifi", b"rfkill block wifi"),
    (0x2FB14C, b"ifconfig wlan0 up", b"rfkill block wifi"),
    (0x31D30C, b"ifconfig wlan0 up &", b"ifconfig wlan0 down"),
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file_hash(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def route_off(player):
    if digest(player) != PLAYER_SHA:
        raise ValueError("Expected the unmodified DISC V2.73 player")
    result = bytearray(player)
    for offset, tag, expected in (WIFI_ON, WIFI_OFF):
        address, handler = struct.unpack_from("<II", player, offset)
        pos = address - 0x400000  # V2.73 .rodata virtual address to file offset
        if player[pos:pos + 5] != tag + b"\0" or handler != expected:
            raise ValueError(f"Unexpected command table at {offset:#x}")
    struct.pack_into("<I", result, WIFI_ON[0] + 4, WIFI_OFF[2])
    for start, old, new in PLAYER_COMMANDS:
        end = start + len(old)
        if player[start:end + 1] != old + b"\0" or len(new) > len(old):
            raise ValueError(f"Unexpected player command at {start:#x}")
        result[start:end] = new.ljust(len(old), b"\0")
    return bytes(result)


def replace_once(data, old, new):
    if data.count(old) != 1:
        raise ValueError(f"Expected one occurrence of {old!r}")
    return data.replace(old, new)


def modify(files, *, hide_menu=False, english=False):
    """Return a new mapping. Values are (SquashFS metadata, bytes or None)."""
    result = files.copy()
    for path in REMOVED:
        del result[path]
    for path in START_WIFI:
        result[path] = (files[path][0], DENY)
    driver_line = b"sh bcmdhd.sh\n"
    marker = b"start_fiio() {\n"
    for path, transform in (
        (DRIVERS, lambda b: replace_once(b, driver_line, driver_line + BLOCK)),
        (STARTUP, lambda b: replace_once(b, marker, marker + RESET)),
        (PLAYER, route_off),
    ):
        meta, data = files[path]
        result[path] = (meta, transform(data))
    if hide_menu or english:
        from hide_wifi import remove_wifi
        path = "usr/bin/mq_ui"
        meta, data = files[path]
        result[path] = (meta, remove_wifi(data))
    if english:
        import english_ui
        for path, translator in [(english_ui.UI, english_ui.translate),
                                 (english_ui.SETTINGS, english_ui.settings)]:
            meta, data = result[path]
            result[path] = (meta, translator(data))
    return result


# Use squashfs-tools pseudo files to preserve IDs, modes, links and empty
# directories without root privileges. Retain escaped names exactly as emitted.
MARK = b"#\n# START OF DATA - DO NOT MODIFY\n#\n"


def read_fs(image, pseudo):
    subprocess.run(["unsquashfs", "-processors", "2", "-no-progress",
                    "-pf", pseudo, image], check=True)
    files = {}
    with pseudo.open("rb") as f:
        lines = []
        for line in f:
            if line == b"#\n":
                if line + f.readline() + f.readline() != MARK:
                    raise ValueError("Unexpected pseudo file separator")
                break
            lines.append(line.rstrip(b"\n"))
        else:
            raise ValueError("Missing SquashFS data section")
        start = f.tell()
        for line in lines:
            name, meta = re.split(rb"(?<!\\) ", line, maxsplit=1)
            path = name.decode("utf-8")
            if path in files:
                raise ValueError(f"Duplicate entry {path}")
            data = None
            if meta.startswith(b"R "):
                meta, size, offset, sparse = meta.rsplit(b" ", 3)
                if sparse != b"0":
                    raise ValueError(f"Unexpected sparse file {path}")
                f.seek(start + int(offset))
                data = f.read(int(size))
                if len(data) != int(size):
                    raise ValueError(f"Short read at {path}")
            elif not meta.startswith((b"D ", b"S ", b"L ")):
                raise ValueError(f"Unexpected entry type at {path}")
            files[path] = (meta, data)
    return files


def write_fs(files, pseudo, image, timestamp):
    offset = 0
    with pseudo.open("wb") as f:
        for path, (meta, data) in files.items():
            if data is not None:
                meta += f" {len(data)} {offset} 0".encode()
                offset += len(data)
            f.write(path.encode() + b" " + meta + b"\n")
        f.write(MARK)
        for _, data in files.values():
            if data is not None:
                f.write(data)
    subprocess.run(["mksquashfs", "-", image, "-pf", pseudo, "-noappend",
                    "-comp", "lzo", "-b", "131072", "-processors", "2",
                    "-mkfs-time", str(timestamp), "-no-progress", "-exit-on-error",
                    "-quiet"], check=True)


def stock_file(source, temp):
    sha = file_hash(source)
    if sha == STOCK_SHA:
        return source
    if sha != ZIP_SHA:
        raise ValueError("Unsupported input. Expected the exact V2.73 rootfs or inspection ZIP")
    path = temp / "rootfs.squashfs"
    with zipfile.ZipFile(source) as z, z.open("rootfs.squashfs") as src, path.open("xb") as dst:
        shutil.copyfileobj(src, dst)
    if file_hash(path) != STOCK_SHA:
        raise ValueError("Stock rootfs checksum mismatch")
    return path


def build(source, output, *, hide_menu=False, english=False):
    if os.path.lexists(output):
        raise FileExistsError(f"Output already exists: {output}")
    with tempfile.TemporaryDirectory(dir=output.parent) as work:
        temp = Path(work)
        stock = stock_file(source, temp)
        with stock.open("rb") as f:
            timestamp = struct.unpack_from("<I", f.read(12), 8)[0]
        pseudo = temp / "files.pseudo"
        original = read_fs(stock, pseudo)
        expected = modify(original, hide_menu=hide_menu, english=english)
        image = temp / "wifi-off.squashfs"
        write_fs(expected, pseudo, image, timestamp)
        pseudo.unlink()
        actual = read_fs(image, pseudo)
        if actual != expected:
            diff = sorted(p for p in actual.keys() | expected.keys()
                          if actual.get(p) != expected.get(p))
            raise ValueError(f"Readback mismatch in {len(diff)} entries: {diff[:5]}")
        if image.stat().st_size > stock.stat().st_size:
            raise ValueError("Output exceeds stock filesystem size")
        # Publish only the fully checked file and never overwrite an earlier build.
        os.link(image, output)
        print(f"Verified {len(actual)} entries. Removed {len(REMOVED)}, changed {len(START_WIFI) + 3 + int(hide_menu or english) + int(english)}.")
        print(f"{file_hash(output)}  {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stock", type=Path, help="Original V2.73 rootfs.squashfs or inspection ZIP")
    parser.add_argument("output", type=Path, help="New standalone .squashfs file")
    parser.add_argument("--hide-menu", action="store_true",
                        help="Remove the Wi-Fi settings row and pull-down button")
    parser.add_argument("--english", action="store_true",
                        help="Hide Wi-Fi controls and translate built-in messages in English mode")
    args = parser.parse_args()
    try:
        build(args.stock.resolve(), args.output.absolute(), hide_menu=args.hide_menu, english=args.english)
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Build failed: {exc}")
