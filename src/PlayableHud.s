#ifndef PO_RING_CODE_OFFSET
#define PO_RING_CODE_OFFSET 0
#endif
.global po_ring_code_offset
.set po_ring_code_offset,PO_RING_CODE_OFFSET

/* Consume menu input in the original four poll groups. r25:r24 points to
 * $D2, r22 is the logical NES pad. History bit 0 keeps a held confirm or
 * direction consumed until two released polls rearm it. No live RAM moves. */
.section .text.PO_MenuInput,"ax",@progbits
.global PO_MenuInput
.type PO_MenuInput,@function
PO_MenuInput:
 movw r26,r24
 ldi r19,1
 .irp mask,15,128,64,16
 mov r18,r22
 andi r18,\mask
 st X+,r18
 st X+,r19
 .endr
 ret
.size PO_MenuInput,.-PO_MenuInput

/* Blend eight packed 2-bit HUD pixels into base-five triplet codes.
 * pixels=r25:r24, glyph=r23:r22 (first pixel in bits 15:14), shift=r20.
 * Valid shifts 0..2; pixels holds (shift+10)/3 resident ring codes.
 * The crowd build stores those codes with a 64-color palette offset. Fold
 * that offset into lookup addresses and completed stores, without changing
 * the untouched edge pixels or making separate passes over the row.
 * Preserve the leading/trailing background fragments. No SPI/IRQ changes.
 * Reciprocal multiplies implement exact /5 and /25 over codes 0..124.
 */
.section .text.PO_RingGlyph,"ax",@progbits
.global PO_RingGlyph
.type PO_RingGlyph,@function
PO_RingGlyph:
 movw r26,r24
 clr r18
 tst r20
 breq .Lhud_pixels
 ld r30,X
 clr r31
 subi r30,lo8(-(po_ring_codes-PO_RING_CODE_OFFSET))
 sbci r31,hi8(-(po_ring_codes-PO_RING_CODE_OFFSET))
 lpm r18,Z
 ldi r19,41
 cpi r20,1
 breq .Lhud_prefix
 ldi r19,205
.Lhud_prefix:
 mul r18,r19
 mov r18,r1
 lsr r18
 lsr r18
 clr r1
.Lhud_pixels:
 ldi r21,8
 ldi r24,5
.Lhud_pixel:
 clr r19
 lsl r22
 rol r23
 rol r19
 lsl r22
 rol r23
 rol r19
 /* A partial triplet is at most 24: MUL leaves r1 zero. */
 mul r18,r24
 mov r18,r0
 add r18,r19
 inc r20
 cpi r20,3
 brne .Lhud_next
 mov r30,r18
 clr r31
 subi r30,lo8(-(po_ring_inverse))
 sbci r31,hi8(-(po_ring_inverse))
 lpm r19,Z
#if PO_RING_CODE_OFFSET
 subi r19,lo8(-PO_RING_CODE_OFFSET)
#endif
 st X+,r19
 clr r18
 clr r20
.Lhud_next:
 dec r21
 brne .Lhud_pixel
 tst r20
 breq .Lhud_return
 /* Complete the last triplet with the old suffix, modulo 5 or 25. */
 ld r30,X
 clr r31
 subi r30,lo8(-(po_ring_codes-PO_RING_CODE_OFFSET))
 sbci r31,hi8(-(po_ring_codes-PO_RING_CODE_OFFSET))
 lpm r19,Z
 ldi r21,25
 ldi r24,41
 cpi r20,1
 breq .Lhud_suffix
 ldi r21,5
 ldi r24,205
.Lhud_suffix:
 mul r19,r24
 mov r24,r1
 lsr r24
 lsr r24
 mul r24,r21
 sub r19,r0
 mul r18,r21
 add r19,r0
 clr r1
 mov r30,r19
 clr r31
 subi r30,lo8(-(po_ring_inverse))
 sbci r31,hi8(-(po_ring_inverse))
 lpm r19,Z
#if PO_RING_CODE_OFFSET
 subi r19,lo8(-PO_RING_CODE_OFFSET)
#endif
 st X,r19
.Lhud_return:
 ret
.size PO_RingGlyph,.-PO_RingGlyph

/* Return x/3 in r24 and x%3 in r25 for every unsigned byte X.
 * One reciprocal multiply replaces division and duplicated quotient work.
 */
.section .text.PO_RingLayout,"ax",@progbits
.global PO_RingLayout
.type PO_RingLayout,@function
PO_RingLayout:
 mov r25,r24
 ldi r18,171
 mul r24,r18
 mov r24,r1
 lsr r24
 clr r1
 mov r18,r24
 lsl r18
 add r18,r24
 sub r25,r18
 ret
.size PO_RingLayout,.-PO_RingLayout
