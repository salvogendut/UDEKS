#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Build a SCHEDOVR function ROM stream and matching native boot disks."""
import argparse
import hashlib
from pathlib import Path

import build_d71
import build_d81
from build_storage import install_bootfs
from pack_u36 import compress


def geometry(image):
    if len(image) == build_d81.SIZE:
        return build_d81.sector_offset, 40, 3
    if len(image) in (build_d71.D64_SIZE, 2 * build_d71.D64_SIZE):
        return build_d71.sector_offset, 18, 1
    raise ValueError('unsupported system disk size')


def scheduler_entry(image):
    offset, track, sector = geometry(image)
    matches = [e for e in build_d81.entries(image, offset, track, sector)
               if e[3:19].rstrip(b'\xa0') == b'SCHEDOVR']
    if len(matches) != 1 or matches[0][0] != 0x82:
        raise ValueError('expected one closed SCHEDOVR PRG')
    return matches[0]


def scheduler_file(image):
    return build_d81.file_bytes(image, scheduler_entry(image), geometry(image)[0])


def pack(prg):
    address = int.from_bytes(prg[:2], 'little')
    end = address + len(prg) - 2
    if len(prg) <= 2 or not 0x1000 <= address < end <= 0xff00:
        raise ValueError('invalid bank-1 secondary bounds')
    # Include the loader ABI in the build fingerprint used by both sides.
    key = hashlib.sha256(b'U36 SCHEDOVR v1\0' + prg).digest()[:4]
    constants = ('.define U36_BUILD_KEY ' + ','.join(f'${n:02x}' for n in key)
                 + f'\nU36_LOAD = ${address:04x}\nU36_END = ${end:04x}\n')
    return compress(prg[2:]), constants


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('overlay', 'bootfs', 'stream', 'constants'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    # Disk packaging calls the same routine before writing its SCHEDOVR PRG.
    stream, constants = pack(install_bootfs(args.overlay.read_bytes(), args.bootfs.read_bytes()))
    args.stream.write_bytes(stream)
    args.constants.write_text(constants)


if __name__ == '__main__':
    main()
