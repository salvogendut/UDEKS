#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Opt-in surface desktop: real IPC, exact samples/paths and cached WM actions.

Keyboard events and test-only pointer getter injection drive normal OS paths;
this is not physical input or broad cancellation qualification.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
import time
from build_scheduler_overlay import map_segments
from gen_capability_imports import map_exports
from native_wave_probe import wave_paths
from native_worker_probe import expected_surface
from o65_to_udex import relocate_executable
from storage_shell_probe import sp, keyboard_queue_address, type_command
from task_waitpid_probe import scheduler_symbols
from vice_capture import choose_port
from xcalc_probe import bitmap_preview, pointer_test_scratch

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--format', choices=('d71', 'd81'), default='d81')
    args = parser.parse_args()
    out = ROOT/'build/engine-surface/vice'
    out.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix=args.format+'-', dir=out))
    source = ROOT/f'build/engine-surface/demo/udeks-surface.{args.format}'
    disk = work/('test.'+args.format)
    shutil.copyfile(source, disk)
    original = disk.read_bytes()
    text = (ROOT/'build/8502/udeks-8502.map').read_text()
    segments = map_segments(text); exports = map_exports(text)
    slots = scheduler_symbols(ROOT/'build/8502/udeks-scheduler-overlay.map')['_udeks_lifecycle_slots_private']
    queue = keyboard_queue_address(text, (ROOT/'build/8502/keyboard.s').read_text())
    scratch = pointer_test_scratch(text)
    maps = {'wave': map_exports((ROOT/'build/engine-surface/client/xwave_ipc.map').read_text()),
            'server': map_exports((ROOT/'build/engine-surface/server/program.map').read_text())}
    images = {'wave': (ROOT/'build/engine-surface/client/XWAVEIPC.BIN').read_bytes(),
              'server': (ROOT/'build/engine-surface/server/SURFENG.BIN').read_bytes()}
    port = choose_port()
    proc, master = sp.launch_vice(disk, port, 'net.sf.VICE',
        ('-console','-jamaction','5','-drive8truedrive','-drive8type',
         '1581' if args.format=='d81' else '1571'), log_path=work/'vice.log')
    print('Surface VICE:', work, flush=True)
    patched = []; records = []

    def read(tag, address, count=1, bank='kernel-flat'):
        return sp.capture_blocks(port, [(work/(tag+'.bin'),address,address+count-1,bank)])[0]

    def wait(test, label, seconds=180):
        deadline = time.monotonic()+seconds
        while not test():
            if proc.poll() is not None or time.monotonic()>deadline:
                raise AssertionError((label, work))
            time.sleep(.05)

    def prompt():
        wait(lambda: read('idle',0xf184)==b'\0' and read('root',slots+1,2)==b'\4\2','prompt')

    def command(line):
        prompt(); before=read('commands',0xf3d8)[0]
        type_command(port,queue,line,time.monotonic()+180)
        wait(lambda: read('commands',0xf3d8)[0]==(before+1)%256,'command accepted')
        prompt()
        if read('canary',0xf11b)!=b'\0': raise AssertionError('task canary')
        print('PASS',line,flush=True)

    def app(name, field, count=1):
        base,prefix=(0x2300,'_native_wave_') if name=='wave' else (0x8000,'_engine_server_')
        return read(name+'-'+field,base+maps[name][prefix+field][0]-0x1000,count,'worker')

    def guards():
        for name,base,limit,stack in (('wave',0x2300,0x4000,0x3f00),('server',0x8000,0x9000,0x8f00)):
            expected=relocate_executable(images[name],base,limit-base)[16:]
            if read(name+'-code',base,len(expected),'worker')!=expected: raise AssertionError(name+' code')
            for offset in (0,176):
                if read(name+'-guard'+str(offset),stack+offset,16,'worker')!=b'\xa5'*16:
                    raise AssertionError(name+' stack')

    def verify(label,width,height):
        expected=wave_paths(width,height)[0]
        wait(lambda: app('wave','rows')==b'\x15' and app('wave','width',2)==width.to_bytes(2,'little') and
             app('wave','height')==bytes((height,)) and app('wave','presents')!=b'\0',label)
        if app('wave','failure')!=b'\0' or app('wave','samples',525)!=expected_surface() or app('wave','paths',1128)!=expected:
            raise AssertionError(label+' field/path mismatch')
        if app('server','jobs',2)!=b'\x15\0': raise AssertionError(label+' recomputed rows')
        guards()
        n=app('wave','presents')[0]
        records.append({'check':label,'width':width,'height':height,'rows':21,'worker_jobs':21,'presents':n})
        print('PASS',label,flush=True)
        return n

    def pointer(x,y,buttons):
        if not patched:
            for name,length,offsets in (('x',10,((3,0),(6,1))),('y',4,((1,2),)),('buttons',4,((1,3),))):
                where=exports['_udeks_pointer_'+name][0]; original=read('pointer-'+name,where,length)
                expected={'x':b'\x08\x78\xad\xd8\xf1\xae\xd9\xf1\x28\x60',
                          'y':b'\xad\xda\xf1\x60','buttons':b'\xad\xdb\xf1\x60'}[name]
                if original!=expected: raise ValueError('pointer getter changed')
                patched.append((where,original)); data=bytearray(original)
                for offset,relative in offsets:data[offset:offset+2]=(scratch+relative).to_bytes(2,'little')
                sp.write_kernel_blocks(port,[(scratch,bytes((12,0,40,0))),(where,data)])
        sp.write_kernel_blocks(port,[(scratch,(x+12).to_bytes(2,'little')+bytes((y+40,buttons)))])

    def release(x,y):
        pointer(x,y,0); sp.wait_for_byte(port,0xf248,0,time.monotonic()+120)
        sp.write_kernel_blocks(port,patched); patched.clear()

    def canvas():
        start,end,_=segments['VICSHADOW']
        def equal():
            a,b=sp.capture_blocks(port,[(work/'shadow.bin',start,end,'kernel'),
                                       (work/'bitmap.bin',0x6000,0x7f3f,'worker')])
            if a==b:(work/'desktop.png').write_bytes(bitmap_preview(b))
            return a==b
        wait(equal,'VIC matches shadow')

    try:
        sp.wait_for_byte(port,0xf3e0,2,time.monotonic()+240)
        command('xwaveipc')
        if read('missing-status',0xf17a)!=b'\2': raise AssertionError('missing service not ENOENT')
        command('surfeng &');wait(lambda:app('server','state')==b'\1','service ready')
        command('xwaveipc &')
        initial=verify('initial',176,112)
        handle=read('focused',0xf247)[0]
        pointer(38,33,0);sp.wait_for_byte(port,0xf24d,0,time.monotonic()+90)
        pointer(38,33,1);sp.wait_for_byte(port,0xf248,handle,time.monotonic()+90)
        pointer(54,49,1);sp.wait_for_byte(port,0xf249,44,time.monotonic()+90)
        release(54,49)
        if verify('moved',176,112)!=initial: raise AssertionError('move reprojected')
        pointer(44+176-3,44+112-3,0);sp.wait_for_byte(port,0xf24d,0,time.monotonic()+90)
        pointer(44+176-3,44+112-3,1);sp.wait_for_byte(port,0xf248,handle,time.monotonic()+90)
        pointer(44+256-1,44+146-1,1);sp.wait_for_byte(port,0xf24c,0,time.monotonic()+90)
        release(44+256-1,44+146-1)
        if verify('resized',256,146)!=initial+1: raise AssertionError('resize publication count')
        command('xdraw &');wait(lambda:read('windows',0xf246)==b'\2','peer window')
        verify('covered',256,146)
        command('xdraw -q');wait(lambda:read('windows',0xf246)==b'\1','peer close')
        verify('uncovered',256,146);canvas()
        command('xwaveipc -q');wait(lambda:read('windows',0xf246)==b'\0','wave close')
        wait(lambda:read('wave-retired',slots+17)==b'\0','client retired')
        command('engtest --nop')
        if read('nop-status',0xf17a)!=b'\0': raise AssertionError('control NOP')
        command('engtest --stop')
        wait(lambda:read('ipc-empty',exports['_udeks_ipc_state'][0],8)[:2]==b'\0\0','endpoints retired')
        if read('stop-status',0xf17a)!=b'\0': raise AssertionError('stop')
        command('surfeng &');command('xwaveipc &');verify('restart',176,112)
        command('xwaveipc -q');wait(lambda:read('wave-retired',slots+17)==b'\0','client retired')
        command('engtest --stop')
        pool=read('ipc-final',exports['_udeks_ipc_state'][0],62)
        if pool[:2]!=b'\0\0' or pool[6:8]!=b'\0\0':raise AssertionError('endpoint/queue leak')
        command('echo surface complete')
        read('console-final',segments['LOWBSS'][0],0x558)
        if disk.read_bytes()!=original: raise AssertionError('disk changed')
        (work/'report.json').write_text(json.dumps({'format':args.format,'physical_c128':False,
            'input':'queued keyboard + temporary pointer getter injection, no physical input claim',
            'disk_sha256':hashlib.sha256(original).hexdigest(),'records':records,
            'program_sha256':{k:hashlib.sha256(v).hexdigest() for k,v in images.items()}},indent=2)+'\n')
        print('PASS surface IPC VICE:',work,flush=True)
    finally:
        if proc.poll() is None:
            try:
                read('final-console',segments['LOWBSS'][0],0x558)
                read('final-common',0xf110,0x2f0)
                read('final-bank1',0x2300,0x6d00,'worker')
                if patched:sp.write_kernel_blocks(port,patched)
            except (OSError,RuntimeError):pass
        sp.terminate(proc,port);os.close(master)


if __name__ == '__main__':
    main()
