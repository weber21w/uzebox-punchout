/* Independent byte-LZ block decoder. Input: po_lines+256, at most 192 bytes;
 * output: po_lines, at most 256 bytes. No extra permanent SRAM.
 * ABI: output size=r25:r24, input bytes=r23:r22, epoch=r20.
 * Returns 1 for a complete block, 0 for invalid/interrupted scratch.
 * All accesses remain bounded even if a raster IRQ clears the input mid-token.
 */
/* The cropped movie keeps the previous output page in po_lines. Its
 * diagnostic redirects this output into the unused tail of po_commands. */
#ifndef PB_OUTPUT
#define PB_OUTPUT po_lines
#endif
#ifdef PB_FIGHT_DECODER
#define PB_Unpack PB_UnpackFight
#endif
.section .text.PB_Unpack,"ax",@progbits
.global PB_Unpack
.type PB_Unpack,@function
.macro PB_GET reg
 cp r28,r22
 cpc r29,r23
 brlo 1f
 rjmp .Lpb_bad
1:
 ld \reg,Y+
.endm
PB_Unpack:
 push r14
 push r15
 push r28
 push r29
 ldi r26,lo8(PB_OUTPUT)
 ldi r27,hi8(PB_OUTPUT)
 add r24,r26
 adc r25,r27
 movw r14,r24
 ldi r28,lo8(po_lines+256)
 ldi r29,hi8(po_lines+256)
 add r22,r28
 adc r23,r29
 clr r19
.Lpb_token:
 lds r21,po_epoch
 cp r21,r20
 breq 1f
 rjmp .Lpb_bad
1:
 tst r19
 brne .Lpb_have_flags
 PB_GET r18
 ldi r19,8
.Lpb_have_flags:
 lsr r18
 dec r19
 brcs .Lpb_match
 PB_GET r0
 st X+,r0
 rjmp .Lpb_next
.Lpb_match:
 PB_GET r30
 PB_GET r21
 mov r31,r21
 andi r31,63
 breq 1f
 rjmp .Lpb_bad
1:
 inc r30
 brne 1f
 rjmp .Lpb_bad
1:
 swap r21
 lsr r21
 lsr r21
 andi r21,3
 subi r21,-3
 cpi r21,6
 brne .Lpb_length
 PB_GET r0
 add r21,r0
 brcc .Lpb_length
 rjmp .Lpb_bad
.Lpb_length:
 /* Validate the output end before changing X. */
 mov r0,r30
 movw r30,r26
 add r30,r21
 adc r31,r1
 cp r14,r30
 cpc r15,r31
 brsh 1f
 rjmp .Lpb_bad
1:
 movw r30,r26
 sub r30,r0
 sbc r31,r1
 subi r30,lo8(PB_OUTPUT)
 sbci r31,hi8(PB_OUTPUT)
 brcc 1f
 rjmp .Lpb_bad
1:
 subi r30,lo8(-(PB_OUTPUT))
 sbci r31,hi8(-(PB_OUTPUT))
.Lpb_copy:
 ld r0,Z+
 st X+,r0
 dec r21
 brne .Lpb_copy
.Lpb_next:
 cp r26,r14
 cpc r27,r15
 brlo .Lpb_again
 lds r21,po_epoch
 cp r21,r20
 brne .Lpb_bad
 cp r28,r22
 cpc r29,r23
 brne .Lpb_bad
 ldi r24,1
 rjmp .Lpb_return
.Lpb_again:
 rjmp .Lpb_token
.Lpb_bad:
 clr r24
.Lpb_return:
 pop r29
 pop r28
 pop r15
 pop r14
 ret
.size PB_Unpack,.-PB_Unpack
#ifndef PB_FIGHT_DECODER

/* Diagnostic cache layout: 96 pages at SPI $18000, full virtual page map in
 * po_lines. ABI: height=r24, epoch=r22. Validate both pages of boundary rows
 * before changing any commands. Return 1=ready, 2=missing, 0=IRQ retry.
 * Cross-page rows retain virtual addresses for the caller's patch copier.
 */
.section .text.PB_MapRows,"ax",@progbits
.global PB_MapRows
.type PB_MapRows,@function
.macro PB_MAP_INDEX
 clr r25
 sbrc r20,7
 inc r25
 subi r21,128
 sbci r25,0
 ldi r30,lo8(po_lines)
 ldi r31,hi8(po_lines)
 add r30,r21
 adc r31,r25
.endm
.macro PB_MAP_EPOCH
 lds r23,po_epoch
 cp r23,r22
 breq 1f
 rjmp .Lmap_interrupted
1:
.endm
PB_MapRows:
 mov r18,r24
 mov r19,r24
 ldi r26,lo8(po_commands)
 ldi r27,hi8(po_commands)
.Lmap_validate:
 PB_MAP_EPOCH
 ld r0,X+
 ld r21,X+
 ld r20,X
 PB_MAP_INDEX
 ld r23,Z
 cpi r23,96
 brlo 1f
 rjmp .Lmap_missing
1:
 mov r24,r0
 cpi r24,225
 brlo .Lmap_valid_next
 adiw r30,1
 ld r23,Z
 cpi r23,96
 brlo .Lmap_valid_next
 rjmp .Lmap_missing
.Lmap_valid_next:
 adiw r26,4
 dec r19
 brne .Lmap_validate
 mov r19,r18
 ldi r26,lo8(po_commands)
 ldi r27,hi8(po_commands)
.Lmap_publish:
 PB_MAP_EPOCH
 ld r0,X+
 ld r21,X+
 ld r20,X
 mov r24,r0
 cpi r24,225
 brsh .Lmap_publish_next
 PB_MAP_INDEX
 ld r23,Z
 subi r23,-128
 sbiw r26,1
 st X+,r23
 ori r20,128
 st X,r20
.Lmap_publish_next:
 adiw r26,4
 dec r19
 brne .Lmap_publish
 PB_MAP_EPOCH
 ldi r24,1
 ret
.Lmap_missing:
 PB_MAP_EPOCH
 ldi r24,2
 ret
.Lmap_interrupted:
 clr r24
 ret
.size PB_MapRows,.-PB_MapRows

/* The 24-bit SPI address already occupies bank r24 and low address r23:r22
 * under the AVR C ABI. Hardware sequential reads carry across $ffff, so no
 * 32-bit C split loop is necessary. Callers supply bounded 128-KiB addresses.
 * Keep the zero-length no-op and the existing epoch-safe transfer wrappers.
 */
.section .text.pb_read,"ax",@progbits
.global pb_read
.type pb_read,@function
pb_read:
 mov r25,r18
 or r25,r19
 breq .Ltransfer_empty
 jmp CrowdRead
.Ltransfer_empty:
 ret
.size pb_read,.-pb_read

.section .text.pb_write,"ax",@progbits
.global pb_write
.type pb_write,@function
pb_write:
 jmp CrowdWrite
.size pb_write,.-pb_write

/* Scatter tightly packed opponent rows into the first three fields of each
 * six-byte scanline command. Mac's executable fields are never touched.
 * ABI: source=r25:r24, first row=r22, row count=r20. Count zero is a no-op.
 */
.section .text.PB_ScatterRows,"ax",@progbits
.global PB_ScatterRows
.type PB_ScatterRows,@function
PB_ScatterRows:
 tst r20
 breq .Lscatter_done
 movw r30,r24
 ldi r18,6
 mul r22,r18
 ldi r26,lo8(po_commands)
 ldi r27,hi8(po_commands)
 add r26,r0
 adc r27,r1
 clr r1
.Lscatter_row:
 .rept 3
 ld r0,Z+
 st X+,r0
 .endr
 adiw r26,3
 dec r20
 brne .Lscatter_row
.Lscatter_done:
 ret
.size PB_ScatterRows,.-PB_ScatterRows

/* Transfer page ownership and clear the pending set in one pass. These maps
 * are main-thread state; video interrupts do not read or write them.
 */
.section .text.PB_CommitPins,"ax",@progbits
.global PB_CommitPins
.type PB_CommitPins,@function
PB_CommitPins:
 ldi r26,lo8(pb_active_pins)
 ldi r27,hi8(pb_active_pins)
 ldi r30,lo8(pb_build_pins)
 ldi r31,hi8(pb_build_pins)
 ldi r18,12
.Lpin_transfer:
 ld r0,Z
 st X+,r0
 st Z+,r1
 dec r18
 brne .Lpin_transfer
 ret
.size PB_CommitPins,.-PB_CommitPins

/* Register-valued one-byte transfers avoid an SRAM temporary and a counted
 * transfer loop for descriptor deltas and cache metadata. Kernel byte helpers
 * preserve address/value registers; retry the byte if a raster IRQ took SPI.
 */
.section .text.PB_ReadByte,"ax",@progbits
.global PB_ReadByte
.type PB_ReadByte,@function
PB_ReadByte:
 push r16
 mov r0,r24
.Lbyte_read_retry:
 lds r16,po_epoch
 mov r24,r0
 call SpiRamReadU8
 lds r25,po_epoch
 cp r16,r25
 brne .Lbyte_read_retry
 pop r16
 ret
.size PB_ReadByte,.-PB_ReadByte

.section .text.PB_WriteByte,"ax",@progbits
.global PB_WriteByte
.type PB_WriteByte,@function
PB_WriteByte:
 push r16
 mov r0,r24
.Lbyte_write_retry:
 lds r16,po_epoch
 mov r24,r0
 call SpiRamWriteU8
 lds r25,po_epoch
 cp r16,r25
 brne .Lbyte_write_retry
 pop r16
 ret
.size PB_WriteByte,.-PB_WriteByte

/* Overlapping SPI descriptor-plane match: dest=r25:r22, byte distance=r20,
 * count=r18. Each read follows the previous completed write, preserving
 * distance-one expansion. Caller validates distance and row-count bounds.
 */
.section .text.PB_PlaneMatch,"ax",@progbits
.global PB_PlaneMatch
.type PB_PlaneMatch,@function
PB_PlaneMatch:
 tst r18
 breq .Lplane_match_empty
 push r16
 /* The kernel byte helpers clobber only r24/r25 (read) or r25 (write),
  * including spiram_address. Keep both cursors in X/Z and banks in r0/r21;
  * only the captured epoch needs a callee-saved register. */
 movw r26,r22
 mov r21,r24
 movw r30,r22
 mov r19,r18
 ldi r18,3
 mul r20,r18
 sub r30,r0
 sbc r31,r1
 mov r0,r24
 clr r1
 sbc r0,r1
.Lplane_match_read:
 lds r16,po_epoch
 movw r22,r30
 mov r24,r0
 call SpiRamReadU8
 lds r25,po_epoch
 cp r16,r25
 brne .Lplane_match_read
 mov r20,r24
.Lplane_match_write:
 lds r16,po_epoch
 movw r22,r26
 mov r24,r21
 call SpiRamWriteU8
 lds r25,po_epoch
 cp r16,r25
 brne .Lplane_match_write
 adiw r30,3
 adc r0,r1
 adiw r26,3
 adc r21,r1
 dec r19
 brne .Lplane_match_read
 pop r16
.Lplane_match_empty:
 ret
.size PB_PlaneMatch,.-PB_PlaneMatch

/* Cache ownership bits. Sharing the flash mask lookup avoids C's repeated
 * variable-width shifts. Valid slot range is 0..95; result is a bit mask.
 * These maps belong to the foreground; raster IRQs never modify them. */
.section .text.pb_pin,"ax",@progbits
.global pb_pin
.type pb_pin,@function
pb_pin:
 rcall .Lpin_mask
 subi r30,lo8(-(pb_build_pins))
 sbci r31,hi8(-(pb_build_pins))
 ld r24,Z
 or r24,r18
 st Z,r24
 ret
.size pb_pin,.-pb_pin

.global pb_pinned
.type pb_pinned,@function
pb_pinned:
 rcall .Lpin_mask
 subi r30,lo8(-(pb_active_pins))
 sbci r31,hi8(-(pb_active_pins))
 ld r25,Z
 ldi r30,lo8(pb_build_pins)
 ldi r31,hi8(pb_build_pins)
 add r30,r24
 adc r31,r1
 ld r24,Z
 or r24,r25
 and r24,r18
 ret
.size pb_pinned,.-pb_pinned
#endif

.Lpin_mask:
 mov r25,r24
 andi r25,7
 ldi r30,lo8(.Lpin_masks)
 ldi r31,hi8(.Lpin_masks)
 add r30,r25
 adc r31,r1
 lpm r18,Z
 lsr r24
 lsr r24
 lsr r24
 mov r30,r24
 clr r31
 ret
.Lpin_masks:
 .byte 1,2,4,8,16,32,64,128
