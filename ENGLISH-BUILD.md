# DISC V2.73 with English labels and Wi-Fi controls removed

This is an experimental build. Read [ENGLISH-INSTALL.txt](ENGLISH-INSTALL.txt) before installation. The firmware keeps the Wi-Fi block and menu changes in [MENU-BUILD.md](MENU-BUILD.md). The English changes affect two files compared with that version.

* The English row in `system_setting.json` reads **Language**. All other locale entries in that file keep their original text.
* The interface program `mq_ui` uses a table of 266 English translations when the selected language is English. Both empty playback titles read **Nothing playing**. The artist line stays **FIIO**. The table covers factory tests and status messages, playback, lyrics, settings, library scans, and other built-in labels. Many entries serve only as fallbacks when a regular localized string cannot load.

The labels are keyed by the exact addresses of firmware strings. A song, playlist, Bluetooth device, or file can have the same Chinese text and keep its own name. The build leaves artwork, third-party apps, debug logs, and file metadata alone. A screen that was already open during a language switch may need to be reopened.

## Build and verify

Use the exact stock V2.73 MainOS and tools listed in [BUILD.md](BUILD.md). The `--english` option includes `--hide-menu`. The default build and the menu-only option remain available.

```sh
python3 wifi_off.py --english rootfs.squashfs DISC273-English.squashfs
python3 test_image.py DISC273-English.squashfs
python3 test_menu.py DISC273-English.squashfs
python3 test_english.py DISC273-English.squashfs
python3 pack_menu.py --english DISC273-English.squashfs
```

The last step uses the original `installer/FiiO-DISC-V2.73-WiFi-OFF-microSD.zip` as the template. Copy that ZIP into the installer directory if building from the source archive. The release packer verifies the input hashes and saves the English kit separately.

| File | SHA-256 |
| --- | --- |
| MainOS | `5a80bd7c9b5ed32438ea6584395cdcdd2e2d28924eb96d5e0caa981948462eb5` |
| UI | `32079caa9899550e1e9ed7e86d03078f40a5b6bad451311de537c2223886f573` |
| System settings | `fdf868a97831c4b2675f3099647418413f499a43ec88b7ecc04a49619abd562c` |

## Implementation and limitations

[english_labels.json](english_labels.json) contains the location, original text and English replacement for each entry. [english_ui.py](english_ui.py) checks the input hashes, source strings, alignment and formatting placeholders. It adds a lookup before plain and formatted label display and at selected calls that make copies of built-in text. The original Chinese strings stay in the program for other languages. The extra table and code fit between the original two virtual load regions. The second segment moves by one alignment unit in the file. The virtual addresses and permissions of the existing mappings are preserved.

The tests run MIPS code with simulated display calls. They cover the language selector, playback and pull-down titles, the factory menu heading and 13 row IDs, all substitutions, formatting arguments, unmapped pointers, real text in separate buffers, and the English JSON files. They also exercise the earlier Wi-Fi and Bluetooth controls. The factory tests themselves were never activated. The firmware loader resolved the same dependencies under QEMU as the menu-only build.

No physical DISC was used. These checks cannot guarantee booting, label fit, touch behavior or audio, and cannot rule out additional strings on untested screens.
