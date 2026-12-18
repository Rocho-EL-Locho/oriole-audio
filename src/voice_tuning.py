# SPDX-License-Identifier: GPL-3.0-or-later
"""Set up the AoC voice module (Fortemedia) for calls: tuning, volume table and volume step (Pixel 6, as root).

Sequence and layout follow Android's audio_fortemedia_aoc.so (update_voice_call, send_rx_tuning) and audio.platform.aoc.so
(aoc_send_voice_process_info, aoc_send_rtc_voice_tuning, aoc_send_voice_volume_table, aoc_set_voice_vol; reverse engineering
2026-12-17). Block 19 = ABLOCK_MODEM, component 3 = Fortemedia. Data: voice/<device>-<bandwidth>.bin, generated with fvsam.c from
Android's /vendor/etc/aoc/*.dat. The table has 7 steps (ro.config.vc_call_vol_steps), about 4.4 dB each.
"""
import errno
import os
import select
import struct
import time

DATA_DIR = "/usr/lib/oriole-audio/voice"
EARPIECE, SPEAKER = 0, 32               # device ID in HANDSET.dat and HANDSFREE.dat
# BLUETOOTH.dat: 67 if the headset does echo and noise suppression itself (AT+NREC=0), else 68 (remap_to_fvsam_dev)
BLUETOOTH, BLUETOOTH_NREC = 67, 68
MICS = {EARPIECE: 2, SPEAKER: 3, BLUETOOTH: 1, BLUETOOTH_NREC: 1}
STEPS = 7
RING, BLOCK, FORTE, MCPS = 0x4000, 19, 3, 31
PARAMETER, BULK = 0xD1, 0xD2            # CMD_AUDIO_OUTPUT_SET_PARAMETER(_BULK)
SET, TABLE, LEVEL = 0x10, 0x11, 0x12


def control_channel(timeout=1.5):
    """The channel can be opened only once: wait if the other service is sending (oriole-speaker-tuning, oriole-gespraech)"""
    end = time.monotonic() + timeout
    while True:
        try:
            return os.open("/dev/acd-audio_output_tuning", os.O_RDWR | os.O_NONBLOCK | os.O_CLOEXEC)
        except OSError as e:
            if e.errno != errno.EBUSY or time.monotonic() > end:
                raise
            time.sleep(0.005)


class VoiceModule:
    def __init__(self):
        self.counter = 0

    def command(self, number, rest, data=None):
        control = tx = None
        try:
            control = control_channel()
            try:
                while os.read(control, RING):   # discard old answers like the HAL
                    pass
            except BlockingIOError:
                pass
            if data is not None:
                tx = os.open("/dev/acd-audio_bulk_tx", os.O_WRONLY | os.O_NONBLOCK | os.O_CLOEXEC)
                if len(data) > RING or os.write(tx, data.ljust(RING, b"\0")) != RING:
                    raise OSError("ring does not accept the data")
            self.counter = (self.counter + 1) & 0xFF
            os.write(control, struct.pack("<BBHHh", 0, self.counter, 8 + len(rest), number, 0) + rest)
            end = time.monotonic() + 2
            while (timeout := end - time.monotonic()) > 0:
                if select.select([control], [], [], timeout)[0]:
                    a = os.read(control, RING)
                    if len(a) >= 8 and struct.unpack_from("<H", a, 4)[0] == number:
                        status = struct.unpack_from("<h", a, 6)[0]
                        if status:
                            raise OSError("AoC rejects command 0x%x: %d" % (number, status))
                        return
            raise OSError("AoC does not answer 0x%x" % number)
        finally:
            for fd in (control, tx):
                if fd is not None:
                    os.close(fd)

    def set_param(self, component, key, value):
        self.command(PARAMETER, struct.pack("<BBII", BLOCK, component, key, value))

    def send_bulk(self, data):
        self.command(BULK, struct.pack("<BBIII", BLOCK, FORTE, 0, 0, len(data)), data)

    def send_set(self, data):
        self.send_bulk(struct.pack("<HHII", 2, len(data) + 12, SET, len(data)) + data)

    @staticmethod
    def read_data(device, rate):
        with open("%s/%d-%d.bin" % (DATA_DIR, device, rate), "rb") as f:
            d = f.read()
        magic, tx, rx, tab, count, extra, _ = struct.unpack_from("<4s6I", d)
        if magic != b"FVS1" or len(d) != 28 + tx + rx + tab or count != STEPS:
            raise OSError("voice tuning %d-%d unusable" % (device, rate))
        o = 28
        return d[o:o + tx], d[o + tx:o + tx + rx], d[o + tx + rx:], count, extra

    def configure(self, device, rate, level):
        """everything Android sends at the start of a call and when switching between earpiece and speaker"""
        tx, rx, tab, count, extra = self.read_data(device, rate)
        self.set_param(MCPS, 0, 0)      # full processing power while reconfiguring
        # struct voice_process_info: u16 0, u16 length, u32 key 0x10, u32 data length, then only bandwidth and microphone count set
        info = bytearray(struct.pack("<HHII", 0, 0x20, 0x10, 0x14) + b"\xff" * 20)
        struct.pack_into("<H", info, 0x12, rate & 0xFFFF)
        struct.pack_into("<H", info, 0x18, MICS[device])
        self.send_bulk(bytes(info))
        self.send_set(tx)
        self.send_set(rx)
        self.send_bulk(struct.pack("<HHIIII", 0, len(tab) + 0x14, TABLE, len(tab) + 8, count, extra) + tab)
        self.set_level(level)
        if rate < 48000 and not (rate in (16000, 32000) and MICS[device] >= 3):
            self.set_param(MCPS, 1, 0)

    def set_level(self, n):
        self.set_param(FORTE, LEVEL, min(max(n, 0), STEPS - 1))
