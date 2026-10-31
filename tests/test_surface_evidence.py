# SPDX-License-Identifier: GPL-3.0-or-later
"""Bind the opt-in checkpoint to independent samples/paths and actual captures."""
import hashlib
import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build_surface_demo import coexistence
from native_worker_probe import expected_surface
from native_wave_probe import wave_paths
from o65_to_udex import relocate_executable
from native_app_layout import fitting_allocations
from add_disk_apps import directory_names

RESULT=ROOT/'bench/results/2026-10-31-engine-surface'
ART=RESULT/'artifacts'
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def raw(p):return p.read_bytes()[2:]


class SurfaceEvidence(unittest.TestCase):
    def test_sealed_inputs_captures_and_unchanged_baseline(self):
        entries={}
        for line in (RESULT/'SHA256SUMS').read_text().splitlines():
            expected,name=line.split('  ',1);entries[name]=expected
            self.assertEqual(digest(RESULT/name),expected,name)
        self.assertEqual(set(entries),{str(p.relative_to(RESULT)) for p in RESULT.rglob('*')
                                      if p.is_file() and p not in (RESULT/'SHA256SUMS',RESULT/'README.md')})
        provenance=json.loads((RESULT/'provenance.json').read_text())
        baseline=json.loads((ROOT/'bench/results/2026-10-15-engine-service/manifest.json').read_text())
        self.assertEqual(provenance['kernel_sha256'],baseline['kernel_sha256'])
        for name in ('ENGINE','ENGTEST'):
            self.assertEqual(provenance['default_program_sha256'][name],baseline['programs'][name]['sha256'])
        self.assertEqual(provenance['default_program_sha256']['XWAVE'],
                         '80e97883ff8b796501a4efae76f0bb0bcc3bbb8fc4bf513ab3a60a173e5c37f2')
        for name,expected in provenance['source_sha256'].items():
            self.assertEqual(digest(RESULT/'sources'/name),expected)
        self.assertFalse(provenance['physical_c128']);self.assertFalse(provenance['native_1986'])
        self.assertFalse(list(RESULT.rglob('*.vsf')))

    def test_real_allocation_fit_and_preserved_normal_disk_apps(self):
        manifest=json.loads((ART/'manifest.json').read_text())
        for name,info in manifest['programs'].items():
            data=(ART/(name+'.BIN')).read_bytes()
            self.assertEqual(digest(ART/(name+'.BIN')),info['sha256'])
            self.assertEqual(len(data),info['file'])
            self.assertEqual(fitting_allocations(data),info['ordinary'])
            self.assertEqual(fitting_allocations(data,joined=True),info['joined'])
        self.assertEqual(manifest['programs']['SURFENG']['ordinary'],[3,5])
        self.assertEqual(manifest['programs']['XWAVEIPC']['ordinary'],[])
        self.assertEqual(manifest['programs']['XWAVEIPC']['joined'],[3])
        self.assertEqual(len(coexistence({n:(ART/(n+'.BIN')).read_bytes()
                                        for n in ('SURFENG','XWAVEIPC','XDRAW')})),6)
        for fmt in ('d71','d81'):
            disk=ART/('udeks-surface.'+fmt)
            self.assertEqual(digest(disk),manifest['disks'][fmt]['sha256'])
            self.assertTrue({b'XWAVE.BIN',b'XCLOCK.BIN',b'XDRAW.BIN',b'SURFENG.BIN',b'XWAVEIPC.BIN'} <= directory_names(disk.read_bytes()))

    def test_live_rows_paths_guards_clean_stop_and_restart(self):
        for fmt in ('d71','d81'):
            work=RESULT/('vice-'+fmt);report=json.loads((work/'report.json').read_text())
            self.assertEqual(report['disk_sha256'],digest(ART/('udeks-surface.'+fmt)))
            self.assertFalse(report['physical_c128'])
            self.assertEqual([r['check'] for r in report['records']],
                             ['initial','moved','resized','covered','uncovered','restart'])
            self.assertTrue(all(r['worker_jobs']==21 and r['rows']==21 for r in report['records']))
            self.assertEqual([r['presents'] for r in report['records']],[1,1,2,2,2,1])
            self.assertEqual(raw(work/'wave-samples.bin'),expected_surface())
            self.assertEqual(raw(work/'wave-paths.bin'),wave_paths(176,112)[0])
            self.assertEqual(raw(work/'wave-failure.bin'),b'\0')
            self.assertEqual(raw(work/'server-jobs.bin'),b'\x15\0')
            self.assertEqual(raw(work/'missing-status.bin'),b'\2')
            self.assertEqual(raw(work/'nop-status.bin'),b'\0')
            self.assertEqual(raw(work/'stop-status.bin'),b'\0')
            self.assertEqual(raw(work/'bitmap.bin'),raw(work/'shadow.bin'))
            pool=raw(work/'ipc-final.bin')
            self.assertEqual(pool[:2],b'\0\0');self.assertEqual(pool[6:8],b'\0\0')
            for name,stem,base,limit in (('wave','XWAVEIPC',0x2300,0x4000),('server','SURFENG',0x8000,0x9000)):
                data=(ART/(stem+'.BIN')).read_bytes()
                self.assertEqual(report['program_sha256'][name],digest(ART/(stem+'.BIN')))
                self.assertEqual(raw(work/(name+'-code.bin')),relocate_executable(data,base,limit-base)[16:])
                for offset in (0,176):self.assertEqual(raw(work/(name+'-guard'+str(offset)+'.bin')),b'\xa5'*16)
