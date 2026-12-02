#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare U36 and disk boot in a locally built 1986 with a real 1581."""
import argparse
from importlib import import_module
from pathlib import Path
import shlex
import subprocess
import tempfile

from build_d71 import PAYLOAD_BLOCKS, boot_locations
from build_d81 import sector_offset
from storage_shell_probe import console_address
from u36_vice_probe import ROOT, erase_primary, poison_secondary
from u36_schedovr import scheduler_file


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--emulator', type=Path, required=True)
    parser.add_argument('--roms', type=Path, required=True)
    parser.add_argument('--modes', nargs='+', choices=('schedovr', 'primary', 'disk', 'fallback', 'mismatch'),
                        default=('schedovr', 'disk', 'mismatch'))
    parser.add_argument('--columns', choices=('40', '80'), default='80')
    args = parser.parse_args()
    emulator = args.emulator.resolve()
    roms = args.roms.resolve()
    work = Path(tempfile.mkdtemp(dir=ROOT/'build/u36', prefix='1986-'))
    build = import_module('1986_input_smoke_build')
    flags = shlex.split(subprocess.check_output(['pkg-config', '--cflags', '--libs', 'sdl3'], text=True))
    runner = work/'smoke'
    subprocess.run(['cc', '-O3', '-std=gnu11', '-I'+str(emulator/'src'),
                    'tools/1986_u36_smoke.c', *build.emulator_sources(emulator),
                    *flags, '-lm', '-o', runner], check=True, cwd=ROOT)
    slots = build.slot_address(ROOT/'build/8502/udeks-scheduler-overlay.map')
    image = (ROOT/'build/boot/udeks.d81').read_bytes()
    directory = ROOT/'build/u36'
    secondary = work/'SCHEDOVR'
    secondary.write_bytes(scheduler_file(image))
    for name in args.modes:
        source = image
        primary = work/(name+'-primary.bin')
        with primary.open('wb') as output:
            for track, sector in list(boot_locations(1 + PAYLOAD_BLOCKS))[1:]:
                address = sector_offset(track, sector)
                output.write(source[address:address + 256])
        disk = work/(name+'.d81')
        rom = '-'
        if name == 'primary':
            source = erase_primary(source, sector_offset)
            rom = directory/'udeks-u36.rom'
        elif name == 'schedovr':
            source = poison_secondary(source)
            rom = ROOT/'build/boot/udeks-schedovr.rom'
        elif name == 'mismatch':
            stale = bytearray((ROOT/'build/boot/udeks-schedovr.rom').read_bytes())
            stale[10] ^= 0xff
            stale[14] = 0x02  # JAM if the disk ever calls the mismatched ROM
            rom = work/'mismatch.rom'
            rom.write_bytes(stale)
        disk.write_bytes(source)
        print(f'{name} boot in {work}', flush=True)
        subprocess.run([runner, roms, roms/'dos1581.bin', disk, slots,
                        str(console_address()), rom, primary, secondary, name, args.columns], check=True, timeout=600)


if __name__ == '__main__':
    main()
