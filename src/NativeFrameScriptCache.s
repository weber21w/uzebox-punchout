/* Private resident ROM stream reader: VM24,pc22 ->byte24.
 * Exact full virtual block + selected-match key, no hash or epoch-only key.
 * Cache is exclusively owned VM capture storage, immutable after ready-last.
 * IRQs never own it; frame epochs do not invalidate immutable source bytes.
 * Misses use the original epoch-retrying physical reader and do not evict the
 * shared Mac/table byte cache. Only the six paired ROM factories supply data.
 */
#include "NativeFrameScriptCache.h"
.section .text.PO_NativeFrameScript_Read,"ax",@progbits
.global PO_NativeFrameScript_Read
.hidden PO_NativeFrameScript_Read
.type PO_NativeFrameScript_Read,@function
PO_NativeFrameScript_Read:
 mov r0,r24
 or r0,r25
 breq .Lfread_zero
 movw r30,r24
 ldd r18,Z+4
 ldd r19,Z+5
 mov r0,r18
 or r0,r19
 breq .Lfread_zero
 ldd r20,Z+3
 cp r22,r20
 brsh .Lfread_zero
 cpi r19,128
 brlo .Lfread_format
 cpi r19,160
 brsh .Lfread_format
 add r18,r22
 adc r19,r1
 cpi r19,160
 brsh .Lfread_format
 mov r26,r18
 andi r18,240
 ldd r20,Z+PO_FRAME_CACHE_AT
 cpi r20,PO_FRAME_CACHE_READY
 brne .Lfread_miss
 ldd r20,Z+22
 cp r20,r18
 brne .Lfread_miss
 ldd r20,Z+23
 cp r20,r19
 brne .Lfread_miss
 lds r21,po_opponent
 ldd r20,Z+21
 cp r20,r21
 brne .Lfread_miss
.Lfread_hit:
 andi r26,15
 subi r26,-PO_FRAME_CACHE_DATA
 add r30,r26
 adc r31,r1
 ld r24,Z
 ret
.Lfread_zero:
 clr r24
 ret
.Lfread_format:
 ldi r20,31
 sts po_error,r20
 clr r24
 ret
.Lfread_miss:
 push r16
 push r28
 push r29
 movw r28,r30
 mov r16,r26
 std Y+PO_FRAME_CACHE_AT,r1
 lds r20,po_opponent
 std Y+21,r20
 std Y+22,r18
 std Y+23,r19
 movw r24,r18
 movw r22,r28
 subi r22,-PO_FRAME_CACHE_DATA
 sbci r23,255
 call PO_NativeFrameScript_ReadBlock
 tst r24
 breq .Lfread_return
 lds r20,po_opponent
 ldd r21,Y+21
 cp r20,r21
 brne .Lfread_owner
 ldi r20,PO_FRAME_CACHE_READY
 std Y+PO_FRAME_CACHE_AT,r20
 movw r30,r28
 mov r26,r16
 andi r26,15
 subi r26,-PO_FRAME_CACHE_DATA
 add r30,r26
 adc r31,r1
 ld r24,Z
 rjmp .Lfread_return
.Lfread_owner:
 ldi r20,31
 sts po_error,r20
 clr r24
.Lfread_return:
 pop r29
 pop r28
 pop r16
 ret
.size PO_NativeFrameScript_Read,.-PO_NativeFrameScript_Read
