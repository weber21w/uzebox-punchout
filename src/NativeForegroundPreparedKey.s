/* Private preparation ABI: source24/work22 -> normalized-key length24.
 * Begin must have produced the paired0xE0 mapper cache for immutable OAM.
 * Work has432 bytes. The checked field selector writes its full key at21,
 * then this consumer normalizes it to the original compact key at18.
 * Temporary21..327 and compact18..266 leave events0..17 and mapper348..431
 * intact. No foreground memo may be live during this preparation phase.
 * The public bounded foreground-key ABI remains unchanged.
 */
.section .text.PO_NativeForegroundPrepared_Key,"ax",@progbits
.global PO_NativeForegroundPrepared_Key
.hidden PO_NativeForegroundPrepared_Key
.type PO_NativeForegroundPrepared_Key,@function
PO_NativeForegroundPrepared_Key:
 .irp reg,12,13,14,15,16,17,28,29
 push r\reg
 .endr
 movw r14,r22
 movw r18,r22
 subi r22,lo8(-21)
 sbci r23,hi8(-21)
 ldi r20,lo8(307)
 ldi r21,hi8(307)
 call PO_NativeFieldForeground
 cpi r24,255
 brne 1f
 cpi r25,255
 brne 1f
 rjmp .Lfpk_return
1:
 cpi r24,2
 brne .Lfpk_nonempty
 tst r25
 brne .Lfpk_nonempty
 clr r24
 rjmp .Lfpk_return
.Lfpk_nonempty:
 /* Find X bounds and count. The complete selector has already preserved
  * original sprite order, source-bank resolution and vertical phase. */
 movw r30,r14
 adiw r30,21
 movw r26,r30
 add r26,r24
 adc r27,r25
 adiw r30,2
 ldd r17,Z+2
 ldd r18,Z+3
 sbrc r18,7
 neg r17
 andi r17,7
 ldi r24,239
 mov r13,r24
 ldi r16,9
 clr r12
.Lfpk_bounds:
 ldd r18,Z+4
 cp r18,r13
 brsh 1f
 mov r13,r18
1:
 cp r16,r18
 brsh 1f
 mov r16,r18
1:
 inc r12
 adiw r30,5
 cp r30,r26
 cpc r31,r27
 brlo .Lfpk_bounds
 /* Store the original five-byte header after consuming the full header.
  * Both input and output sprite arrays start atwork23. Reading five bytes
  * before writing four makes the forward in-place compaction safe. */
 movw r30,r14
 adiw r30,18
 st Z+,r13
 st Z+,r17
 st Z+,r12
 ldi r18,16
 cp r13,r18
 brlo 1f
 clr r18
 rjmp 2f
1:
 sub r18,r13
2:
 st Z+,r18
 ldi r18,232
 cp r16,r18
 brsh 1f
 clr r18
 rjmp 2f
1:
 mov r18,r16
 subi r18,232
2:
 st Z+,r18
 movw r26,r30
 movw r28,r30
 mov r25,r12
.Lfpk_compact:
 ld r18,X+
 ld r19,X+
 ld r20,X+
 ld r21,X+
 ld r22,X+
 sbrc r21,7
 add r20,r17
 sbrs r21,7
 sub r20,r17
 andi r20,7
 lsl r20
 lsl r20
 andi r21,195
 or r20,r21
 sub r22,r13
 st Y+,r18
 st Y+,r19
 st Y+,r20
 st Y+,r22
 dec r25
 brne .Lfpk_compact
 mov r24,r12
 lsl r24
 lsl r24
 subi r24,-5
 /* r25 reaches zero through the compaction loop. */
.Lfpk_return:
 .irp reg,29,28,17,16,15,14,13,12
 pop r\reg
 .endr
 ret
.size PO_NativeForegroundPrepared_Key,.-PO_NativeForegroundPrepared_Key
