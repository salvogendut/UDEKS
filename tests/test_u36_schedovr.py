# SPDX-License-Identifier: GPL-3.0-or-later
import hashlib
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from u36_schedovr import pack, scheduler_file


class SecondaryROM(unittest.TestCase):
    def test_decoded_stream_is_exact_prg_body(self):
        disk = (ROOT / 'build/udeks.d64').read_bytes()
        prg = scheduler_file(disk)
        stream, constants = pack(prg)
        self.assertIn('U36_LOAD = $1200', constants)
        output = bytearray()
        position = 0
        while stream[position]:
            token = stream[position]
            position += 1
            if token & 0x80:
                distance = int.from_bytes(stream[position:position + 2], 'little')
                self.assertTrue(0 < distance <= len(output))
                position += 2
                for _ in range((token & 0x7f) + 3):
                    output.append(output[-distance])
            else:
                output.extend(stream[position:position + token])
                position += token
        self.assertEqual(position + 1, len(stream))
        self.assertEqual(output, prg[2:])

    def test_published_rom_and_three_standard_disks_are_a_matching_set(self):
        rom = (ROOT / 'build/udeks-schedovr.rom').read_bytes()
        self.assertEqual(rom[6:10], b'\x02CBM')
        self.assertEqual(rom[0], 0x4c)  # executable cold-start jump
        for fmt in ('d64', 'd71', 'd81'):
            with self.subTest(fmt=fmt):
                image = (ROOT / f'build/udeks.{fmt}').read_bytes()
                prg = scheduler_file(image)
                key = hashlib.sha256(b'U36 SCHEDOVR v1\0' + prg).digest()[:4]
                self.assertEqual(rom[10:14], key)
                self.assertIn(key, image[256:1280])  # native stage 1
                stream, _ = pack(prg)
                self.assertIn(stream, rom[:0x7f00])

    def test_fingerprint_covers_contents_and_invalid_bounds_are_rejected(self):
        prg = bytes.fromhex('001201020304')
        self.assertNotEqual(pack(prg)[1], pack(prg[:-1] + b'X')[1])
        for bad in (b'', b'\x00\x12', b'\xff\x0fX', b'\xff\xfeXX'):
            with self.assertRaisesRegex(ValueError, 'bounds'):
                pack(bad)
