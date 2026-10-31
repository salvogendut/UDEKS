# SPDX-License-Identifier: GPL-3.0-or-later
"""Real surface client + service policy + Z80 worker, only IPC transport mocked."""
import ctypes as c
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from native_worker_probe import expected_surface


class SurfaceIPC(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        so = Path(cls.tmp.name) / 'surface.so'
        subprocess.run(['cc', '-std=c99', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC',
                        '-DUDEKS_Z80_WORKER_HOST_TEST', '-Iinclude', '-Iuser/include',
                        'tests/fixtures/surface_ipc.c', 'user/lib/native_surface.c',
                        'src/z80/worker.c', '-o', str(so)], cwd=ROOT, check=True)
        cls.lib = c.CDLL(str(so))
        cls.lib.udeks_surface_begin.argtypes = [c.c_ubyte]
        cls.lib.udeks_surface_begin.restype = c.c_ubyte
        cls.lib.udeks_surface_poll.argtypes = [c.c_void_p]
        cls.lib.udeks_surface_poll.restype = c.c_ubyte
        cls.lib.udeks_surface_abort.restype = c.c_ubyte
        cls.lib.surface_test_request.argtypes = [c.c_uint, c.c_void_p, c.c_ubyte]
        cls.lib.surface_test_request.restype = c.c_ubyte

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        self.lib.surface_test_reset()
        self.output = (c.c_ubyte * 27)(*([165] * 27))

    def byte(self, name):
        return c.c_ubyte.in_dll(self.lib, name)

    def number(self, name):
        return c.c_uint.in_dll(self.lib, name).value

    def complete(self, expected=1):
        for _ in range(602):
            sends = self.number('test_sends')
            receives = self.number('test_receives')
            status = self.lib.udeks_surface_poll(c.byref(self.output, 1))
            self.assertLessEqual(self.number('test_sends') - sends +
                                 self.number('test_receives') - receives, 1)
            if status:
                self.assertEqual(status, expected)
                return
            self.assertEqual(bytes(self.output), b'\xa5' * 27)
        self.fail('transaction failed to terminate')

    def request(self, row=10, offset=0, count=8, peer=456, job=1, version=2, kind=1, op=5, n=8):
        wire = (c.c_ubyte * 16)(version, kind, job & 255, job >> 8, op, row, offset, count)
        return self.lib.surface_test_request(peer, wire, n)

    def test_all_rows_match_independent_surface_oracle_and_one_job_each(self):
        expected = expected_surface()
        for row in range(21):
            self.output[:] = b'\xa5' * 27
            self.assertEqual(self.lib.udeks_surface_begin(row), 0)
            self.complete()
            self.assertEqual(bytes(self.output), b'\xa5' + expected[row*25:(row+1)*25] + b'\xa5')
            self.assertEqual(self.number('test_worker_calls'), row+1)
            self.assertEqual(self.number('engine_server_jobs'), row+1)
            self.assertFalse(self.byte('test_live').value)
        self.assertEqual(self.number('test_sends'), 84)
        self.assertEqual(self.number('test_closes'), 21)

    def test_server_cache_is_private_and_bound_to_job_peer_and_row(self):
        self.assertEqual(self.request(), 0)
        # Repeated first and later chunk reuse the private row, not F300.
        self.assertEqual(self.request(), 0)
        self.assertEqual(self.request(offset=8), 0)
        response = bytes((c.c_ubyte * 16).in_dll(self.lib, 'test_wire'))
        self.assertEqual(response[8:], expected_surface()[258:266])
        for kwargs in ({'row':11}, {'peer':457,'offset':8}, {'job':2,'offset':8}):
            self.assertEqual(self.request(**kwargs), 71)
        self.assertEqual(self.number('test_worker_calls'), 1)
        self.assertEqual(self.request(peer=457, row=11, job=2), 0)
        self.assertEqual(self.number('test_worker_calls'), 2)
        self.assertEqual(self.request(offset=16), 71)  # old job cannot fetch newer row

    def test_wire_bounds_never_execute_worker(self):
        for kwargs in ({'version':1},{'kind':3},{'job':0},{'n':7},{'n':9}):
            self.assertEqual(self.request(**kwargs), 71)
        for kwargs in ({'row':21},{'row':255},{'offset':1},{'offset':25},
                       {'count':0},{'count':9},{'offset':24},{'offset':16,'count':1}):
            self.assertEqual(self.request(**kwargs), 22)
        self.assertEqual(self.request(op=4), 38)
        self.assertEqual(self.number('test_worker_calls'), 0)

    def test_invalid_begin_busy_and_poll_state(self):
        for row in (21,255):
            self.assertEqual(self.lib.udeks_surface_begin(row), 255)
            self.assertEqual(self.byte('udeks_errno').value, 22)
        self.assertEqual(self.number('test_lookups'), 0)
        self.assertEqual(self.lib.udeks_surface_poll(self.output), 255)
        self.assertEqual(self.byte('udeks_errno').value, 9)
        self.assertEqual(self.lib.udeks_surface_begin(0), 0)
        self.assertEqual(self.lib.udeks_surface_begin(1), 255)
        self.assertEqual(self.byte('udeks_errno').value, 16)
        self.assertEqual(self.lib.udeks_surface_poll(None), 255)
        self.assertFalse(self.byte('test_live').value)

    def test_missing_service_and_endpoint_contention(self):
        for mode, error in ((1,2),(2,28)):
            self.setUp();self.byte('test_mode').value=mode
            self.assertEqual(self.lib.udeks_surface_begin(0),255)
            self.assertEqual(self.byte('udeks_errno').value,error)
            self.assertEqual(self.number('test_sends'),0)

    def test_backpressure_and_timeout_do_not_replay_accepted_job(self):
        self.byte('test_mode').value=4
        self.assertEqual(self.lib.udeks_surface_begin(0),0);self.complete()
        self.assertEqual(self.number('test_sends'),6)
        self.assertEqual(self.number('test_worker_calls'),1)
        for mode, sends, jobs in ((3,600,0),(6,1,1)):
            self.setUp();self.byte('test_mode').value=mode
            self.assertEqual(self.lib.udeks_surface_begin(0),0);self.complete(255)
            self.assertEqual(self.byte('udeks_errno').value,11)
            self.assertEqual(self.number('test_sends'),sends)
            self.assertEqual(self.number('test_worker_calls'),jobs)
            self.assertEqual(bytes(self.output),b'\xa5'*27)
            self.assertFalse(self.byte('test_live').value)

    def test_abort_at_every_phase_then_restart_uses_new_owned_endpoint(self):
        for polls in range(8):
            self.setUp();self.assertEqual(self.lib.udeks_surface_begin(3),0)
            for _ in range(polls):self.assertEqual(self.lib.udeks_surface_poll(self.output),0)
            self.assertEqual(self.lib.udeks_surface_abort(),0)
            self.assertFalse(self.byte('test_live').value)
            self.assertEqual(self.lib.udeks_surface_begin(4),0);self.complete()
            self.assertEqual(bytes(self.output)[1:26],expected_surface()[100:125])

    def test_transport_worker_and_close_errors_preserve_caller_output(self):
        for mode, error in ((5,9),(7,71),(8,38),(9,5),(10,71),(11,71),(12,5),(13,71)):
            self.setUp();self.byte('test_mode').value=mode
            self.assertEqual(self.lib.udeks_surface_begin(0),0);self.complete(255)
            self.assertEqual(self.byte('udeks_errno').value,error,mode)
            self.assertEqual(bytes(self.output),b'\xa5'*27)

    def test_malformed_later_chunk_never_publishes_partial_row(self):
        for chunk in (0,8,16,24):
            for at, value in ((0,1),(1,4),(2,0),(3,255),(4,255),(5,21),(6,7),(7,0)):
                self.setUp();self.byte('test_fail_chunk').value=chunk
                self.byte('test_bad_at').value=at;self.byte('test_bad_value').value=value
                self.assertEqual(self.lib.udeks_surface_begin(0),0);self.complete(255)
                self.assertEqual(self.byte('udeks_errno').value,71)
                self.assertEqual(bytes(self.output),b'\xa5'*27)

    def test_client_never_uses_direct_worker_or_publishes_incomplete_rows(self):
        source=(ROOT/'user/bin/xwave_ipc.c').read_text()
        self.assertNotIn('worker_request',source)
        self.assertIn('if(status) { ++native_wave_rows;active=0; }',source)
        self.assertIn('else if(event==UDEKS_GFX_RESIZED)',source)
        self.assertIn('udeks_surface_abort();return 0;',source)
