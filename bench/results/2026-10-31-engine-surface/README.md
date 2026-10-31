# Opt-in surface IPC checkpoint — 2026-10-31

Issue [#62](https://github.com/salvogendut/UDEKS/issues/62), branch
`graphics-xwave-ipc`, based on `a7e4983`. Implemented contract/placement and
runnable application increments; lifecycle stress and hardware acceptance
remain separate. [Plan and instructions](../../../docs/XWAVE-IPC.md).

Exact demo disks, preserving standard apps:

- [D71 / 1571](artifacts/udeks-surface.d71)
- [D81 / 1581](artifacts/udeks-surface.d81)

```text
surfeng &
xwaveipc &
xdraw &
```

Move/resize the wave, cover/uncover with the drawing window, then close with
`xdraw -q` and `xwaveipc -q`. After the wave exits, `engtest --nop` and
`engtest --stop` should each print OK. Repeat once. Do not start the old ENGINE
simultaneously: both profiles own `engine`. SURFENG prints no ready banner.
No REU is required. XCLOCK does not fit alongside this service/client pair;
the IPC wave borrows allocations 3/4 and the server uses 5. XDRAW fits 6.

Both formats cold-boot and pass on VICE 3.10. Checks include exact 525-byte
height field and 1,128-byte paths, exactly 21 worker jobs per launch, cached
move/resize/cover/uncover, VIC/shadow equality, code/stack guards, missing-service
errno, graceful stop, restart and endpoint/queue cleanup. Reports and raw
captures are in `vice-d71` and `vice-d81`. Monitor `.bin` captures retain their
two-byte load address. The final per-app captures describe the restarted 176x112
wave; the desktop capture is the earlier resized 256x146 view.

`artifacts/manifest.json` records program sizes, disk hashes and six simulated
loader placement orders. `provenance.json` binds the unchanged normal/panic/
hidden kernels to the merged baseline and identifies the exact source snapshots.
SHA256SUMS covers artifacts, captures and source inputs, excluding this README.
No ROM images, emulator snapshots or emulator executables are included.

Host tests run actual client/service policy/worker C with mocked IPC, exercising
bounds, ownership, partial-row atomicity, backpressure, timeout, abort/restart
and malformed/error replies. Those do **not** establish live mid-row cancellation.
VICE input uses keyboard events and temporary pointer getter injection, not a
physical mouse. No native-1986 or physical-C128 qualification is claimed here.
Default ENGINE, ENGTEST and XWAVE remain unchanged; published root disks are
not replaced by this opt-in candidate.
