# DISC V2.73 with Wi-Fi controls hidden

This experimental build uses the same Wi-Fi block as the original installer. It changes one additional file, `/usr/bin/mq_ui`. Bluetooth stays available. The Streaming tile, online service screens and factory diagnostics remain. See [NO-WIFI-MENU.txt](NO-WIFI-MENU.txt) for compatibility, backups and installation.

## Reproduce the image

Follow [BUILD.md](BUILD.md) for the stock MainOS input, tools and Wi-Fi changes. Its descriptions of the unchanged UI and original output hashes apply to the default build. For the optional menu change, install the Python Unicorn 2.x package for the emulator tests and run the following commands.

```sh
python3 wifi_off.py --hide-menu rootfs.squashfs DISC273-NoWiFiMenu.squashfs
python3 test_image.py DISC273-NoWiFiMenu.squashfs
python3 test_menu.py DISC273-NoWiFiMenu.squashfs
```

| Output | SHA-256 |
| --- | --- |
| MainOS | `b53877c0068a788d5d76d9ab60fb272974a46c12c04c5c16940b6cc3a2256cc3` |
| Patched UI | `398d061b7098a5beb30b55bcd7bbd31987d3a34bef5a0bb811c51283f38cc249` |

## How it works

[hide_wifi.py](hide_wifi.py) checks the hash of the original UI executable and every instruction it changes. It skips Wi-Fi row creation in both Settings layouts. The other rows keep their callback IDs. App management moves up one position, and label refresh skips the Wi-Fi string when the language changes. The pull-down panel skips Wi-Fi button creation and its icon refresh. Bluetooth and Home move to the center of the first row.

[test_menu.py](test_menu.py) runs the changed MIPS routines with simulated display calls. It checks the 11 language tables, fallback labels, Settings actions and quick panel layout. These checks cannot verify rendering, touch input, booting or audio on a physical DISC.

## Assemble the microSD kit

Use the original V2.73 Wi-Fi-off installer ZIP as the template. Place it in the installer directory and run the following command from the source directory. The script checks both input hashes. It retains the v0.3.0 installer, icon, app manifest, recovery, license and installer sources.

```sh
python3 pack_menu.py DISC273-NoWiFiMenu.squashfs
```
