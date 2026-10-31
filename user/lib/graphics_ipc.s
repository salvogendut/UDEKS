; SPDX-License-Identifier: GPL-3.0-or-later
; Optional copied-message SDK binding for a native graphical task.
; No bank-0 calls, alternate runtime, or application-specific kernel entry.
        .setcpu "6502"
        .export _udeks_native_console_gate
        .export _udeks_native_console_record = $f359
        .export _udeks_errno
        .segment "CODE"
_udeks_native_console_gate:
        jmp $ff16
        .segment "BSS"
_udeks_errno: .res 1
