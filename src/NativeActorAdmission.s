/* Private immutable-field admission: normalized foreground from the checked
 * producer, reader24/key22/foreground20/length18/to16/work14.
 * Two formerly unused glyph-memo bytes: work357=left+8 (255 invalid),
 * work367=min(spriteX-8) for front sprites with spriteX>left+8, else255.
 * Key replacement and every Begin invalidate357. Fine-row width is never
 * approximated. Non-solo cases retain the original checked selector.
 */
#include <avr/io.h>
.section .native_fg_key,"ax",@progbits
.global PO_NativeActor_FindField
.hidden PO_NativeActor_FindField
.type PO_NativeActor_FindField,@function
.macro admission_fallback condition
 \condition 1f
 rjmp .Ladmission_fallback
1:
.endm
PO_NativeActor_FindField:
 movw r30,r22
 ldd r26,Z+2
 ldd r27,Z+3
 or r26,r27
 brne .Ladmission_original
 ld r26,Z
 ldd r27,Z+1
 or r26,r27
 breq .Ladmission_original
 ldd r26,Z+5
 subi r26,9
 cpi r26,8
 brsh .Ladmission_original
 ldd r26,Z+6
 tst r26
 brne .Ladmission_original
 movw r30,r24
 ldd r26,Z+27
 tst r26
 breq .Ladmission_enter
.Ladmission_original:
 jmp PO_NativeActor_Find
.Ladmission_enter:
 .irp reg,6,7,8,9,10,11,12,13,14,15,16,17,28,29
 push r\reg
 .endr
 in r28,_SFR_IO_ADDR(SPL)
 in r29,_SFR_IO_ADDR(SPH)
 sbiw r28,5
 in r0,_SFR_IO_ADDR(SREG)
 cli
 out _SFR_IO_ADDR(SPH),r29
 out _SFR_IO_ADDR(SREG),r0
 out _SFR_IO_ADDR(SPL),r28
 movw r6,r22
 movw r8,r20
 movw r10,r18
 movw r12,r24
 movw r30,r6
 ld r24,Z
 ldd r25,Z+1
 movw r30,r12
 ldd r18,Z+14
 ldd r19,Z+15
 cp r18,r24
 cpc r19,r25
 admission_fallback brsh
 movw r30,r6
 ldd r22,Z+4
 movw r20,r28
 subi r20,lo8(-1)
 sbci r21,hi8(-1)
 call PO_NativeSoloMac_Select
 tst r24
 admission_fallback brne
 /* Query coordinate = original Mac left +8, in0..224 after bounds.
  * The same encoding makes a front sprite eligible iff X>query. */
 movw r30,r6
 ldd r24,Z+5
 clr r25
 .rept 3
 lsl r24
 .endr
 subi r24,lo8(-184)
 sbci r25,hi8(-184)
 movw r30,r8
 ldd r18,Z+1
 sub r24,r18
 sbc r25,r1
 tst r25
 admission_fallback breq
 cpi r24,225
 admission_fallback brlo
 mov r18,r24
 ldd r19,Y+4
 add r19,r18
 admission_fallback brcc
 cpi r19,225
 admission_fallback brlo
 movw r30,r14
 subi r30,lo8(-357)
 sbci r31,hi8(-357)
 ld r24,Z
 cp r24,r18
 breq .Ladmission_cached
 movw r26,r8
 adiw r26,2
 movw r22,r10
 subi r22,2
 sbci r23,0
 ldi r20,255
 mov r24,r22
 or r24,r23
 breq .Ladmission_store
.Ladmission_scan:
 adiw r26,3
 ld r21,X+
 ld r24,X+
 sbrc r21,5
 rjmp .Ladmission_next
 cp r18,r24
 brsh .Ladmission_next
 subi r24,8
 cp r24,r20
 brsh .Ladmission_next
 mov r20,r24
.Ladmission_next:
 subi r22,5
 sbci r23,0
 brne .Ladmission_scan
.Ladmission_store:
 movw r30,r14
 subi r30,lo8(-357)
 sbci r31,hi8(-357)
 st Z,r18
 adiw r30,10
 st Z,r20
 rjmp .Ladmission_compare
.Ladmission_cached:
 adiw r30,10
 ld r20,Z
.Ladmission_compare:
 cp r20,r19
 admission_fallback brsh
 /* Exact original virtual Mac selection; no clip, bytes/count/index/flags. */
 movw r30,r6
 ld r24,Z
 ldd r25,Z+1
 .rept 3
 lsl r24
 rol r25
 .endr
 ldd r18,Z+4
 or r24,r18
 ori r25,128
 movw r26,r16
 st X+,r24
 st X+,r25
 .rept 5
 st X+,r1
 .endr
 ldi r24,1
 rjmp .Ladmission_return
.Ladmission_fallback:
 /* Trusted normalized input follows the exact original fallback, including
  * explicit-empty-header normalization. Discard this frame before lookup. */
 movw r24,r12
 movw r22,r6
 movw r20,r8
 movw r18,r10
 cpi r18,2
 cpc r19,r1
 brne 1f
 clr r18
 clr r19
 clr r20
 clr r21
1:
 adiw r28,5
 in r0,_SFR_IO_ADDR(SREG)
 cli
 out _SFR_IO_ADDR(SPH),r29
 out _SFR_IO_ADDR(SREG),r0
 out _SFR_IO_ADDR(SPL),r28
 .irp reg,29,28,17,16,15,14,13,12,11,10,9,8,7,6
 pop r\reg
 .endr
 jmp PO_NativeRowExtended_Find
.Ladmission_return:
 adiw r28,5
 in r0,_SFR_IO_ADDR(SREG)
 cli
 out _SFR_IO_ADDR(SPH),r29
 out _SFR_IO_ADDR(SREG),r0
 out _SFR_IO_ADDR(SPL),r28
 .irp reg,29,28,17,16,15,14,13,12,11,10,9,8,7,6
 pop r\reg
 .endr
 ret
.size PO_NativeActor_FindField,.-PO_NativeActor_FindField
