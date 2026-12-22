# oriole-audio

Audio services for the Google Pixel 6 (`google-oriole`) running Nura (formerly postmarketOS):
bring-up of the AoC sound card, the speaker tuning of Android's Waves MaxxAudio, the voice-call processing
of the AoC and the PulseAudio profile of the card.

Part of the unofficial [Pixel 6 port of Nura (formerly postmarketOS)](https://github.com/Rocho-EL-Locho/pixel6-nura-postmarketos-unofficial). Issues go to the main project.

> [!IMPORTANT]
> Code and text in this repository were written largely with AI (Claude). Nura and postmarketOS
> [do not accept AI-generated contributions](https://docs.nura.eco/policies-and-processes/development/ai-policy.html):
> do not submit anything from here to them, not even in parts or rewritten, and do not ask them for help with it.
> This is not an official project of Nura, postmarketOS or Google.

The code assumes the kernel and device tree of the port (the AoC character devices `/dev/acd-*`, the ALSA controls of the
CS35L41 amplifiers, the card id `googleaocsndcar`). It is of no use on other devices. The paths in the unit files assume
`PREFIX=/usr`.

## Components

**oriole-audio** (`oriole-audio.service`, one-shot) brings up the sound card: loads the AoC modules and firmware, waits
for the card, routes the mixer like Android's `mixer_paths.xml` (TDM slots, DSP sources, DRE, microphone route and
gain), loads Google's CSPL protection/tuning firmware into the CS35L41 amplifier DSPs, applies the factory calibration
(`persist/audio/speaker.cal`, copied once to `/var/lib/oriole/lautsprecher.cal`) and sets Android's amplifier gain (17 if both
amplifiers confirm the calibration, else 10). `journalctl -u oriole-audio` names both.
Afterwards it creates the marker `/run/oriole-audio-ready`; the udev rule hides the card from PulseAudio until then, so
nothing plays before the amplifiers are calibrated. Needs the package `firmware-google-oriole-audio` (not part of this
repository).

**oriole-speaker-tuning** (`oriole-speaker-tuning.service`) sends Android's speaker tuning to the AoC. The Waves module runs
in the AoC firmware but does nothing without coefficients and forgets them when the playback channel closes. The service
watches `/dev/snd` and, whenever a playback channel opens, the PulseAudio volume or the screen rotation changes, lets
Android's own library compute the coefficients (the helper `waves`, built from `tools/waves/waves.c`, runs in a small
bionic environment under `/usr/lib/oriole-audio/android`, chrooted and as `nobody`) and sends them to the AoC. Music and
calls use different tuning modes, like Android's `waves_config.ini`.
`oriole-speaker-tuning once [VOLUME [ROTATION [DEVICE [MODE [bypass]]]]]` sends one block by hand.

**voice_tuning.py** is a Python module for the voice processing (Fortemedia) of the AoC. It sends the tuning, the volume
table (7 steps) and the volume step the way Android's `audio_fortemedia_aoc.so` does at the start of a call and when
switching between earpiece, speaker and Bluetooth (`VoiceModule.configure`, `VoiceModule.set_level`). Used by
`oriole-speaker-tuning` (`control_channel`) and by the call services of the port.

**PulseAudio profile** (`config/`): `google-oriole-aoc.conf` maps the speaker (PCM 0) and the built-in microphone (PCM 8),
`91-oriole-pulse.rules` selects it and hides the card until `oriole-audio` is done, `90-oriole-48k.conf` sets the 48 kHz
sample rate and Android's recording fragment size.

## Private files

Android's tuning data and libraries are proprietary and are **not** part of this repository. They come from the factory
image of the phone (the `/vendor` partition of the Android 17 image, `CP3A.261005.002.A1`) and have to be packaged
privately:

- `/usr/lib/oriole-audio/android`: a small bionic root for the helper `waves` (`/system/bin/linker64`, `/system/lib64/` with
  the bionic libraries `libc.so`, `libm.so`, `libdl.so`, `libdl_android.so`, `liblog.so`, `ld-android.so`, `libc++.so`,
  `/vendor/lib64/libmahalcontroller.so` and `libAlgFx_HiFi3z.so`, `/vendor/etc/waves_preset.mps` and `waves_config.ini`)
  and the binary `/waves`, built with `tools/waves/build.sh`.
- `/usr/lib/oriole-audio/voice/<device>-<bandwidth>.bin`: voice tuning data, generated from Android's
  `/vendor/etc/aoc/*.dat` with `tools/voice/fvsam.c` (see [tools/README.md](tools/README.md)).

Without them `oriole-speaker-tuning` fails at its start and logs the missing files, and calls run unprocessed.

## Turning parts off

- Speaker tuning off (quieter, no bass, like before the tuning existed): `systemctl disable --now oriole-speaker-tuning`.
  The AoC forgets the tuning whenever the channel closes, so the service sends it on every open.
- Whole sound bring-up off: `systemctl disable --now oriole-audio` (no sound card routing; PulseAudio keeps the card
  hidden because the marker is missing).

## Installing

```
make check
make install DESTDIR=/path/to/package-root
```

Installed files:

| Source | Installed as |
|---|---|
| `src/oriole-audio` | `/usr/lib/oriole-audio/oriole-audio` |
| `src/oriole-speaker-tuning` | `/usr/lib/oriole-audio/oriole-speaker-tuning` |
| `src/voice_tuning.py` | `/usr/lib/oriole-audio/voice_tuning.py` |
| `systemd/*.service` | `/usr/lib/systemd/system/` (both enabled through `multi-user.target.wants`) |
| `config/google-oriole-aoc.conf` | `/usr/share/pulseaudio/alsa-mixer/profile-sets/google-oriole-aoc.conf` |
| `config/91-oriole-pulse.rules` | `/usr/lib/udev/rules.d/91-oriole-pulse.rules` |
| `config/90-oriole-48k.conf` | `/etc/pulse/daemon.conf.d/90-oriole-48k.conf` |

Runtime dependencies: `python3`, `setpriv`, `pulseaudio-utils` (`pactl`), `alsa-utils` (`amixer`, `aplay`), `e2fsprogs-extra` (`debugfs`), `udev`.

## Documentation

German, in the main project:

- [Speaker too quiet: Waves tuning, amplifier gain and calibration](https://github.com/Rocho-EL-Locho/pixel6-nura-postmarketos-unofficial/blob/main/docs/e/2026-12-17-lautsprecher-waves.md)
- [Call volume: volume table and steps](https://github.com/Rocho-EL-Locho/pixel6-nura-postmarketos-unofficial/blob/main/docs/telefonie/2026-12-17-gespraechslautstaerke.md)
- [Microphone: recording path of the AoC](https://github.com/Rocho-EL-Locho/pixel6-nura-postmarketos-unofficial/blob/main/docs/e/2026-12-15-mikrofon-plan.md)

## License

GPL-3.0-or-later, see `LICENSE`. The two C helpers carry their own SPDX header (`GPL-2.0`).
