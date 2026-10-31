#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Package optional surface service/xwave without replacing standard programs."""
import hashlib
from itertools import permutations
import json
from pathlib import Path
from add_disk_apps import add_apps, directory_names
from native_app_layout import ADMISSION_ORDER, fitting_allocations

ROOT = Path(__file__).resolve().parents[1]


def coexistence(programs):
    results = []
    for order in permutations(programs):
        occupied = set()
        placed = {}
        for name in order:
            ordinary = fitting_allocations(programs[name])
            slot = next((s for s in ADMISSION_ORDER if s in ordinary and s not in occupied), None)
            if slot is not None:
                occupied.add(slot); placed[name] = [slot]
            elif 3 in fitting_allocations(programs[name], joined=True) and not occupied & {3, 4}:
                occupied.update((3, 4)); placed[name] = [3, 4]
            else:
                raise ValueError('surface app capacity conflict: ' + ' '.join(order))
        results.append({'order': order, 'allocations': placed})
    return results


def main():
    out = ROOT / 'build/engine-surface/demo'
    out.mkdir(parents=True, exist_ok=True)
    paths = {'SURFENG': ROOT/'build/engine-surface/server/SURFENG.BIN',
             'XWAVEIPC': ROOT/'build/engine-surface/client/XWAVEIPC.BIN',
             'ENGTEST': ROOT/'build/engine/client/ENGTEST.BIN'}
    programs = {name: path.read_bytes() for name, path in paths.items()}
    if 5 not in fitting_allocations(programs['SURFENG']):
        raise ValueError('surface server must fit ordinary slot 5')
    if 3 not in fitting_allocations(programs['XWAVEIPC'], joined=True):
        raise ValueError('surface client must fit existing joined slot 3/4')
    digest = lambda b: hashlib.sha256(b).hexdigest()
    report = {'scope': 'opt-in surface programs; unchanged kernel and default xwave',
              'programs': {n: {'sha256': digest(b), 'file': len(b),
                              'image': int.from_bytes(b[10:12], 'little'),
                              'bss': int.from_bytes(b[12:14], 'little'),
                              'ordinary': fitting_allocations(b),
                              'joined': fitting_allocations(b, joined=True)} for n, b in programs.items()},
              'launch_orders': coexistence({n: programs[n] for n in ('SURFENG','XWAVEIPC')} |
                                          {'XDRAW': (ROOT/'build/user/xdraw.udx').read_bytes()}),
              'limits': 'xwaveipc borrows slots 3/4; surfeng uses 5; only a slot-6 peer fits. Close xwaveipc before engtest --stop.',
              'disks': {}}
    for fmt in ('d71', 'd81'):
        original = (ROOT/f'build/boot/udeks.{fmt}').read_bytes()
        result = add_apps(original, [(n+'.BIN', b) for n, b in programs.items()])
        assert directory_names(result) == directory_names(original) | {n.encode()+b'.BIN' for n in programs}
        path = out/f'udeks-surface.{fmt}'
        path.write_bytes(result)
        report['disks'][fmt] = {'source_sha256': digest(original), 'sha256': digest(result)}
    (out/'manifest.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
