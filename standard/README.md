# DISC V2.73 Standard · English and MonoFix 2

Start with the original V2.73 rootfs.squashfs (SHA-256 a6d97396d265c9df9ae7fcedc23df34fd1b1f7da30f2e0100f887380007f0073).
On Linux with Python 3.11+, squashfs-tools with LZO and Unicorn 2.1.4, run

```sh
python3 build.py rootfs.squashfs DISC273-StockWiFi.squashfs
unsquashfs -cat rootfs.squashfs usr/bin/mq_player > original
unsquashfs -cat DISC273-StockWiFi.squashfs usr/bin/mq_player > patched
python3 test_handoff.py original patched
python3 test_player.py patched
python3 test_english.py DISC273-StockWiFi.squashfs
```

The builder verifies the original image and reads back every entry after applying only the English UI and mono playback changes. The stock network drivers, services, settings and commands remain intact. Read INSTALL.txt before flashing.
