# Changelog

## 1.0.1 (2026-12-22)

- The factory calibration of the speakers is found again on a freshly installed system. It is copied once from the
  partition `persist`; if the fingerprint service had `persist` mounted already, the kernel refused the second mount and
  the speakers stayed without calibration and at gain 10 instead of 17 (about 6.5 dB quieter, also on speakerphone).
  `debugfs` now reads the file in that case, as the vibration motor and the sensors already do. New dependency:
  `e2fsprogs-extra`. Installations that already had the copy were not affected.

## 1.0.0 (2026-12-18)

First release as a separate repository. The audio services moved out of the device package
(`device-google-oriole`, package release r71) and the package `klang-google-oriole` (r3), and were translated
to English: code comments, log messages, file, service and function names, PulseAudio names. Behaviour is unchanged
(the compiled helpers are byte-identical in their machine code, the scripts differ only in names and texts).

Renamed:

| Old | New |
|---|---|
| `oriole-klang` (`/usr/lib/oriole/klang/oriole-klang`), `oriole-klang.service` | `oriole-speaker-tuning` (`/usr/lib/oriole-audio/oriole-speaker-tuning`), `oriole-speaker-tuning.service` |
| `sprache.py` (`/usr/lib/oriole/klang/sprache.py`) | `voice_tuning.py` (`/usr/lib/oriole-audio/voice_tuning.py`) |
| `class Sprachmodul`, `HOERER`, `LAUTSPRECHER`, `steuerkanal` | `class VoiceModule`, `EARPIECE`, `SPEAKER`, `control_channel` |
| `/usr/lib/oriole/klang/sprache/` | `/usr/lib/oriole-audio/voice/` |
| `/usr/lib/oriole/klang/root`, `KLANG_WURZEL` | `/usr/lib/oriole-audio/android`, `ORIOLE_AUDIO_ANDROID` |
| `/usr/libexec/oriole-audio` | `/usr/lib/oriole-audio/oriole-audio` |
| `/run/oriole-audio-bereit` | `/run/oriole-audio-ready` |
| PulseAudio mappings `lautsprecher`, `mikrofon` | `speaker`, `microphone` |
| PulseAudio profiles `output:lautsprecher+input:mikrofon`, `output:lautsprecher` | `output:speaker+input:microphone`, `output:speaker` |
| sink `alsa_output.platform-sound-aoc.lautsprecher` | `alsa_output.platform-sound-aoc.speaker` |
| `oriole-klang dienst`, `oriole-klang einmal` | `oriole-speaker-tuning service`, `oriole-speaker-tuning once` |
| `tools/audio/waves/bau.sh` | `tools/waves/build.sh` |
| `tools/audio/waves/waves.c`, `tools/audio/sprache/fvsam.c` | `tools/waves/waves.c`, `tools/voice/fvsam.c` |

Packages that import the old module (the call services) have to use `voice_tuning` / `VoiceModule` from
`/usr/lib/oriole-audio` and the new PulseAudio names.
