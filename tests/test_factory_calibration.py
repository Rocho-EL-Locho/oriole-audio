#!/usr/bin/python3
# Tests for copying the speaker calibration out of persist (function fetch_cal of src/oriole-audio), without hardware and without root:
# persist is a small ext4 image, "mount" is replaced
import os
import shutil
import stat
import struct
import subprocess
import tempfile
import unittest

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src', 'oriole-audio')
DATA = struct.pack('<12I', 7819, 1, 7820, 30, 17, 0, 9287, 1, 9288, 30, 17, 0)
SBIN = os.environ['PATH'] + ':/usr/sbin:/sbin'


def read(path):
	with open(path, 'rb') as f:
		return f.read()


def function(name):
	lines, out = read(SCRIPT).decode().splitlines(), []
	for z in lines[lines.index(name + '() {'):]:
		out.append(z)
		if z == '}':
			return '\n'.join(out)


@unittest.skipUnless(shutil.which('mke2fs', path=SBIN) and shutil.which('debugfs', path=SBIN), 'needs e2fsprogs')
class FetchCalibration(unittest.TestCase):
	def setUp(self):
		self.d = tempfile.mkdtemp()
		self.addCleanup(shutil.rmtree, self.d)
		self.persist, self.cal = self.d + '/persist.img', self.d + '/state/speaker.cal'

	def image(self, data):
		os.makedirs(self.d + '/tree/audio')
		if data is not None:
			with open(self.d + '/tree/audio/speaker.cal', 'wb') as f:
				f.write(data)
		subprocess.run(['mke2fs', '-q', '-t', 'ext4', '-d', self.d + '/tree', self.persist, '4M'], check=True, env={'PATH': SBIN})

	def fetch(self, mount):
		os.makedirs(self.d + '/bin', exist_ok=True)
		for name, text in (('mount', mount), ('umount', 'rm -r "$1"/*')):
			p = '%s/bin/%s' % (self.d, name)
			with open(p, 'w') as f:
				f.write('#!/bin/sh\n%s\n' % text)
			os.chmod(p, 0o755)
		r = subprocess.run(['sh', '-uc', function('fetch_cal') + '\nfetch_cal'], capture_output=True, text=True, env={
			'PATH': self.d + '/bin:' + SBIN, 'CAL': self.cal, 'PERSIST': self.persist, 'TMPDIR': self.d})
		self.assertEqual([n for n in os.listdir(self.d) if n.startswith('tmp.')], [], 'temporary folder left behind')
		return r

	def test_persist_busy(self):
		"""mounted read-write by the fingerprint service: the kernel refuses the second mount (every boot from 2026-12-19 on)"""
		self.image(DATA)
		before = read(self.persist)
		self.fetch('echo "already mounted or mount point busy" >&2; exit 32')
		self.assertEqual(read(self.cal), DATA)
		self.assertEqual(stat.S_IMODE(os.stat(self.cal).st_mode), 0o644)
		self.assertEqual(read(self.persist), before, 'persist was written to')
		self.assertEqual(os.listdir(os.path.dirname(self.cal)), ['speaker.cal'])

	def test_mount_works(self):
		self.image(DATA)
		self.fetch('for m; do :; done; cp -r "%s/tree/." "$m"' % self.d)
		self.assertEqual(read(self.cal), DATA)

	def test_no_calibration(self):
		self.image(None)
		r = self.fetch('exit 32')
		self.assertFalse(os.path.exists(self.cal))
		self.assertIn('speaker.cal', r.stderr)

	def test_kept_copy(self):
		self.image(DATA)
		os.makedirs(os.path.dirname(self.cal))
		with open(self.cal, 'wb') as f:
			f.write(b'kept')
		self.fetch('echo mount must not run >&2; exit 32')
		self.assertEqual(read(self.cal), b'kept')


if __name__ == '__main__':
	unittest.main()
