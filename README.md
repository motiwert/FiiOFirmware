# FiiO SNOWSKY DISC V2.73

Both variants include **MonoFix 2** for low-rate mono playback and the **full English interface fixes**. Both support Bluetooth audio. Choose the version that matches how you want to use Wi-Fi.

<p dir="rtl" lang="he">הנגן מכיל אפשרות WiFi שמאפשר חיבור לאינטרנט. הגירסה הכשרה מבטלת אפשרות זו, מלבד התיקונים הנוספים של שמיעת קבצי מונו כמו מקול הלשון, וכן תפריטים באנגלית ללא כיתוב בסינית</p>

> [!WARNING]
> **Unofficial firmware. Install at your own risk.** A failed installation can cause data loss or prevent the DISC from booting. Back up first. Read the [firmware disclaimer](DISCLAIMER.md) before installing.

<p dir="rtl" lang="he">קושחה לא רשמית. ההתקנה באחריות המשתמש ועלולה לגרום לאובדן נתונים או להשבתת הנגן. יש לגבות את הנתונים ולקרוא את <a href="DISCLAIMER.md#אזהרה-והגבלת-אחריות">האזהרה והגבלת האחריות</a> לפני ההתקנה.</p>

The [MIT License](LICENSE) covers original project code and documentation only. See [third-party notices](THIRD_PARTY_NOTICES.md) for FiiO firmware and the [AGPL-licensed installer](LICENSES/AGPL-3.0.txt).

## Compare firmware variants

| Feature | Standard | Kosher - WiFi Less |
| --- | --- | --- |
| Full English fixes | ✅ | ✅ |
| Mono playback fix (MonoFix 2) | ✅ | ✅ |
| Bluetooth audio | ✅ | ✅ |
| Wi-Fi | Original functionality | Disabled and hidden |
| Test status | Computer tested | Tested on a DISC |
| Download | [Standard ZIP](https://github.com/motiwert/FiiOFirmware/blob/v2.73-standard/installer/FiiO-DISC-V2.73-StockWiFi-microSD.zip?raw=true) | [Kosher ZIP](https://github.com/motiwert/FiiOFirmware/blob/v2.73-monofix2/installer/FiiO-DISC-V2.73-MonoFix2-microSD.zip?raw=true) |

## Installation, checksums and source

| Firmware | Wi-Fi | microSD installer | Source |
| --- | --- | --- | --- |
| **Standard** | Original FiiO menus and services | **[Download ZIP](https://github.com/motiwert/FiiOFirmware/blob/v2.73-standard/installer/FiiO-DISC-V2.73-StockWiFi-microSD.zip?raw=true)** · [Install](standard/INSTALL.txt) · [SHA-256](installer/FiiO-DISC-V2.73-StockWiFi-microSD.zip.sha256) | [Build](standard/README.md) · [Source ZIP](https://github.com/motiwert/FiiOFirmware/blob/v2.73-standard/installer/DISC273-StockWiFi-source.zip?raw=true) |
| **Kosher - WiFi Less** | Disabled in the player, with controls hidden | **[Download ZIP](https://github.com/motiwert/FiiOFirmware/blob/v2.73-monofix2/installer/FiiO-DISC-V2.73-MonoFix2-microSD.zip?raw=true)** · [Install](MONOFIX2-INSTALL.txt) · [SHA-256](installer/FiiO-DISC-V2.73-MonoFix2-microSD.zip.sha256) | [Build](MONOFIX2-BUILD.md) · [Source ZIP](https://github.com/motiwert/FiiOFirmware/blob/v2.73-monofix2/installer/DISC273-MonoFix2-source.zip?raw=true) |

**Standard** passed computer tests. On a DISC previously running the Wi-Fi-disabled version, you may need to enable Wi-Fi in Settings. Saved networks may reconnect.

**Kosher - WiFi Less** is the unchanged MonoFix 2 package. A DISC owner confirmed normal playback of the affected 16 kHz mono MP3. The Wi-Fi block applies to the player software. It cannot guarantee radio silence during boot, recovery or privileged third-party app use.

### Optional additional launcher patch (MonoFix2 + Storage)

The optional [Storage menu patch](STORAGE-MENU-BUILD.md) replaces the Streaming tile with a direct shortcut to the native Storage mode. It builds on the exact Kosher / MonoFix2 installer above, preserving all previous audio, English UI and Wi-Fi modifications. [Download the small patch source ZIP](installer/DISC273-Storage-menu-patch.zip?raw=true) and follow the build instructions to produce a new microSD installer. The original MonoFix2 and Standard packages are unchanged.

**[Download the built MonoFix2 + Storage microSD kit (GitHub Actions artifact)](https://github.com/motiwert/FiiOFirmware/actions/runs/52739815564/artifacts/18235989415)** — sign in to GitHub if prompted; extract the outer artifact ZIP to obtain the installer ZIP and its checksum. [Build and tests](https://github.com/motiwert/FiiOFirmware/actions/runs/52739815564) succeeded, including full 3,497-entry filesystem comparison and the older firmware regression tests. The artifact expires on 2027-03-30; the rebuild script and original MonoFix2 kit remain in the repository. The patch has not yet been tested on physical DISC hardware.


> [!WARNING]
> Read the installation guide for your variant and check compatibility before flashing. Preserve your original backups on a computer. Use one installer folder at a time. The installer writes recovery and MainOS. A failed write can prevent booting. There is no automatic rollback.

## Verify MainOS before confirming

Match the full SHA-256 shown on the CUSTOM OS screen to your variant. Exit with VOL+ if it differs.

| Variant | MainOS SHA-256 |
| --- | --- |
| Standard | `3a7c6d6492a7bb41ab3c5ae3d1568add6da3cd1223f62517488f9fce5f90ab1d` |
| Kosher - WiFi Less | `f901154e2747c663fea9043c4bb1f7dc2ca4b1774363a7edfc1e610b8f31f4f5` |

## Mono playback

The decoder resamples mono tracks up to 32 kHz when the player requests a higher rate. It outputs two channels, but the first MonoFix build still told the next stage to expect one. MonoFix 2 passes the correct channel count in both local playback paths. Files on the card stay unchanged.

In emulation, a 133.596-second mono MP3 at 16 kHz produced 133.595 seconds of output at both 44.1 and 48 kHz. The first build produced 267.19 seconds at 48 kHz in the same test.

## English interface fixes


When English is selected, the empty Now Playing screen and pull-down panel show **Nothing playing** with **FIIO** underneath. The system language row reads **Language**. The [translation table](english_labels.json) covers 266 built-in labels and fallback messages, including factory diagnostics. Chinese track metadata remains intact.

<details>
<summary>Archived versions and build notes</summary>

Avoid the [first MonoFix release](https://github.com/motiwert/FiiOFirmware/releases/tag/v2.73-monofix). A DISC owner reported slow playback on wired and Bluetooth outputs.

## Earlier English-only update with Wi-Fi disabled

This build keeps Wi-Fi disabled and removes the Wi-Fi controls from Settings and the pull-down panel. Bluetooth audio remains available.

**[Download the English microSD kit](installer/FiiO-DISC-V2.73-English-microSD.zip?raw=true)** · [Installation and recovery](ENGLISH-INSTALL.txt) · [ZIP checksum](installer/FiiO-DISC-V2.73-English-microSD.zip.sha256) · [Build and verification](ENGLISH-BUILD.md)

> [!WARNING]
> This experimental build passed computer tests only. It has not been tested on a physical DISC. Follow [ENGLISH-INSTALL.txt](ENGLISH-INSTALL.txt) to check compatibility and preserve stock backups before installing. The installer writes recovery and MainOS. A failed install can prevent booting. There is no automatic rollback.

| English build | SHA-256 |
| --- | --- |
| Installer ZIP | `453ffdcde8cd28dbb85b242e5454a7886a9cacd9b969e36cef018421939f114d` |
| MainOS on the confirmation screen | `5a80bd7c9b5ed32438ea6584395cdcdd2e2d28924eb96d5e0caa981948462eb5` |

---

## Earlier V2.73 Wi-Fi-off build with visible controls

This unofficial modification keeps Wi-Fi off during normal player use while preserving Bluetooth audio and its saved settings. The Wi-Fi switch can still appear. Trying to turn it on runs the player's Wi-Fi off command. AirPlay, wireless remote control and online firmware updates will be unavailable.

**[Download the microSD installer](installer/FiiO-DISC-V2.73-WiFi-OFF-microSD.zip?raw=true)** · [Installation and recovery guide](INSTALL.txt) · [ZIP checksum](installer/FiiO-DISC-V2.73-WiFi-OFF-microSD.zip.sha256)

> [!WARNING]
> Use only on a SNOWSKY DISC already running **stock V2.73 with recovery v18 and the original partition layout**. The installer replaces the recovery filesystem and then the main operating system. A failed installation can prevent booting. There is no automatic rollback. The build passed computer checks and has been tested on a physical DISC.

### Installation of the earlier build

1. Read [INSTALL.txt](INSTALL.txt) before writing anything. Back up your data, charge the player fully and have at least 300 MiB free on a writable microSD card.
2. Extract `FiiO-DISC-V2.73-WiFi-OFF-microSD.zip` on a computer. Copy the entire `disc-custom-firmware-installer` folder to the top level of the card. Do not use FiiO's stock firmware update menu.
3. Open the folder in the player's File Browser, select `app.json` and install **Disc CFW Installer**. Follow the guide to check the displayed MainOS hash before confirming. Keep the card inserted and power stable through both reboots.

### Verify the earlier build

The installer ZIP and the MainOS image have different checksums. The first identifies the archive on your computer. Check the second on the player's confirmation screen.

| File | SHA-256 |
| --- | --- |
| Installer ZIP | `8515b9e2dd06e310d3e9efe8cc7a7831bd5b461802701cfc104020127383cdc9` |
| MainOS image | `85d75b456c23fdfb5498ef2012854fa5f12f3689cf2024749ddc5b173cd78fc5` |

To verify the archive from the repository root on Linux, run

```sh
(cd installer && sha256sum -c FiiO-DISC-V2.73-WiFi-OFF-microSD.zip.sha256)
```

### Earlier build source and tests

[BUILD.md](BUILD.md) explains the filesystem modification, build inputs and nine host tests. [wifi_off.py](wifi_off.py) builds the modified MainOS image, [test_image.py](test_image.py) exercises it, and [startup-scripts.diff](startup-scripts.diff) shows the shell changes. The Wi-Fi block applies to the stock player software. It cannot guarantee radio silence during early boot, recovery or privileged third-party software use.

The ZIP bundles the unmodified [Disc Custom Firmware Installer v0.3.0](https://github.com/linuxct/snowsky-disc-custom-firmware-installer-applet/releases/tag/v0.3.0) and its matching recovery image. The `DISC273-reference` folder inside the archive contains the installer source, AGPL-3.0 license, version-specific documentation and provenance. The installer license does not cover FiiO firmware.

</details>
