# Build notes for the helpers

Both helpers load Google's libraries from Android's `/vendor` and run in a small bionic environment, so they are built
for Android's linker without the NDK (`clang`, `lld`; the target is `aarch64-linux-android37`). The outputs go into a
private package together with the proprietary files; nothing built here belongs into this repository.

## waves (speaker tuning)

```
tools/waves/build.sh <bionic root> [source.c]      # default source: tools/waves/waves.c, result: <bionic root>/waves
```

`<bionic root>` is the directory later installed as `/usr/lib/oriole-audio/android` (see the main README for what it
contains). `waves` takes `<volume 0..1> <rotation 0|90|180|270> <output device> <audio mode> [bypass]` and writes the
coefficient block to stdout; `oriole-speaker-tuning` runs it chrooted into that root.

## fvsam (voice tuning data)

`fvsam.c` is built the same way, into a root that additionally has Android's `libfvsam_prm_parser.so` in `vendor/lib64/`
and the `*.dat` files in `vendor/etc/aoc/`:

```
tools/waves/build.sh <root> tools/voice/fvsam.c
```

It writes one file per device and bandwidth (`FVS1` header, transmit and receive tuning, volume table). They are generated
with `qemu-aarch64` on a PC (device 0 = earpiece, 32 = speaker, 67 and 68 = Bluetooth with and without the headset's own
noise suppression; bandwidth 8000, 16000, 32000 and 48000):

```
for g in 0 32 67 68; do for r in 8000 16000 32000 48000; do
	qemu-aarch64 -L <root> -E LD_LIBRARY_PATH=/system/lib64:/vendor/lib64 <root>/fvsam $g $r > voice/$g-$r.bin
done; done
```

The `voice/` directory is installed as `/usr/lib/oriole-audio/voice/`.
