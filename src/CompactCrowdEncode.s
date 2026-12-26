/* Native triplet encoding with a page-aligned code table.
 * ABI and nibble order match CrowdEncode. Displacements at po_lines
 * must stay within one page; the linker helper checks this constraint.
 * The 256-byte code table starts at po_crowd_lookup. Alternate the two
 * nibble paths directly, avoiding a parity test/toggle for every triplet. */
.macro compact_lookup
 or r21,r19
 lsr r19
 lsr r19
 lsl r22
 lsl r22
 or r19,r22
 ldi r30,lo8(po_lines)
 ldi r31,hi8(po_lines)
 add r30,r19
 ld r25,Z
 add r21,r25
 mov r30,r21
 ldi r31,hi8(po_crowd_lookup)
 ld r25,Z
 subi r25,-64
 st X+,r25
.endm
.section .text.CompactCrowdEncode,"ax",@progbits
.global CompactCrowdEncode
.type CompactCrowdEncode,@function
CompactCrowdEncode:
 tst r20
 brne .Lencode_start
 ret
.Lencode_start:
 push r28
 push r29
 movw r26,r24
 movw r28,r22
 tst r18
 brne .Lencode_odd
.Lencode_even:
 ld r19,Y+
 ld r22,Y
 mov r21,r19
 andi r21,0x0f
 swap r21
 swap r19
 andi r19,0x0f
 swap r22
 andi r22,0x0f
 compact_lookup
 dec r20
 breq .Lencode_done
.Lencode_odd:
 ld r19,Y+
 ld r22,Y+
 andi r19,0x0f
 mov r21,r22
 andi r21,0xf0
 andi r22,0x0f
 compact_lookup
 dec r20
 brne .Lencode_even
.Lencode_done:
 pop r29
 pop r28
 ret
.size CompactCrowdEncode,.-CompactCrowdEncode
