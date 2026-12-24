# DISC V2.73 MonoFix

This optional build is based on the English V2.73 image. Only `usr/lib/libfiio_decoder.so` changes. The installer and recovery retain their v0.3.0 contents. Read MONOFIX-INSTALL.txt before considering a firmware write.

## Diagnosis

The V2.73 player selects `RESAMPLE_FFMPEG` for 16 kHz audio on a 44.1–384 kHz output path and passes a target rate of 48 kHz to AudioCodecOpen. In the original decoder, the mono path used the source rate even with this explicit request. The player could therefore consume one second of audio in a third of a second.

The changes are contained in `mono_fix.py`, with hashes for the exact input image and the input and output library. The first change lets mono streams up to 32 kHz follow the existing requested rate. Native requests keep their original rate. The second defers fetching the next packet while the upsampler has output to drain. This addresses premature end-of-file on short WAVs. The buffering change also applies to other streams converted to a higher rate. The code does not change the player, DAC driver, Bluetooth firmware or metadata.

## Rebuild

Use the versions of Python and squashfs-tools in BUILD.md. Start from the exact English image in ENGLISH-BUILD.md, or build it with the first command. The last command expects the original verified Wi-Fi-off installer template described in ENGLISH-BUILD.md in the installer subdirectory.

```sh
python3 wifi_off.py --english rootfs.squashfs DISC273-English.squashfs
python3 mono_fix.py DISC273-English.squashfs DISC273-MonoFix.squashfs
python3 test_image.py DISC273-MonoFix.squashfs
python3 test_menu.py DISC273-MonoFix.squashfs
python3 test_english.py DISC273-MonoFix.squashfs
python3 pack_menu.py --mono DISC273-MonoFix.squashfs
```

## Verification

Use Unicorn 2.1.4, the DISC SDK toolchain, the SDK decoder header, and QEMU user-mode MIPS with XBurstR2 support. The player test emulates the two sample selection routines and both the initial and next-track decoder open paths using a simulated output device. The probe loads the actual decoder library and reads 65,536-byte blocks like the stock player. Use a local mono MP3 of your own for the comparison. The test writes raw stereo signed 32-bit little-endian audio in the current directory.

```sh
unsquashfs -d before DISC273-English.squashfs
unsquashfs -d after DISC273-MonoFix.squashfs
python3 test_player.py after/usr/bin/mq_player
"$SDK_ROOT/toolchain/bin/mips-linux-gnu-gcc" -O2 -no-pie -Wl,--dynamic-linker=/lib/ld-linux-mipsn8.so.1 \
  -I"$SDK_ROOT/third_party/fiio_decoder/include" decoder_probe.c -ldl -o probe
for root in before after
do
  qemu-mipsel -cpu XBurstR2 -L "$PWD/$root" -E LD_LIBRARY_PATH=/usr/lib:/lib ./probe \
    "$PWD/example.mp3" "$root.raw" RESAMPLE_FFMPEG 48000
done
```

For the 16 kHz mono example tested, the original library emitted 2,137,536 stereo frames, which last 44.532 seconds at 48 kHz. The modified library emitted 6,412,560 frames, or 133.595 seconds. The native file duration is 133.596 seconds. Comparing at the original sampling points showed no pitch or timing drift. The resampler leaves a small end difference, about 1 ms on this track. In a short 8 kHz WAV check it was about 2 ms.

Short WAV, FLAC and MP3 comparisons included mono and stereo, explicit rate conversion and unconverted playback. Standard 44.1 and 48 kHz stereo checks gave byte-identical decoded output. The filesystem is read back after packing and compared against the complete expected file tree. The MainOS SHA-256 is `18e54ff4ae9efa7a1bdf5a3b9149e2a0a7306741ec33ffd9809a64ea086d52a9`.

No physical boot, installation, headset, DAC, USB output or gapless transition was tested. The shared library also serves third-party callers. These checks cannot establish compatibility with every decoder mode or device.
