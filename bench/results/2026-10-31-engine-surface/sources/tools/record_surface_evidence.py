#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Preserve successful surface demo qualification without ROM snapshots."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
SOURCES = (
    'user/services/engine/server.c', 'user/services/engine/protocol.h',
    'user/services/engine/surface.h', 'user/services/engine/surface_server.c',
    'user/lib/native_surface.c', 'user/lib/native_ipc.c', 'user/lib/native_console.c',
    'user/lib/graphics_ipc.s', 'user/lib/graphics_request.s', 'user/lib/wave_paths.c',
    'user/lib/native_console_entry.s', 'user/lib/native_graphics_entry.s',
    'user/bin/xwave_ipc.c', 'user/include/udeks/native_surface.h',
    'src/z80/worker.c', 'mk/engine.mk', 'tests/test_engine_surface.py',
    'tests/fixtures/surface_ipc.c', 'tools/build_native_console.py',
    'tools/build_graphical_example.py', 'tools/build_surface_demo.py',
    'tools/surface_vice_probe.py', 'tools/record_surface_evidence.py')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--d71', type=Path, required=True)
    p.add_argument('--d81', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    out = args.output.resolve()
    if out.exists(): p.error('refusing to replace an existing evidence directory')
    digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    demo = ROOT/'build/engine-surface/demo'
    manifest = json.loads((demo/'manifest.json').read_text())
    for fmt, source in (('d71', args.d71), ('d81', args.d81)):
        report = json.loads((source/'report.json').read_text())
        if report['format'] != fmt or report['disk_sha256'] != digest(demo/f'udeks-surface.{fmt}'):
            p.error('capture does not match current demo: '+fmt)
        for key, app in (('wave','XWAVEIPC'), ('server','SURFENG')):
            if report['program_sha256'][key] != manifest['programs'][app]['sha256']:
                p.error('program changed since run: '+app)
    base=json.loads((ROOT/'bench/results/2026-10-15-engine-service/manifest.json').read_text())
    kernel={name:digest(ROOT/'build/8502'/name) for name in base['kernel_sha256']}
    if kernel!=base['kernel_sha256']:raise ValueError('kernel differs from merged engine baseline')
    out.mkdir(parents=True)
    shutil.copytree(demo, out/'artifacts')
    for folder, stem, mapname in (('client','XWAVEIPC','xwave_ipc'),('server','SURFENG','program')):
        for src, dest in ((f'{stem}.BIN', f'{stem}.BIN'), (mapname+'.map', stem+'.map')):
            shutil.copyfile(ROOT/'build/engine-surface'/folder/src, out/'artifacts'/dest)
    shutil.copyfile(ROOT/'build/engine/client/ENGTEST.BIN',out/'artifacts/ENGTEST.BIN')
    shutil.copyfile(ROOT/'build/user/xdraw.udx',out/'artifacts/XDRAW.BIN')
    for fmt, source in (('d71',args.d71),('d81',args.d81)):
        target=out/('vice-'+fmt);target.mkdir()
        for item in source.iterdir():
            if item.suffix in ('.json','.png','.log','.bin') and item.name!='final-bank1.bin':
                shutil.copyfile(item,target/item.name)
    for name in SOURCES:
        target=out/'sources'/name;target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(ROOT/name,target)
    provenance={'base_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
                'branch':subprocess.check_output(['git','branch','--show-current'],cwd=ROOT,text=True).strip(),
                'kernel_sha256':kernel,'default_program_sha256':{
                    'ENGINE':digest(ROOT/'build/engine/server/ENGINE.BIN'),
                    'ENGTEST':digest(ROOT/'build/engine/client/ENGTEST.BIN'),
                    'XWAVE':digest(ROOT/'build/user/xwave.udx')},
                'source_sha256':{n:digest(ROOT/n) for n in SOURCES},
                'physical_c128':False,'native_1986':False}
    (out/'provenance.json').write_text(json.dumps(provenance,indent=2)+'\n')
    # README is maintained separately; captures and exact inputs are sealed.
    (out/'SHA256SUMS').write_text(''.join(digest(f)+'  '+str(f.relative_to(out))+'\n'
        for f in sorted(out.rglob('*')) if f.is_file()))
    print(out)


if __name__=='__main__':main()
