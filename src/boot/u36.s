; SPDX-License-Identifier: GPL-3.0-or-later
; The cold-start header is called by C128 KERNAL's native function ROM scan.
        .setcpu "6502"
        .import __UNPACK_LOAD__, __UNPACK_SIZE__
mmu = $ff00
rom_map = $17                    ; bank 0, RAM low, internal middle/high, I/O off
.ifdef U36_SCHEDOVR
        .include "schedovr-id.inc"
ram_map = $7f                    ; bank 1, all RAM
.else
ram_map = $3f                    ; bank 0, all RAM
.endif
        .segment "HEADER"
.ifdef U36_SCHEDOVR
        jmp cold_palette             ; PHOENIX, before native disk autoboot
        rts
        nop
        nop
        .byte 2,"CBM"
rom_key: .byte U36_BUILD_KEY
service:
        .assert rom_key = $800a .and service = $800e, lderror, "disk/ROM entry contract moved"
        tya                      ; caller's inherited MMU configuration
        pha
        lda #$16                 ; keep U36 visible, expose MMU I/O
        sta mmu
        lda $d506
        pha
        lda #$05                 ; share bank-0 $0000-$0fff for code and stack
        sta $d506
        .assert unpack >= $0200 .and unpack + __UNPACK_SIZE__ <= $1000, lderror, "unpacker outside low common RAM"
.else
        jmp cold
        rts
        nop
        nop
        .byte 2,"CBM"             ; PHOENIX calls after KERNAL I/O initialization
cold:   sei
        cld
.endif
        ldx #0
copy:   lda __UNPACK_LOAD__,x
        sta unpack,x
        inx
        cpx #<__UNPACK_SIZE__
        bne copy
        jmp unpack
        .assert __UNPACK_SIZE__ < 256, lderror, "RAM unpacker exceeds copy loop"

.ifdef U36_SCHEDOVR
; PHOENIX is called with the function ROM visible. Expose I/O without
; switching out this code. PHOENIX reenables IRQ after its far-call scan.
; Keep IRQ masked through RTS: the function-ROM map still owns the vectors
; until the KERNAL's common-RAM return stub restores the previous bank.
cold_palette:
        sei
        php
        cld
        pha
        txa
        pha
        tya
        pha
        lda mmu
        pha
        and #$ce                   ; I/O and KERNAL vectors, U36 still at $8000
        sta mmu
        lda $f1                    ; native screen editor's next text attribute
        and #$f0
        sta $f1
        lda #7                     ; VIC-IIe yellow
        sta $d020
        sta $d021
        lda $01                    ; write the colour RAM bank the VIC displays
        pha
        tax
        lsr
        lsr                        ; C = VIC colour bank, bit 1
        txa
        and #$fe
        adc #0                     ; CPU colour bank, bit 0
        sta $01
        ldx #0
        lda #0
vic_ink:
        sta $d800,x
        sta $d900,x
        sta $da00,x
        sta $dae8,x                ; last visible cell is $dbe7
        inx
        bne vic_ink
        pla
        sta $01
        jsr vdc_palette
        pla
        sta mmu
        pla
        tay
        pla
        tax
        pla
        plp
        rts

vdc_palette:
        ldy #26
        lda #$0d                   ; black foreground, VDC yellow background
        jsr vdc_write
        bcc palette_done
        ldy #25
        jsr vdc_read
        bcc palette_done
        and #$40                   ; individual cell colours enabled?
        beq palette_done
        ldy #18                    ; preserve the editor's VRAM update address
        jsr vdc_read
        bcc palette_done
        pha
        iny
        jsr vdc_read
        bcc discard_and_return
        pha
        jsr vdc_text_ink
        pla
        ldy #19
        jsr vdc_write
        pla
        dey
        jmp vdc_write
discard_and_return:
        pla
palette_done:
        rts

; Recolour the reset-time 80x25 attribute plane. Keep the display, cursor,
; character memory, attribute mode and editor's current character-set flag.
vdc_text_ink:
        ldy #20                    ; attribute base -> update address
        jsr vdc_read
        bcc palette_done
        ldy #18
        jsr vdc_write
        bcc palette_done
        ldy #21
        jsr vdc_read
        bcc palette_done
        ldy #19
        jsr vdc_write
        bcc palette_done
        ldy #31
        jsr vdc_select
        bcc palette_done
        ldy #208                   ; 208 + 7 * 256 = 2000 cells
        lda #8
ink_page:
        pha
ink_cell:
        jsr vdc_ready
        bcc discard_and_return              ; discard page count and return to caller
        lda $f1
        sta $d601
        dey
        bne ink_cell
        pla
        sec
        sbc #1
        bne ink_page
        rts

vdc_read:
        jsr vdc_select
        bcc palette_done
        lda $d601
        rts
vdc_write:
        jsr vdc_select
        bcc palette_done
        sta $d601
        rts
vdc_select:
        jsr vdc_ready
        bcc palette_done
        sty $d600
vdc_ready:
        ldx #0                     ; a nonresponding VDC must not block boot
:       bit $d600
        bmi :+
        dex
        bne :-
        clc
        rts
:       sec
        rts
.endif

        .segment "UNPACK"
; Keep the instruction stream and all mutable operands below the ROM window.
; Each compressed-byte read temporarily exposes U36. Overlapping matches
; read the restored RAM, including destinations under the I/O and ROM windows.
unpack:
.ifdef U36_SCHEDOVR
        ; Only the loader that matched the disk fingerprint reaches here.
        ; KERNAL CHROUT is callable from this low-RAM copy.
        lda #0
        sta mmu
        lda $ba
        pha
        ldx #0
:       txa
        pha
        lda rom_notice,x
        jsr $ffd2
        pla
        tax
        inx
        cpx #rom_notice_end-rom_notice
        bne :-
        pla
        sta $ba
.else
        lda #rom_map
        sta mmu
        ldx #0
sector: lda boot_sector,x
        sta $0b00,x
        inx
        bne sector
.endif
token:  jsr get
        tax
        beq complete
        bmi match
literal:
        jsr get
        jsr put
        dex
        bne literal
        beq token
match:  and #$7f
        clc
        adc #3
        tax
        jsr get
        sta offset_low+1
        jsr get
        sta offset_high+1
        sec
        lda dest+1
offset_low:
        sbc #0
        sta source+1
        lda dest+2
offset_high:
        sbc #0
        sta source+2
copy_match:
source: lda $ffff
        jsr put
        inc source+1
        bne :+
        inc source+2
:       dex
        bne copy_match
        beq token
get:    lda #rom_map
        sta mmu
input:  lda packed
        inc input+1
        bne :+
        inc input+2
:       pha
        lda #ram_map
        sta mmu
        pla
        rts
put:
dest:
.ifdef U36_SCHEDOVR
        sta U36_LOAD
.else
        sta $1c00
.endif
        inc dest+1
        bne :+
        inc dest+2
:       rts
complete:
.ifdef U36_SCHEDOVR
        lda #$16
        sta mmu
        pla
        sta $d506
        pla
        sta mmu
        lda #0                   ; stage 0 tests the zero flag
        rts
.else
        lda #0                   ; system ROM / I/O for stage 0's KERNAL LOAD
        sta mmu
        lda #8
        sta $ba
        jmp $0b0e
.endif

.ifdef U36_SCHEDOVR
rom_notice: .byte 13,"SCHEDOVR FROM U36",13
rom_notice_end:
.endif

        .segment "PAYLOAD"
.ifdef U36_SCHEDOVR
packed: .incbin "build/u36/schedovr.packed"
.else
boot_sector:
        .incbin "build/u36/stage0.sector"
packed: .incbin "build/u36/primary.packed"
.endif
        .assert * <= $ff00, lderror, "U36 stream reaches MMU register window"
