/* Field-local exact foreground key memo. Original ABI: source24,to22,
 * capacity20,work18 -> length24. Only work34 is a cacheable destination.
 * Metadata388:events ptr2,valid,lastY,height,length2,epoch,lowFE,highFE.
 * The event vector is caller-owned18B; Begin invalidates pointer/valid.
 * All other callers tail-call the unchanged checked foreground producer.
 */
#include <avr/io.h>
.section .text.PO_NativeFieldForeground_Memo,"ax",@progbits
.global PO_NativeFieldForeground_Memo
.hidden PO_NativeFieldForeground_Memo
.type PO_NativeFieldForeground_Memo,@function
.macro memo_miss condition
 \condition 1f
 rjmp .Lfgmemo_miss
1:
.endm
PO_NativeFieldForeground_Memo:
 mov r0,r24
 or r0,r25
 brne 1f
 jmp PO_NativeFieldForeground
1:
 mov r0,r18
 or r0,r19
 brne 1f
 jmp PO_NativeFieldForeground
1:
 cpi r20,lo8(307)
 ldi r26,hi8(307)
 cpc r21,r26
 brsh 1f
 jmp PO_NativeFieldForeground
1:
 movw r30,r18
 subi r30,lo8(-432)
 sbci r31,hi8(-432)
 brcs 1f
 jmp PO_NativeFieldForeground
1:
 movw r30,r18
 adiw r30,34
 cp r30,r22
 cpc r31,r23
 breq 1f
 /* A fallback destination may overlap the cached key. Invalidate before
  * forwarding it, so a later canonical call cannot reuse those bytes. */
 movw r30,r18
 subi r30,lo8(-390)
 sbci r31,hi8(-390)
 st Z,r1
 jmp PO_NativeFieldForeground
1:
 /* Parameters20:21 may now be scratch; every miss restores capacity307,
  * which is equivalent for this producer's validated full-size path. */
 movw r30,r18
 subi r30,lo8(-388)
 sbci r31,hi8(-388)
 ldd r26,Z+2
 cpi r26,231
 memo_miss breq
 ldd r26,Z+7
 lds r0,po_epoch
 cp r26,r0
 memo_miss breq
 lds r0,po_native_prepare_open
 tst r0
 memo_miss brne
 ldd r21,Z+3
 inc r21
 movw r30,r24
 ldd r20,Z+2
 cp r20,r21
 memo_miss breq
 cpi r20,80
 memo_miss brsh
 cpi r20,224
 memo_miss brlo
 ldd r21,Z+3
 ldd r26,Z+4
 ldd r27,Z+5
 movw r30,r18
 subi r30,lo8(-388)
 sbci r31,hi8(-388)
 ldd r0,Z+4
 cp r21,r0
 memo_miss breq
 ldd r0,Z+8
 cp r26,r0
 memo_miss breq
 ldd r0,Z+9
 cp r27,r0
 memo_miss breq
 movw r30,r24
 ldd r26,Z+6
 ldd r27,Z+7
 movw r30,r18
 adiw r30,34
 ld r0,Z+
 cp r26,r0
 memo_miss breq
 ld r0,Z
 cp r27,r0
 memo_miss breq
 movw r30,r24
 ld r26,Z
 ldd r27,Z+1
 movw r30,r18
 subi r30,lo8(-428)
 sbci r31,hi8(-428)
 ori r21,192
 ld r0,Z+
 cp r21,r0
 memo_miss breq
 ld r0,Z+
 lds r21,po_epoch
 cp r21,r0
 memo_miss breq
 ld r0,Z+
 cp r26,r0
 memo_miss breq
 ld r0,Z
 cp r27,r0
 memo_miss breq
 /* Adjacent Y without a sprite event has the identical ordered key.
  * The resolved viewport/banks/match were compared above. */
 movw r30,r18
 subi r30,lo8(-388)
 sbci r31,hi8(-388)
 ld r26,Z+
 ld r27,Z
 mov r0,r26
 or r0,r27
 memo_miss brne
 subi r20,80
 mov r30,r20
 andi r30,7
 ldi r21,1
 tst r30
 breq 2f
1:
 lsl r21
 dec r30
 brne 1b
2:
 lsr r20
 lsr r20
 lsr r20
 add r26,r20
 adc r27,r1
 ld r0,X
 and r21,r0
 memo_miss breq
 movw r30,r24
 ldd r20,Z+2
 movw r30,r18
 subi r30,lo8(-388)
 sbci r31,hi8(-388)
 std Z+3,r20
 ldd r24,Z+5
 ldd r25,Z+6
 ret

.Lfgmemo_miss:
 .irp reg,12,13,14,15,28,29
 push r\reg
 .endr
 movw r12,r24
 movw r14,r18
 lds r0,po_epoch
 push r0
 in r28,_SFR_IO_ADDR(SPL)
 in r29,_SFR_IO_ADDR(SPH)
 movw r30,r18
 subi r30,lo8(-390)
 sbci r31,hi8(-390)
 st Z,r1
 ldi r20,lo8(307)
 ldi r21,hi8(307)
 call PO_NativeFieldForeground
 cpi r24,255
 brne 1f
 cpi r25,255
 breq .Lfgmemo_return
1:
 lds r18,po_epoch
 ldd r0,Y+1
 cp r18,r0
 brne .Lfgmemo_return
 lds r0,po_native_prepare_open
 tst r0
 breq .Lfgmemo_return
 movw r30,r14
 subi r30,lo8(-388)
 sbci r31,hi8(-388)
 std Z+5,r24
 std Z+6,r25
 std Z+7,r18
 movw r26,r12
 adiw r26,2
 ld r18,X+
 std Z+3,r18
 ld r18,X+
 std Z+4,r18
 ld r18,X+
 std Z+8,r18
 ld r18,X
 std Z+9,r18
 ldi r18,231
 std Z+2,r18
.Lfgmemo_return:
 pop r0
 .irp reg,29,28,15,14,13,12
 pop r\reg
 .endr
 ret
.size PO_NativeFieldForeground_Memo,.-PO_NativeFieldForeground_Memo
