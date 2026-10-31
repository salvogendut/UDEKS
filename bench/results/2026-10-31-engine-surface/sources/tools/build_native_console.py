#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Build an independent cooperative console probe; no kernel/map imports.

The SDK has private arguments, canonical foreground stdin, prompt-safe output,
bounded sleep and task-owned mounted-file I/O. No private kernel-map imports.
"""
import argparse
import json
from pathlib import Path
import re
import subprocess

from build_graphical_example import check_native_capacity
from gen_capability_imports import map_exports
from native_app_layout import fitting_allocations
from o65_to_udex import pack_o65

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,default=ROOT/'user/examples/ticker.c')
    parser.add_argument('--name',default='TICKER')
    parser.add_argument('--counted-output-only',action='store_true',help='omit text/byte convenience output wrappers')
    parser.add_argument('--static-locals',action='store_true',help='private static locals for nonrecursive programs')
    parser.add_argument('--no-output',action='store_true',help='omit unused console output from a silent service runtime')
    parser.add_argument('--output',type=Path,default=ROOT/'build/native-console/ticker')
    parser.add_argument('--export',action='append',default=[],dest='exports')
    args=parser.parse_args()
    name=args.name.upper()
    if not re.fullmatch(r'[A-Z0-9_-]{1,12}',name): parser.error('invalid executable name')
    if any(not re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]*',n) for n in args.exports):
        parser.error('invalid export')
    out=args.output.resolve(); out.mkdir(parents=True,exist_ok=True)
    (out/(name+'.BIN')).unlink(missing_ok=True)
    def run(*cmd): subprocess.run(cmd,cwd=ROOT,check=True)
    objects=[]
    for label,source in (('program',args.source),('runtime',ROOT/'user/lib/native_console.c'),
                         ('input',ROOT/'user/lib/native_input.c'),
                         ('files',ROOT/'user/lib/native_files.c'),
                         ('ipc',ROOT/'user/lib/native_ipc.c'),
                         ('engine',ROOT/'user/lib/native_engine.c')):
        run('cc65','-t','none','--cpu','6502','--standard','c99','-Os',
            *(['--static-locals'] if args.static_locals else []),
            *(['-DUDEKS_NATIVE_COUNTED_OUTPUT_ONLY'] if args.counted_output_only and label=='runtime' else []),
            *(['-DUDEKS_NATIVE_NO_OUTPUT'] if args.no_output and label=='runtime' else []),
            '-I','user/include','-I','include','-o',str(out/(label+'.s')),str(source.resolve()))
        run('ca65','--cpu','6502','-o',str(out/(label+'.o')),str(out/(label+'.s')))
        objects.append(str(out/(label+'.o')))
    # Optional members add no bytes to programs that never use their API.
    archive=out/'runtime.lib'
    archive.unlink(missing_ok=True)
    run('ar65','a',str(archive),*objects[1:])
    run('ca65','--cpu','6502','-I','src/8502','-o',str(out/'entry.o'),'user/lib/native_console_entry.s')
    options=[p for symbol in dict.fromkeys(['_udeks_program_entry',*args.exports]) for p in ('-u',symbol)]
    run('cl65','-t','none','--cpu','6502','-C','cfg/8502-reloc-app.cfg',*options,
        '-m',str(out/'program.map'),'-o',str(out/'program.o65'),str(out/'entry.o'),objects[0],str(archive))
    entry=map_exports((out/'program.map').read_text())['_udeks_program_entry'][0]
    image=pack_o65((out/'program.o65').read_bytes(),entry)
    check_native_capacity(image)
    (out/(name+'.BIN')).write_bytes(image)
    size,bss=(int.from_bytes(image[n:n+2],'little') for n in (10,12))
    result=dict(file=len(image),image=size,bss=bss,fits=fitting_allocations(image),
                joined_fits=fitting_allocations(image,joined=True),resident_bytes=0,
                scope='native arguments/streams/sleep/foreground stdin/task-owned mounted-file I/O')
    (out/'layout.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__': main()
