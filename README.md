# FiiO SNOWSKY DISC V2.73 · MonoFix

**Experimental prerelease.** MonoFix corrects fast, high-pitched playback of low-rate mono files in the built-in player. It keeps the [English interface fixes](#english-interface-fixes), hidden Wi-Fi controls and Wi-Fi block. Bluetooth audio remains available.

> [!WARNING]
> This build has passed computer tests only. It has not been tested on a physical DISC. The installer replaces recovery and MainOS. An interrupted or failed installation can prevent the player from booting. There is no automatic rollback. Read the [installation and recovery guide](MONOFIX-INSTALL.txt) first and preserve your original backups on a computer.

**[Download the MonoFix microSD kit](installer/FiiO-DISC-V2.73-MonoFix-microSD.zip?raw=true)** · [ZIP checksum](installer/FiiO-DISC-V2.73-MonoFix-microSD.zip.sha256) · [Patch source ZIP](installer/DISC273-MonoFix-source.zip?raw=true) · [Source checksum](installer/DISC273-MonoFix-source.zip.sha256) · [Build and verification](MONOFIX-BUILD.md)

Use only with the original DISC partition layout and either stock V2.73 with recovery v18 or an earlier Wi-Fi-off, NoWiFiMenu or English V2.73 kit with its bundled v0.3.0 recovery. Start with a clean installer folder. Keep the previous kit and backups separate.

### What changed

When the player requests a different output rate for mono audio up to 32 kHz, the decoder now resamples the audio. It also finishes returning buffered samples when converting to a higher rate. Files on the card stay unchanged. The patch does not change Bluetooth microphone quality.

In emulation, a 16 kHz mono MP3 lasting 133.596 seconds produced 133.595 seconds of audio at 48 kHz. The original decoder produced 44.532 seconds at that output rate. Standard 44.1 and 48 kHz stereo samples produced identical output before and after the patch.

| MonoFix file | SHA-256 |
| --- | --- |
| Installer ZIP | `ab1ac1a2435a2944ea320c719e32fea14129322634795e8781c0e189cd1ecee5` |
| MainOS on the confirmation screen | `18e54ff4ae9efa7a1bdf5a3b9149e2a0a7306741ec33ffd9809a64ea086d52a9` |

---

## English interface fixes


When English is selected, the empty Now Playing screen and pull-down panel show **Nothing playing** with **FIIO** underneath. The system language row reads **Language**. The [translation table](english_labels.json) covers 266 built-in labels and fallback messages, including factory diagnostics. Chinese track metadata remains intact.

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
