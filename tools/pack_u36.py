#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Pack the ordinary D64 primary loader and its staged RAM image for U36."""
import argparse
from collections import defaultdict, deque
from pathlib import Path

from build_d71 import D64_SIZE, PAYLOAD_BLOCKS, boot_locations, sector_offset


def compress(data):
    """Literal token 1..127, or match length 3..130 plus a 16-bit distance."""
    positions = defaultdict(lambda: deque(maxlen=32))
    stream = bytearray()
    literals = bytearray()

    def flush():
        if literals:
            stream.append(len(literals))
            stream.extend(literals)
            literals.clear()

    cursor = 0
    while cursor < len(data):
        best = distance = 0
        key = data[cursor:cursor + 3]
        if len(key) == 3:
            for prev in reversed(positions[key]):
                length = 3
                limit = min(130, len(data) - cursor)
                while length < limit and data[prev + length] == data[cursor + length]:
                    length += 1
                if length > best:
                    best, distance = length, cursor - prev
                if length == limit:
                    break
        if best >= 4:
            flush()
            stream.append(0x80 | (best - 3))
            stream.extend(distance.to_bytes(2, 'little'))
        else:
            best = 1
            literals.append(data[cursor])
            if len(literals) == 127:
                flush()
        for index in range(cursor, cursor + best):
            positions[data[index:index + 3]].append(index)
        cursor += best
    flush()
    stream.append(0)
    return stream


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('disk', type=Path)
    parser.add_argument('sector', type=Path)
    parser.add_argument('stream', type=Path)
    args = parser.parse_args()
    disk = args.disk.read_bytes()
    if len(disk) != D64_SIZE:
        parser.error('expected the stock UDEKS D64')
    blocks = []
    for track, sector in boot_locations(1 + PAYLOAD_BLOCKS):
        start = sector_offset(track, sector)
        blocks.append(disk[start:start + 256])
    if not blocks[0].startswith(b'CBM\x00\x1c\x00' + bytes([PAYLOAD_BLOCKS]) + b'UDEKS\x00\x00'):
        parser.error('boot header differs from the stage-0 entry contract')
    data = b''.join(blocks[1:])
    stream = compress(data)
    args.sector.write_bytes(blocks[0])
    args.stream.write_bytes(stream)
    print(f'U36 primary payload: {len(data)} bytes in {len(stream)} packed bytes')


if __name__ == '__main__':
    main()
