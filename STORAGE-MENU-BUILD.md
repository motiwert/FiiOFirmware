# DISC V2.73 MonoFix2 + Storage mode
This is an **additional patch**, not a replacement for MonoFix2. Start with the exact **Kosher - WiFi Less / MonoFix2** package, not the Standard package or stock OTA. The original MonoFix2 download and recovery remain available. No patch is made to the kernel, recovery, bootloader, decoder, player, Wi-Fi scripts or settings database.

## Change
The fourth zero-based launcher index (formerly Streaming) now displays Storage mode and an original USB icon. Other launcher entries, positions, languages, Settings and existing Working mode options stay unchanged. The app menu JSON uses the firmware's existing Storage mode translations. The fallback label uses the native storage string (rendered as USB storage in the English fallback). No online service binaries are removed.

The launcher routes to the same native mode-4 transition used by Settings, including its playback preparation, mode switch animation and delayed firmware IPC command. It does not directly configure USB, mount/unmount filesystems, or modify the USB driver.

## Build the complete installer from the existing kit
Keep your original MonoFix2 package and backups. Use Linux/WSL, Python 3.11+ and squashfs-tools 4.6.1 or compatible with pseudo-file read/write and LZO support. On Ubuntu 24.04:

```sh
sudo apt install python3 squashfs-tools
python3 storage_menu.py FiiO-DISC-V2.73-MonoFix2-microSD.zip FiiO-DISC-V2.73-MonoFix2-Storage-microSD.zip
```

The input file can be in another directory. The script verifies the original ZIP and MainOS SHA-256, refuses an already patched or different firmware, changes only mq_ui, app.json and the existing Streaming slot icon, and reads the new filesystem back in full. It keeps the original installer app and recovery image unchanged. The new installer includes its own updated guide and image checksum, plus a ZIP checksum alongside it. It refuses to overwrite existing outputs. No installation is performed by this command.

If you have only the exact MonoFix2 MainOS, use:

```sh
python3 storage_menu.py --image DISC273-MonoFix2.squashfs DISC273-MonoFix2-Storage.squashfs
```

This is only a MainOS build, not a stock OTA. Do not install it through the stock update menu.

| Input/output | SHA-256 |
| --- | --- |
| Original MonoFix2 ZIP | `14ef30f37e982fba2cb1356292a37ebf2fad8d45f2b50e216a28197cd097ac61` |
| Original MonoFix2 image | `f901154e2747c663fea9043c4bb1f7dc2ca4b1774363a7edfc1e610b8f31f4f5` |
| Original MonoFix2 mq_ui | `32079caa9899550e1e9ed7e86d03078f40a5b6bad451311de537c2223886f573` |
| Patched mq_ui | `d9f4fa7af084e510fb2681b9d86e31d1eefd22f0a13bf65275f887798dbcd7f9` |

## Tests
`python3 test_storage_menu.py --image DISC273-MonoFix2.squashfs` requires qemu-mipsel (e.g. qemu-user on Ubuntu) in addition to squashfs-tools. The test executes the real MIPS launcher and Settings mode-switch code with instrumented display, timer and IPC calls. It compares forty combinations of initial mode, playback flag, existing timer and USB flag, checks the four unaffected built-in actions, verifies all eleven localized labels and matches the precise binary change ranges. It also tests the ZIP repacker with an isolated fixture. The other existing menu tests accept the new exact UI fingerprint in addition to their old ones.

The standalone binary patch and tests passed using the archived exact V2.73 UI with the preceding Wi-Fi and English patches reproduced. Full-system image comparison is performed by the builder. Neither the emulation nor the file verification proves boot, USB enumeration or safe physical installation. Only test on the matching DISC V2.73 with original partition layout, after following all the backup/recovery steps in the new kit's START-HERE.txt. Verify entering and exiting Storage mode, PC file transfer, returning to local playback, Bluetooth, Wi-Fi controls, and mono playback. If a test fails, keep the original MonoFix2 kit for restoring the previous MainOS.

This is unofficial, experimental firmware.
