/* Blend indexed4 pixels without unpacking a complete RGB/index row.
 * dst=r25:r24, src=r23:r22, bytes=r20, odd destination nibble=r18.
 * Index zero is transparent. Y and the AVR callee-saved registers survive.
 * The odd path preserves both boundary nibbles. No IRQ masking or SPI access.
 */
.section .text.CrowdBlend,"ax",@progbits
.global CrowdBlend
.type CrowdBlend,@function
CrowdBlend:
 tst r20
 breq .Lblend_return
 push r28
 push r29
 movw r28,r24
 movw r26,r22
 tst r18
 brne .Lblend_odd
.Lblend_even:
 ld r18,X+
 ld r19,Y
 mov r21,r18
 andi r21,0xf0
 breq 1f
 andi r19,0x0f
 or r19,r21
1:
 andi r18,0x0f
 breq 2f
 andi r19,0xf0
 or r19,r18
2:
 st Y+,r19
 dec r20
 brne .Lblend_even
 rjmp .Lblend_done
.Lblend_odd:
 ld r18,X+
 mov r21,r18
 swap r21
 andi r21,0x0f
 ld r19,Y
 tst r21
 breq 3f
 andi r19,0xf0
 or r19,r21
3:
 st Y+,r19
 andi r18,0x0f
 swap r18
 ld r19,Y
 tst r18
 breq 4f
 andi r19,0x0f
 or r19,r18
4:
 st Y,r19
 dec r20
 brne .Lblend_odd
.Lblend_done:
 pop r29
 pop r28
.Lblend_return:
 ret
.size CrowdBlend,.-CrowdBlend

/* Encode three indexed pixels with the per-profile perfect lookup in po_lines.
 * dst=r25:r24, src=r23:r22, triplets=r20, first nibble odd=r18.
 * IRQs may invalidate the lookup; the caller retries that complete row.
 */
.section .text.CrowdEncode,"ax",@progbits
.global CrowdEncode
.type CrowdEncode,@function
CrowdEncode:
 tst r20
 breq .Lencode_return
 push r28
 push r29
 movw r26,r24
 movw r28,r22
.Lencode_loop:
 ld r19,Y+
 tst r18
 brne .Lencode_odd
 ld r22,Y
 mov r21,r19
 andi r21,0x0f
 swap r21
 swap r19
 andi r19,0x0f
 swap r22
 andi r22,0x0f
 rjmp .Lencode_lookup
.Lencode_odd:
 ld r22,Y+
 andi r19,0x0f
 mov r21,r22
 andi r21,0xf0
 andi r22,0x0f
.Lencode_lookup:
 or r21,r19
 lsr r19
 lsr r19
 lsl r22
 lsl r22
 or r19,r22
 ldi r30,lo8(po_lines)
 ldi r31,hi8(po_lines)
 add r30,r19
 adc r31,r1
 ld r25,Z
 add r21,r25
 ldi r30,lo8(po_lines+64)
 ldi r31,hi8(po_lines+64)
 add r30,r21
 adc r31,r1
 ld r25,Z
 subi r25,-64
 st X+,r25
 ldi r25,1
 eor r18,r25
 dec r20
 brne .Lencode_loop
 pop r29
 pop r28
.Lencode_return:
 ret
.size CrowdEncode,.-CrowdEncode

/* Epoch-safe transfers without spilling all four C arguments on every row.
 * The kernel SpiRamReadInto/WriteFrom preserve r0, Z and r20..r23 (see their
 * explicit clobber lists in kernel/spiram.s). ReadInto uses LPM Z only as a
 * fixed-cycle delay, without changing Z. The raster IRQ preserves registers.
 * r16 is the only callee-saved register borrowed here; r1 remains zero.
 */
.section .text.CrowdRead,"ax",@progbits
.global CrowdRead
.type CrowdRead,@function
CrowdRead:
 push r16
 mov r0,r24
 movw r30,r18
.Lread_retry:
 lds r16,po_epoch
 movw r18,r30
 mov r24,r0
 call SpiRamReadInto
 lds r25,po_epoch
 cp r16,r25
 brne .Lread_retry
 pop r16
 ret
.size CrowdRead,.-CrowdRead

.section .text.CrowdWrite,"ax",@progbits
.global CrowdWrite
.type CrowdWrite,@function
CrowdWrite:
 tst r18
 breq .Lwrite_return
 push r16
 mov r0,r18
.Lwrite_retry:
 lds r16,po_epoch
 mov r18,r0
 clr r19
 call SpiRamWriteFrom
 lds r25,po_epoch
 cp r16,r25
 brne .Lwrite_retry
 pop r16
.Lwrite_return:
 ret
.size CrowdWrite,.-CrowdWrite
/* Shared palette copies. Caller-saved registers only; no stack, SPI, or IRQ
 * masking. The six body colors must be saved before ring lookup restoration;
 * the 6x6 crowd shadow is copied after the profile palette is installed. */
.section .text.CrowdPalette,"ax",@progbits
.global CrowdPaletteBody
.type CrowdPaletteBody,@function
CrowdPaletteBody:
 ldi r20,1
 ldi r21,15
 ldi XL,lo8(po_storage+588)
 ldi XH,hi8(po_storage+588)
 rjmp .Lpalette_rows
.size CrowdPaletteBody,.-CrowdPaletteBody
.global CrowdPaletteShadow
.type CrowdPaletteShadow,@function
CrowdPaletteShadow:
 ldi r20,6
 ldi r21,10
 ldi XL,lo8(po_storage+552)
 ldi XH,hi8(po_storage+552)
.Lpalette_rows:
 ldi ZL,lo8(po_palette)
 ldi ZH,hi8(po_palette)
 ldi r18,6
.Lpalette_row:
 mov r19,r20
.Lpalette_cell:
 ld r24,Z+
 st X+,r24
 dec r19
 brne .Lpalette_cell
 add ZL,r21
 adc ZH,r1
 dec r18
 brne .Lpalette_row
 ret
.size CrowdPaletteShadow,.-CrowdPaletteShadow

/* Expand the sixteen header colors to the indexed4 lookup. Reading each
 * source once avoids a sixteen-bit shift and address calculation per byte. */
.section .text.CrowdPaletteFill,"ax",@progbits
.global CrowdPaletteFill
.type CrowdPaletteFill,@function
CrowdPaletteFill:
 ldi XL,lo8(po_palette)
 ldi XH,hi8(po_palette)
 ldi ZL,lo8(po_storage+48)
 ldi ZH,hi8(po_storage+48)
 ldi r18,16
.Lpalette_color:
 ld r20,Z+
 ldi r19,16
.Lpalette_repeat:
 st X+,r20
 dec r19
 brne .Lpalette_repeat
 dec r18
 brne .Lpalette_color
 ret
.size CrowdPaletteFill,.-CrowdPaletteFill

