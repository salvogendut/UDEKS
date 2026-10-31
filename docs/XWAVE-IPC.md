# Opt-in engine-backed xwave — issue #62

Branch `graphics-xwave-ipc`, worktree `build/tasking-ipc`, based on main
`a7e4983`. [Tracking issue](https://github.com/salvogendut/UDEKS/issues/62).
This builds on **merged** IPC (#59) and engine service (#61); it does not
implement those milestones again. No kernel changes or new task allocations.

## Three-increment plan

1. **Implemented:** versioned surface chunks, authenticated row/job identity,
   private row assembly and real compile/link placement.
2. **Implemented and VICE-tested:** optional `SURFENG.BIN` and `XWAVEIPC.BIN`,
   exact legacy heights/paths, cached move/resize, close/restart and test disks.
3. **Next:** live cancellation of either task during a partial row, service
   loss/replacement, timeout recovery and real keyboard/pointer coexistence in
   1986; then separate physical-C128 acceptance. Host fault injection is not
   a substitute for those machine tests. Do not replace default xwave yet.

The user accepted this runnable checkpoint ("looks ok") and authorized
commit/push followed by the cancellation/recovery increment. The platform was
not specified; hardware acceptance remains separate.

The service computes each 25-byte row once and immediately snapshots the
borrowed worker result. Four replies carry 8+8+8+1 samples. The graphical client
polls at most one IPC send/receive per iteration, with window events and sleep
between polls. A row enters its 525-byte field only after all replies validate
and endpoint close succeeds. Projection and 1,128-byte retained paths are
unchanged. Moves never reproject; resize reuses heights without Z80 jobs.
See [the surface protocol](../abi/engine-surface.md).

## Placement and limits

| Program | Disk bytes | Image + BSS | Allocation |
| --- | ---: | ---: | --- |
| SURFENG | 4,017 | 3,063 + 81 | ordinary 3 or 5; normally 5 |
| XWAVEIPC | 5,106 | 3,830 + 1,928 | joined 3/4 |

The expanded general engine did not fit slot 5. The **opt-in surface profile**
therefore retains version-1 NOP/STOP/ACK but not version-1 WAVE (ENOSYS).
It omits unused console-output helpers and runs silently. Original ENGINE and
ENGTEST are byte-identical to the merged baseline. Both profiles own `engine`:
stop the old service before starting the alternative. No automatic direct-worker
fallback occurs after any accepted IPC request.

With server + IPC wave, only slot 6 remains. **`xdraw` fits; `xclock` does not.**
All six placement permutations of these three images pass the loader's
smallest-fitting/joined-allocation model. That is placement evidence, not a
claim that launching the client before its required server succeeds.
Close XWAVEIPC before invoking ENGTEST (which needs slot 3). REU does not change
these executable limits. Ordinary xwave remains unchanged and is the default.

## Build and manual test

In this Fedora checkout, from the feature worktree:

```sh
distrobox-enter my-distrobox -- make engine-surface-demo
```

Native-toolchain machines can run the target directly. Never clean the
repository-root build directory containing other worktrees.

From the root checkout, generated disks are:

- `build/tasking-ipc/build/engine-surface/demo/udeks-surface.d71`
- `build/tasking-ipc/build/engine-surface/demo/udeks-surface.d81`

Both preserve standard apps. The already-full D64 is not enlarged or stripped
for this demo. Published downloads are untouched. [Preserved evidence and exact
disks](../bench/results/2026-10-31-engine-surface/README.md).

Boot D81/1581 (or D71/1571), without other apps. No REU is required:

```text
surfeng &
xwaveipc &
xdraw &
```

The service prints no ready banner. Expect the wave after row assembly. Move,
resize, cover/uncover with the drawing window, and check console input. Then:

```text
xdraw -q
xwaveipc -q
engtest --nop
engtest --stop
```

Both control commands should print `engtest: OK`. Repeat launch/close once.
Plain `engtest` requests version-1 WAVE, which this profile deliberately rejects.
With the service stopped, foreground `xwaveipc` should fail without a window;
`echo $?` should report 2 (ENOENT).

## Qualification scope

VICE 3.10 cold boots D71/1571 and D81/1581. Each passes exact 525-byte heights,
1,128-byte paths, 21 worker jobs per launch, move without reprojection, resize
without recomputation, drawing-peer cover/uncover, VIC/shadow equality,
code/stack guards, graceful stop/restart and endpoint/queue cleanup. Pointer
getters are temporarily redirected by the harness, not physical mouse input.
No 1986 or hardware pass is claimed for this new pair.

Host tests run the actual client, service policy and worker C with the IPC
transport mocked. They cover private snapshots, bounds, foreign/stale jobs,
partial-row publication prevention, backpressure, total poll timeout,
abort/restart at every phase, malformed replies and worker/close errors.
Kernel, panic kernel, hidden module, direct xwave and old engine binaries
remain byte-identical to the recorded baseline.
