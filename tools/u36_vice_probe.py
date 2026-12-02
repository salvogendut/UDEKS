#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Cold-boot U36 with its disk payload destroyed, then read a file through ush."""
import argparse
import os
from pathlib import Path
import tempfile
import time

from build_d71 import PAYLOAD_BLOCKS, boot_locations
from shadow_boot_probe import capture_blocks, launch_vice, terminate, wait_for_byte
from storage_shell_probe import byte, console_address, keyboard_queue_address, type_command
from task_waitpid_probe import scheduler_symbols
from vice_capture import choose_port
from u36_schedovr import geometry, scheduler_entry, scheduler_file

ROOT = Path(__file__).resolve().parents[1]


def erase_primary(data, offset):
    image = bytearray(data)
    for track, sector in boot_locations(1 + PAYLOAD_BLOCKS):
        start = offset(track, sector)
        image[start:start + 256] = bytes(256)
    return image


def poison_secondary(data):
    """Leave DOS links intact while destroying the entire PRG body on a copy."""
    image = bytearray(data)
    expected = scheduler_file(data)  # validates the file chain before writing
    offset = geometry(image)[0]
    track, sector = scheduler_entry(image)[1:3]
    while track:
        pos = offset(track, sector)
        track, sector = image[pos:pos + 2]
        size = 254 if track else sector - 1
        image[pos + 2:pos + 2 + size] = bytes([0xa5]) * size
    assert scheduler_file(image) == bytes([0xa5]) * len(expected)
    return image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--variant', choices=('primary', 'schedovr'), default='schedovr')
    parser.add_argument('--disk-format', choices=('d64', 'd71', 'd81'), default='d64')
    args = parser.parse_args()
    directory = ROOT / 'build/u36'
    work = Path(tempfile.mkdtemp(dir=directory, prefix='vice-'))
    disk = work / ('files.' + args.disk_format)
    image = (ROOT / 'build/boot' / ('udeks.' + args.disk_format)).read_bytes()
    drive = {'d64': '1541', 'd71': '1571', 'd81': '1581'}[args.disk_format]
    if args.variant == 'schedovr':
        disk.write_bytes(poison_secondary(image))
        rom = ROOT / 'build/boot/udeks-schedovr.rom'
    else:
        disk.write_bytes(erase_primary(image, geometry(image)[0]))
        rom = directory / 'udeks-u36.rom'
    port = choose_port()
    proc, master = launch_vice(disk, port, 'net.sf.VICE', (
        '-console', '-jamaction', '5', '-intfunc', '1', '-intfrom',
        str(rom), '-drive8truedrive', '-drive8type', drive
    ), log_path=work / 'vice.log')
    print(f'VICE work {work}, monitor {port}', flush=True)
    try:
        deadline = time.monotonic() + 120
        wait_for_byte(port, 0xf3e0, 2, deadline)
        slots = scheduler_symbols(ROOT / 'build/8502/udeks-scheduler-overlay.map')['_udeks_lifecycle_slots_private']
        wait_for_byte(port, slots + 1, 4, deadline)
        queue = keyboard_queue_address((ROOT / 'build/8502/udeks-8502.map').read_text(),
                                       (ROOT / 'build/8502/keyboard.s').read_text())
        count = byte(port, 0xf17e)
        type_command(port, queue, 'cat /hello', deadline)
        wait_for_byte(port, 0xf17e, (count + 1) % 256, deadline)
        wait_for_byte(port, slots + 1, 4, deadline)
        addr = console_address()
        cells, = capture_blocks(port, [(work / 'console.bin', addr, addr+0x557, 'kernel')])
        expected = (ROOT / 'bench/iec-directory/hello.txt').read_bytes().splitlines()[0]
        if expected not in cells or byte(port, 0xf17a):
            raise AssertionError(f'cat failed: {cells!r}')
        print(f'PASS {args.variant} U36 cold boot, cat /hello: {expected.decode()}')
    finally:
        terminate(proc, port)
        os.close(master)


if __name__ == '__main__':
    main()
