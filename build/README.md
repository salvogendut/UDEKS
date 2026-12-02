# UDEKS boot distribution

| File | Device |
| --- | --- |
| [udeks.d64](udeks.d64?raw=true) | 1541-compatible drive or Pi1541 |
| [udeks.d71](udeks.d71?raw=true) | 1571-compatible drive |
| [udeks.d81](udeks.d81?raw=true) | 1581-compatible drive |
| [udeks-schedovr.rom](udeks-schedovr.rom?raw=true) | Optional 32 KiB C128 U36 internal function ROM |

Select the disk as device 8 and power-cycle in native C128 mode. The console
uses the 80-column display. With the ROM installed, the early text screens
turn black on yellow. `SCHEDOVR FROM U36` confirms the disk selected the ROM.
The same images boot with an empty socket. [U36 setup and qualification](../docs/U36-BOOT.md)

These images were built on 2026-12-02 from the `boot-u36-rom` worktree based
on `a7e4983`, using the standard toolchain in `my-distrobox`. A fresh
parallel default build reproduced all four distribution files byte for byte.
1986 verified the cold palette in both startup modes, the matching ROM and both
disk fallback cases on D81. VICE verified the ROM path with 1541/D64 and
1571/D71. Real C128 qualification of this release is pending.
Verify a download with `cd build && sha256sum -c SHA256SUMS`.
The earlier October disk release remains in the [native console archive](../bench/results/2026-10-09-native-console-files/README.md).

Use a disposable disk copy for write tests. The shell mounts device 8 as
writable root and runs `/etc/rc`. D64 has 16 free blocks and omits the
optional sprite editor. D71 and D81 include it.

Both `make` and `make boot` rebuild the current media in `build/boot/`.
After qualification, `make publish-boot` refreshes these four snapshots and
their [SHA-256 checksums](SHA256SUMS).
