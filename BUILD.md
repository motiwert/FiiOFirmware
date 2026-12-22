# FiiO SNOWSKY DISC V2.73 · Wi-Fi off, Bluetooth available

The change keeps Wi-Fi off during normal operation of the stock player. The Bluetooth controls, saved Bluetooth preference, pairing data and audio components remain in place. Wi-Fi services such as AirPlay, wireless remote control and online updates will be unavailable. Saved Wi-Fi credentials are left alone.

**This is an experimental main system filesystem.** FiiO’s updater expects a complete vendor update package. Do not rename the SquashFS file or the source ZIP to `update.zip`, feed either to the stock updater, or write a raw filesystem to an entire flash device. The build script only creates a file on the computer. It does not install anything on a player.

No physical DISC was used. Before any device trial, make a verified backup of that particular player, confirm a working recovery method, and confirm that the installation tool supports a standalone V2.73 main root filesystem on that hardware. A failed installation can prevent booting. Keep the original main system for rollback. Replacing this image with stock firmware removes the changes. The Wi-Fi preference may still be off after rollback.

## What changes

| Component | Behavior |
| --- | --- |
| Driver startup | Loads the original shared Broadcom driver, brings `wlan0` down and issues `rfkill block wifi`. Bluetooth uses the same driver for power control. |
| Player startup | Repeats the Wi-Fi block before the UI and player start, including after a player restart or return from an app. Resets only `SYSCONFIG.WIFI_STATUS` in the existing settings row with ID 1. A missing or locked database does not prevent the other controls from running. |
| Player commands | Routes the Wi-Fi enable request `0701` to the native Wi-Fi off handler `0700`. Changes three embedded commands that could otherwise unblock or bring up Wi-Fi. The Bluetooth commands `06c0` and `06c1` are unchanged. |
| Wi-Fi services | The station and hotspot start scripts now bring Wi-Fi down and return failure. The image omits `wpa_supplicant` and `hostapd`. |
| Other components | Keeps the original UI, kernel modules, Bluetooth firmware, audio tools and microSD support. The kernel, bootloader and recovery environment are outside this image. |

The original menu still includes Wi-Fi. An attempt to enable it can show a temporary indicator or error. The change applies to the normal player software. It cannot guarantee zero radio activity during early boot, in recovery or under privileged third-party software. The Wi-Fi block is software-controlled.

## Rebuild

FiiO’s [DISC update feed](https://discpick.fiio.net/ota_patch_user.json) listed version 273 with recovery 18 when checked. The [archived V2.73 release](https://github.com/linuxct/snowsky-disc-firmware-archive/releases/tag/2.73) has the filesystem used for this build. The [corresponding tree](https://github.com/linuxct/snowsky-disc-firmware-archive/tree/1eda2e180b2697ed3a9184ac67c79c9ded631c1f) contains scripts and compiled programs. The complete FiiO player source was unavailable. `wifi_off.py` is the source for this modification.

Use Linux, Python 3.11 or newer and `squashfs-tools` 4.6.1 with LZO support. Use a working directory on a filesystem that supports hard links. No administrator privileges are needed to build. Supply either the exact V2.73 `rootfs.squashfs` or the archive’s [inspection ZIP](https://github.com/linuxct/snowsky-disc-firmware-archive/releases/download/2.73/SNOWSKY_DISC_update_20261216_v273_decrypted.zip). The script checks SHA-256 against that archive and refuses other builds. These checks establish file identity against the community archive, without independent authentication by FiiO.

```sh
python3 wifi_off.py SNOWSKY_DISC_update_20261216_v273_decrypted.zip DISC-V2.73-WiFi-off-Bluetooth-enabled.squashfs
```

The output filename must be new. The script rebuilds from the original SquashFS metadata to retain ownership, modes, links and empty directories. It reads every entry back before publishing the result. The accompanying `startup-scripts.diff` is for reviewing the four shell changes. The Python builder also modifies the compiled player and omits the two Wi-Fi services.

## Verification

For the tests, install the host `sqlite3` command and the Python package `unicorn==2.1.4` in a virtual environment. Run from the source directory with the image in that directory.

```sh
sha256sum -c SHA256SUMS
python3 test_image.py DISC-V2.73-WiFi-off-Bluetooth-enabled.squashfs
```

Two local builds from the stock image and inspection ZIP produced identical output. The image contains 3,497 entries and uses LZO with 128 KiB blocks. A separate comparison to the archived tree found exactly five changed files and two omissions. Only 32 bytes differed in the compiled player, all in the dispatch table and command strings.

Nine tests passed. The tests emulate the MIPS command handlers with external calls mocked, check original Bluetooth components by hash, exercise the startup logic with temporary SQLite databases, and check that unsupported inputs and existing outputs are rejected. They do not boot the full device or exercise real radio hardware.

On a test unit, check cold boot with a remembered network, attempts to enable Wi-Fi from settings and quick controls, sleep and wake, and return from a third-party app. Verify Wi-Fi stays down and cannot scan or associate. Pair Bluetooth headphones, play a local track, retry the Wi-Fi toggle during playback, and confirm Bluetooth reconnects after reboot. Also test Bluetooth receiver mode if used. With a diagnostic console, `rfkill list` should report a soft block for WLAN and `ifconfig wlan0` should show no UP flag. The presence of the shared driver or a `wlan0` entry alone is expected.

### References

- [diskOS V2.73 player command and setting notes](https://github.com/b0hemia/diskOS/blob/0a1a93c0efcb67dbbe1da19ad9c2f82fbbb6eedc/ui/radio_cfg.c)
- [discfw stock kernel and shared driver notes](https://github.com/olegantonyan/discfw/blob/9fe804f224c756832302a0185323d096b966a85e/docs/STOCK_KERNEL.md)
