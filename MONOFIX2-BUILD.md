# DISC V2.73 MonoFix2 build

Read MONOFIX2-INSTALL.txt before considering a firmware write. A DISC owner confirmed that the affected 16 kHz mono MP3 played normally after installing MonoFix 2. A stereo copy of the affected file can avoid a firmware change.

## Changes

MonoFix corrected the sample rate in the decoder. A hardware test then showed slow playback on wired and Bluetooth outputs. The initial computer check stopped at the decoder and missed the later channel conversion.

MonoFix2 keeps that decoder and changes the two local playback paths in mq_player. When a 32-bit PCM stream comes from a mono track up to 32 kHz with explicit upsampling, the player now describes the two decoded channels correctly. The file's original channel metadata stays intact. The additional instructions fit in the existing zero padding at the end of the first load segment. Both segment addresses, permissions and the overall file size are unchanged.

## Build and checks

Use the exact English MainOS from ENGLISH-BUILD.md, Linux, Python 3.11+, squashfs-tools with LZO and Unicorn 2.1.4. For packaging, place the original verified Wi-Fi-off installer ZIP described in ENGLISH-BUILD.md under installer/.

```sh
python3 pcm_handoff.py DISC273-English.squashfs DISC273-MonoFix2.squashfs
unsquashfs -d before DISC273-English.squashfs
unsquashfs -d after DISC273-MonoFix2.squashfs
python3 test_handoff.py before/usr/bin/mq_player after/usr/bin/mq_player
python3 test_player.py after/usr/bin/mq_player
python3 test_image.py DISC273-MonoFix2.squashfs
python3 test_menu.py DISC273-MonoFix2.squashfs
python3 test_english.py DISC273-MonoFix2.squashfs
python3 pack_menu.py --mono DISC273-MonoFix2.squashfs
```

The handoff test emulates the player code with simulated device limits, thread creation, system calls and decoder entry points. It checks 144 comparisons across two entry paths, nine rates, mono and stereo and four output configurations. The separate pipeline probe runs the firmware's decoder and optional second conversion with the parameters observed during those tests. Use a local 16 kHz mono MP3 of your own and fresh output filenames. The output is signed little-endian 32-bit stereo PCM.

```sh
"$SDK_ROOT/toolchain/bin/mips-linux-gnu-gcc" -O2 -no-pie -Wl,--dynamic-linker=/lib/ld-linux-mipsn8.so.1 -I"$SDK_ROOT/third_party/fiio_decoder/include" pipeline.c -ldl -o pipeline
for rate in 44100 48000
do
  qemu-mipsel -cpu XBurstR2 -L "$PWD/after" -E LD_LIBRARY_PATH=/usr/lib:/lib ./pipeline example.mp3 "$rate.raw" RESAMPLE_FFMPEG "$rate" 2 "$rate"
done
```

The sample lasted 133.596 seconds natively. With the first MonoFix decoder and the old one-channel handoff, the 48 kHz test yielded 267.19 seconds. The new settings yielded 133.595 seconds at both 44.1 and 48 kHz. These tests do not exercise actual boot, flash writes, radio negotiation, DAC clocks, seeking or gapless transitions.

MainOS SHA-256 is `f901154e2747c663fea9043c4bb1f7dc2ca4b1774363a7edfc1e610b8f31f4f5`.
