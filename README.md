# FiiO SNOWSKY DISC V2.73 · Wi-Fi off

This unofficial modification keeps Wi-Fi off during normal player use while preserving Bluetooth audio and its saved settings. The Wi-Fi switch can still appear. Trying to turn it on runs the player's Wi-Fi off command. AirPlay, wireless remote control and online firmware updates will be unavailable.

**[Download the microSD installer](installer/FiiO-DISC-V2.73-WiFi-OFF-microSD.zip?raw=true)** · [Installation and recovery guide](INSTALL.txt) · [ZIP checksum](installer/FiiO-DISC-V2.73-WiFi-OFF-microSD.zip.sha256)

> [!WARNING]
> Use only on a SNOWSKY DISC already running **stock V2.73 with recovery v18 and the original partition layout**. The installer replaces the recovery filesystem and then the main operating system. A failed installation can prevent booting. There is no automatic rollback. The build passed computer checks and has not been tested on a physical DISC.

## Installation

1. Read [INSTALL.txt](INSTALL.txt) before writing anything. Back up your data, charge the player fully and have at least 300 MiB free on a writable microSD card.
2. Extract `FiiO-DISC-V2.73-WiFi-OFF-microSD.zip` on a computer. Copy the entire `disc-custom-firmware-installer` folder to the top level of the card. Do not use FiiO's stock firmware update menu.
3. Open the folder in the player's File Browser, select `app.json` and install **Disc CFW Installer**. Follow the guide to check the displayed MainOS hash before confirming. Keep the card inserted and power stable through both reboots.

## Verify the files

The installer ZIP and the MainOS image have different checksums. The first identifies the archive on your computer. Check the second on the player's confirmation screen.

| File | SHA-256 |
| --- | --- |
| Installer ZIP | `8515b9e2dd06e310d3e9efe8cc7a7831bd5b461802701cfc104020127383cdc9` |
| MainOS image | `85d75b456c23fdfb5498ef2012854fa5f12f3689cf2024749ddc5b173cd78fc5` |

To verify the archive from the repository root on Linux, run

```sh
(cd installer && sha256sum -c FiiO-DISC-V2.73-WiFi-OFF-microSD.zip.sha256)
```

## Source and tests

[BUILD.md](BUILD.md) explains the filesystem modification, build inputs and nine host tests. [wifi_off.py](wifi_off.py) builds the modified MainOS image, [test_image.py](test_image.py) exercises it, and [startup-scripts.diff](startup-scripts.diff) shows the shell changes. The Wi-Fi block applies to the stock player software. It cannot guarantee radio silence during early boot, recovery or privileged third-party software use.

The ZIP bundles the unmodified [Disc Custom Firmware Installer v0.3.0](https://github.com/linuxct/snowsky-disc-custom-firmware-installer-applet/releases/tag/v0.3.0) and its matching recovery image. The `DISC273-reference` folder inside the archive contains the installer source, AGPL-3.0 license, version-specific documentation and provenance. The installer license does not cover FiiO firmware.
