#!/usr/bin/python3
# Tests for voice_tuning (packet and table building) and oriole-speaker-tuning (volume parsing, rotation map), without hardware
import importlib.machinery
import importlib.util
import os
import struct
import sys
import tempfile
import unittest

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src')
sys.path.insert(0, SRC)
import voice_tuning as v  # noqa: E402

loader = importlib.machinery.SourceFileLoader('speaker_tuning', os.path.join(SRC, 'oriole-speaker-tuning'))
st = importlib.util.module_from_spec(importlib.util.spec_from_loader('speaker_tuning', loader))
loader.exec_module(st)


def voice_file(tx=b'T' * 5, rx=b'R' * 7, tab=b'B' * 9, count=7, extra=0x55, magic=b'FVS1'):
	return struct.pack('<4s6I', magic, len(tx), len(rx), len(tab), count, extra, 31) + tx + rx + tab


class Recorder(v.VoiceModule):
	def __init__(self):
		super().__init__()
		self.sent = []

	def command(self, number, rest, data=None):
		self.sent.append((number, rest, data))


class ReadData(unittest.TestCase):
	def setUp(self):
		self.dir = tempfile.TemporaryDirectory()
		self.old, v.DATA_DIR = v.DATA_DIR, self.dir.name

	def tearDown(self):
		v.DATA_DIR = self.old
		self.dir.cleanup()

	def write(self, name, data):
		with open(os.path.join(self.dir.name, name), 'wb') as f:
			f.write(data)

	def test_split(self):
		self.write('0-16000.bin', voice_file())
		self.assertEqual(v.VoiceModule.read_data(0, 16000), (b'T' * 5, b'R' * 7, b'B' * 9, 7, 0x55))

	def test_rejects_bad_magic_length_and_steps(self):
		self.write('0-8000.bin', voice_file(magic=b'XXXX'))
		self.write('0-16000.bin', voice_file() + b'x')
		self.write('0-32000.bin', voice_file(count=6))
		for rate in (8000, 16000, 32000):
			with self.assertRaises(OSError):
				v.VoiceModule.read_data(0, rate)


class Packets(unittest.TestCase):
	def test_set_param(self):
		m = Recorder()
		m.set_param(v.FORTE, v.LEVEL, 3)
		self.assertEqual(m.sent, [(0xD1, struct.pack('<BBII', 19, 3, 0x12, 3), None)])

	def test_set_level_is_clamped(self):
		m = Recorder()
		m.set_level(-5)
		m.set_level(99)
		self.assertEqual([struct.unpack('<BBII', s[1])[3] for s in m.sent], [0, 6])

	def test_send_set_wraps_data(self):
		m = Recorder()
		m.send_set(b'abcd')
		number, rest, data = m.sent[0]
		self.assertEqual(number, 0xD2)
		self.assertEqual(rest, struct.pack('<BBIII', 19, 3, 0, 0, len(data)))
		self.assertEqual(data, struct.pack('<HHII', 2, 16, 0x10, 4) + b'abcd')

	def test_configure_sequence(self):
		m = Recorder()
		m.read_data = lambda device, rate: (b'TX', b'RX', b'TABLE', 7, 9)
		m.configure(v.SPEAKER, 16000, 4)
		# MCPS full power, process info, tx set, rx set, volume table, level; no switch back (16 kHz, three microphones)
		self.assertEqual(len(m.sent), 6)
		self.assertEqual(m.sent[0][1], struct.pack('<BBII', 19, 31, 0, 0))
		info = m.sent[1][2]
		self.assertEqual(info[:12], struct.pack('<HHII', 0, 0x20, 0x10, 0x14))
		self.assertEqual(struct.unpack_from('<H', info, 0x12)[0], 16000)
		self.assertEqual(struct.unpack_from('<H', info, 0x18)[0], 3)
		self.assertEqual(len(info), 32)
		self.assertEqual(m.sent[4][2], struct.pack('<HHIIII', 0, 5 + 0x14, 0x11, 5 + 8, 7, 9) + b'TABLE')
		self.assertEqual(struct.unpack('<BBII', m.sent[5][1])[2:], (0x12, 4))

	def test_configure_low_rate_switches_mcps_back(self):
		m = Recorder()
		m.read_data = lambda device, rate: (b'', b'', b'', 7, 0)
		m.configure(v.EARPIECE, 8000, 0)
		self.assertEqual(len(m.sent), 7)
		self.assertEqual(m.sent[-1][1], struct.pack('<BBII', 19, 31, 1, 0))

	def test_configure_wide_band_with_three_mics_keeps_full_power(self):
		m = Recorder()
		m.read_data = lambda device, rate: (b'', b'', b'', 7, 0)
		m.configure(v.SPEAKER, 32000, 0)
		self.assertEqual(struct.unpack('<BBII', m.sent[-1][1])[2:], (0x12, 0))


class SpeakerTuning(unittest.TestCase):
	def test_rotation_map(self):
		self.assertEqual(st.Rotation.ANDROID[1], 270)
		self.assertEqual(st.Rotation.ANDROID[3], 90)
		self.assertEqual(st.Rotation.ANDROID[0], st.Rotation.ANDROID[4])

	def test_volume_read(self):
		class Proc:
			def communicate(self):
				return ('Volume: front-left: 65536 / 100% / 0.00 dB,   front-right: 32768 / 50% / -6.02 dB\n'
					'        balance 0.00\n', None)
		vol = st.Volume(lambda: None)
		vol.pactl = lambda *a, **k: Proc()
		self.assertEqual(vol.read(), 1.0)

	def test_volume_read_quiet_and_muted(self):
		vol = st.Volume(lambda: None)
		out = ['Volume: front-left: 1 / 50% / -6.02 dB,   front-right: 1 / 0% / -inf dB\n']
		vol.pactl = lambda *a, **k: type('P', (), {'communicate': lambda s: (out[0], None)})()
		self.assertAlmostEqual(vol.read(), 0.5, places=2)
		out[0] = 'Volume: front-left: 0 / 0% / -inf dB,   front-right: 0 / 0% / -inf dB\n'
		self.assertEqual(vol.read(), 0.0)


if __name__ == '__main__':
	unittest.main()
