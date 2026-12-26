/* Private validated-input helper: old24/new22/height20/mask18 -> bool24.
 * Caller owns disjoint old/new256-byte readable OAM and30-byte writable mask;
 * inputs and image stay immutable. All64 sprites count, including invisible
 * helpers and X-only changes. Bits cover output lines1..240, indexedY-1.
 * Changing sprite-zero Y or viewport/shadow requires an ALL-ONES mask at
 * the caller: this helper only marks old/new sprite evaluation intervals.
 */
.section .text.PO_NativeMapper_Dirty240,"ax",@progbits
.global PO_NativeMapper_Dirty240
.hidden PO_NativeMapper_Dirty240
.type PO_NativeMapper_Dirty240,@function
PO_NativeMapper_Dirty240:
 cpi r20,8
 breq 1f
 cpi r20,16
 breq 1f
 clr r24
 ret
1:
 .irp reg,2,3,4,5,6,7,8,9,10,11
 push r\reg
 .endr
 movw r2,r24
 movw r4,r22
 movw r6,r18
 mov r8,r20
 movw r30,r6
 ldi r18,30
1:
 st Z+,r1
 dec r18
 brne 1b
 ldi r18,64
 mov r9,r18
.Ldirty_sprite:
 movw r26,r2
 movw r30,r4
 ld r10,X
 ld r11,Z
 clr r20
 .rept 4
 ld r18,X+
 ld r19,Z+
 eor r18,r19
 or r20,r18
 .endr
 movw r2,r26
 movw r4,r30
 tst r20
 breq .Ldirty_next
 mov r24,r10
 rcall .Ldirty_span
 mov r24,r11
 rcall .Ldirty_span
.Ldirty_next:
 dec r9
 brne .Ldirty_sprite
 ldi r24,1
 .irp reg,11,10,9,8,7,6,5,4,3,2
 pop r\reg
 .endr
 ret
.Ldirty_span:
 cpi r24,240
 brsh .Ldirty_span_done
 mov r20,r24
 add r20,r8
 brcs 1f
 cpi r20,241
 brlo 2f
1:
 ldi r20,240
2:
 dec r20
 mov r21,r20
 andi r21,7
 mov r22,r24
 andi r22,7
 ldi r30,lo8(.Ldirty_first)
 ldi r31,hi8(.Ldirty_first)
 add r30,r22
 adc r31,r1
 lpm r18,Z
 ldi r30,lo8(.Ldirty_last)
 ldi r31,hi8(.Ldirty_last)
 add r30,r21
 adc r31,r1
 lpm r19,Z
 .rept 3
 lsr r24
 lsr r20
 .endr
 movw r30,r6
 add r30,r24
 adc r31,r1
 cp r24,r20
 brne .Ldirty_multiple
 and r18,r19
 ld r21,Z
 or r21,r18
 st Z,r21
 ret
.Ldirty_multiple:
 ld r21,Z
 or r21,r18
 st Z+,r21
 inc r24
 cp r24,r20
 breq 1f
 ldi r21,255
 st Z+,r21
1:
 ld r21,Z
 or r21,r19
 st Z,r21
.Ldirty_span_done:
 ret
.size PO_NativeMapper_Dirty240,.-PO_NativeMapper_Dirty240
.section .progmem.data.NativeMapperDirtyMasks,"a",@progbits
.Ldirty_first:
 .byte 255,254,252,248,240,224,192,128
.Ldirty_last:
 .byte 1,3,7,15,31,63,127,255
