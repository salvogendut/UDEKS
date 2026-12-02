# Booting UDEKS with the C128 U36 ROM

`udeks-schedovr.rom` is a 32 KiB internal function ROM for a stock C128 U36
socket. It supplies the complete bank-1 `SCHEDOVR` payload. The primary kernel,
shell, startup file, services and commands come from the system disk on device 8.

## Build and try it

`distrobox-enter my-distrobox -- make -j8 boot` produces the ROM and the three
matching disks in `build/boot/`. Plain `make` also builds them. The downloadable
copies live alongside one another in the [distribution](../build/README.md).

- **1986** — Enable Tinker and select the ROM in **Media → U36 internal ROM**.
  Attach `udeks.d81` to a real-drive 1581 on unit 8 and power-cycle.
- **VICE x128** — Set internal function ROM type to **ROM**, select the ROM
  file and power-cycle with `udeks.d64` in a true-drive 1541. The command-line
  options are `-intfunc 1 -intfrom ROM -drive8truedrive -drive8type 1541 -8 DISK`.
- **C128 with Pi1541** — Use the U36 image with the matching `udeks.d64` on
  device 8. Select the 80-column display for the UDEKS console.

At power-on the firmware calls the ROM's cold entry. It makes both the
VDC text and VIC-IIe text black on yellow before the native disk load.
The active firmware display shows `SCHEDOVR FROM U36` only when the disk has
matched the ROM and entered its loader. An older ROM can still set the early
palette and the disk can then fall back to its own payload. With an empty
socket the firmware uses its usual colors until UDEKS starts. At the shell,
`cat /hello` should print `HELLO UDEKS`.

## Boot sequence

1. The ROM cold hook uses the PHOENIX entry after firmware I/O initialization.
   It sets the VIC border, background and visible text colors, and sets VDC
   register 26 and the reset-time text attributes. The VDC ready waits are
   bounded. IRQ remains masked through the far-call return until firmware
   restores its own memory map. The warm entry returns immediately.
2. The firmware reads the native boot sector and the 212 primary sectors
   from disk into bank 0. The disk loader compares its four-byte build
   fingerprint with the ROM at `$800A`. With a match it calls `$800E`.
   An absent or different fingerprint selects the KERNAL disk load.
3. The ROM unpacker runs in low common RAM at `$0C00`. It restores all
   55,040 payload bytes into bank 1 at `$1200–$E8FF`, restores the MMU and
   returns to stage 0. The build uses the same bootfs installation routine
   for the ROM stream and disk PRG. The two-byte PRG load address contributes
   to the fingerprint and is omitted from the stream. This build uses 28,307
   compressed bytes and 449 bytes of header, palette and unpacking code.

The C128 firmware's function-ROM scan and cold call are described in the
[Commodore 128 Programmer's Reference Guide](https://www.pagetable.com/docs/Commodore%20128%20Programmer%27s%20Reference%20Guide.pdf#page=458).

## Qualification

On 1986 revision `65c1fe6` with a D81 on the emulated 1581, cold boot to
the first interactive 80-column shell prompt took 10,616 frames with the
distribution ROM and 17,001 with an empty socket on the same standard disk.
Both displays showed the palette by frame 67. Starting in 40-column mode
showed it by frame 58 and reached the shell in 10,593 frames. These are
emulated frames. Physical C128 timings are pending.

The 1986 probe uses its real-drive 1581 core and a disposable D81. It checks
early colors on both displays, reads the firmware's visible confirmation,
compares both RAM payloads at the stage-1 entry, then runs `cat /hello`.
It covers a populated socket, an empty socket and a ROM whose fingerprint
differs. The positive test overwrites the on-disk overlay with `$A5`.
The VICE probe uses the same overwrite to verify the ROM path.

```sh
distrobox-enter my-distrobox -- python3 tools/u36_1986_probe.py \
    --emulator ../../../1986 --roms ../../../1986/roms
distrobox-enter my-distrobox -- python3 tools/u36_1986_probe.py \
    --emulator ../../../1986 --roms ../../../1986/roms --columns 40 --modes schedovr
python3 tools/u36_vice_probe.py --disk-format d64
python3 tools/u36_vice_probe.py --disk-format d71
```

The optional `make u36-rom` target builds the earlier bank-0 comparison
image at `build/u36/udeks-u36.rom`. That image supplies the primary boot
sector and 212 sectors from ROM and reads `SCHEDOVR` from disk. To test it,
select `--variant primary` in the VICE probe or `--modes primary` in 1986.
