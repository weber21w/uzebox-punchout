/* glyph25:24/fine22/match20/result19:18 -> five-byte row.
 * Every table byte is immutable LPM data. No saved regs, SPI or static SRAM.
 */
.section .text.PO_NativeReferee_Select,"ax",@progbits
.global PO_NativeReferee_Select
.type PO_NativeReferee_Select,@function
PO_NativeReferee_Select:
 tst r25
 brne .Lref_bad_early
 cpi r24,169
 brlo .Lref_bad_early
 cpi r24,215
 brsh .Lref_bad_early
 cpi r22,8
 brsh .Lref_bad_early
 cpi r20,14
 brsh .Lref_bad_early
 mov r0,r18
 or r0,r19
 breq .Lref_bad_early
 movw r26,r18
 subi r24,169
 lsl r24
 ldi r30,lo8(po_native_referee_roots)
 ldi r31,hi8(po_native_referee_roots)
 add r30,r24
 adc r31,r1
 lpm r18,Z+
 lpm r19,Z
 movw r30,r18
 lsl r22
 lsl r22
 add r30,r22
 adc r31,r1
 lpm r18,Z+
 lpm r19,Z+
 lpm r22,Z+
 lpm r23,Z
 sbrs r19,7
 rjmp .Lref_font
 /* Heavy ordinal is0..21. Each profile has22 record16/signedX entries. */
 andi r19,127
 ldi r25,66
 mul r20,r25
 ldi r30,lo8(po_native_referee_sources)
 ldi r31,hi8(po_native_referee_sources)
 add r30,r0
 adc r31,r1
 clr r1
 mov r24,r18
 lsl r24
 add r24,r18
 add r30,r24
 adc r31,r1
 lpm r18,Z+
 lpm r19,Z+
 lpm r22,Z
 ldi r23,64
 ldi r24,1
 rjmp .Lref_store
.Lref_bad_early:
 clr r24
 ret
.Lref_font:
 clr r24
.Lref_store:
 st X+,r18
 st X+,r19
 st X+,r22
 st X+,r23
 st X,r24
 ldi r24,1
 ret
.size PO_NativeReferee_Select,.-PO_NativeReferee_Select
