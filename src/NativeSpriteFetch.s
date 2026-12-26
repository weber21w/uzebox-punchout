/* Selected sprite address planning and ordered MMC2 latch transfers. */
#include "NativeSpriteFetch.h"
.macro fetch_require condition,target
 \condition 1f
 rjmp \target
1:
.endm
.section .text.PO_NativeSpriteFetch,"ax",@progbits
.global PO_NativeSpriteFetch_Plan
.type PO_NativeSpriteFetch_Plan,@function
PO_NativeSpriteFetch_Plan:
 ldi r21,0
 rjmp .Lfetch_enter
.global PO_NativeSpriteFetch_PreRender
.type PO_NativeSpriteFetch_PreRender,@function
PO_NativeSpriteFetch_PreRender:
 ldi r21,1
.Lfetch_enter:
 mov r0,r24
 or r0,r25
 fetch_require brne,.Lfetch_bad
 push r13
 push r28
 push r29
 mov r13,r21
 movw r28,r24
 ldd r18,Y+6
 cpi r18,9
 fetch_require brlo,.Lfetch_bad_header
 ldd r20,Y+8
 cpi r20,8
 breq .Lfetch_height
 cpi r20,16
 fetch_require breq,.Lfetch_bad_header
.Lfetch_height:
 ldd r19,Y+9
 cpi r19,4
 fetch_require brlo,.Lfetch_bad_header
 ldd r24,Y+14
 cpi r24,2
 fetch_require brlo,.Lfetch_bad_header
 tst r13
 brne .Lfetch_count
 ldd r24,Y+7
 cpi r24,241
 fetch_require brlo,.Lfetch_bad_header
 tst r24
 brne .Lfetch_count
 tst r18
 fetch_require breq,.Lfetch_bad_header
.Lfetch_count:
 tst r18
 brne .Lfetch_full
 rjmp .Lfetch_dummy
.Lfetch_full:
 push r14
 push r15
 push r16
 push r17
 ld r14,Y
 ldd r15,Y+1
 mov r0,r14
 or r0,r15
 fetch_require brne,.Lfetch_bad_full
 ldd r16,Y+2
 ldd r17,Y+3
 mov r0,r16
 or r0,r17
 fetch_require brne,.Lfetch_bad_full
 ldd r26,Y+4
 ldd r27,Y+5
 tst r13
 brne .Lfetch_loop
 mov r0,r26
 or r0,r27
 fetch_require brne,.Lfetch_bad_full
.Lfetch_loop:
 movw r30,r16
 ld r24,Z+
 movw r16,r30
 cpi r24,64
 fetch_require brlo,.Lfetch_bad_full
 lsl r24
 lsl r24
 movw r30,r14
 add r30,r24
 adc r31,r1
 ld r20,Z+
 ld r21,Z+
 ld r22,Z+
 ld r23,Z
 tst r13
 brne .Lfetch_stale_row
 ldd r24,Y+7
 cp r20,r24
 fetch_require brlo,.Lfetch_bad_full
 sub r24,r20
 dec r24
 ldd r25,Y+8
 cp r24,r25
 fetch_require brlo,.Lfetch_bad_full
 sbrs r22,7
 rjmp .Lfetch_row_ready
 dec r25
 sub r25,r24
 mov r24,r25
 rjmp .Lfetch_row_ready
.Lfetch_stale_row:
 ldi r24,255
 sub r24,r20
 sbrs r22,7
 rjmp .Lfetch_row_ready
 ldd r24,Y+8
 add r24,r20
.Lfetch_row_ready:
 tst r13
 brne .Lfetch_address
 st X+,r22
 st X+,r23
.Lfetch_address:
 ldd r20,Y+14
 ldd r25,Y+8
 cpi r25,16
 brne .Lfetch_tile
 mov r20,r21
 andi r20,1
 andi r21,254
.Lfetch_tile:
 mov r22,r21
 swap r22
 andi r22,240
 mov r23,r21
 swap r23
 andi r23,15
 tst r20
 breq .Lfetch_row_offset
 ori r23,16
.Lfetch_row_offset:
 add r22,r24
 adc r23,r1
 cpi r25,16
 brne .Lfetch_address_ready
 cpi r24,8
 brlo .Lfetch_address_ready
 subi r22,-8
 sbci r23,hi8(-8)
.Lfetch_address_ready:
 tst r13
 brne .Lfetch_before_high
 mov r30,r19
 tst r20
 breq .Lfetch_low_bank
 lsr r30
 andi r30,1
 ori r30,2
 rjmp .Lfetch_bank
.Lfetch_low_bank:
 andi r30,1
.Lfetch_bank:
 clr r31
 add r30,r28
 adc r31,r29
 ldd r25,Z+10
 st X+,r22
 mov r24,r25
 swap r24
 andi r24,240
 mov r21,r23
 andi r21,15
 or r24,r21
 st X+,r24
 swap r25
 andi r25,1
 st X+,r25
 rjmp .Lfetch_high
.Lfetch_before_high:
 rcall .Lfetch_apply
.Lfetch_high:
 subi r22,-8
 sbci r23,hi8(-8)
 rcall .Lfetch_apply
 dec r18
 breq .Lfetch_dummy
 rjmp .Lfetch_loop
.Lfetch_dummy:
 ldd r20,Y+8
 cpi r20,16
 brne .Lfetch_result
 ldd r24,Y+6
 cpi r24,8
 brsh .Lfetch_result
 tst r13
 brne .Lfetch_empty_fe
 ldd r24,Y+7
 tst r24
 breq .Lfetch_result
.Lfetch_empty_fe:
 ori r19,2
.Lfetch_result:
 mov r24,r19
 ldd r18,Y+6
 tst r18
 breq .Lfetch_header_exit
.Lfetch_full_exit:
 pop r17
 pop r16
 pop r15
 pop r14
.Lfetch_header_exit:
 pop r29
 pop r28
 pop r13
 ret
.Lfetch_bad_full:
 ldi r24,255
 rjmp .Lfetch_full_exit
.Lfetch_bad_header:
 ldi r24,255
 rjmp .Lfetch_header_exit
.Lfetch_bad:
 ldi r24,255
 ret
/* Apply a trigger after capturing its pre-trigger bank. Stale offsets may
 * make EITHER plane trigger on prerender. Full16-bit addresses do not wrap. */
.Lfetch_apply:
 cpi r23,15
 breq .Lfetch_apply_low
 cpi r23,31
 brne .Lfetch_apply_return
 mov r24,r22
 andi r24,248
 cpi r24,216
 breq .Lfetch_high_fd
 cpi r24,232
 brne .Lfetch_apply_return
 ori r19,2
 ret
.Lfetch_high_fd:
 andi r19,1
 ret
.Lfetch_apply_low:
 cpi r22,216
 breq .Lfetch_low_fd
 cpi r22,232
 brne .Lfetch_apply_return
 ori r19,1
 ret
.Lfetch_low_fd:
 andi r19,2
.Lfetch_apply_return:
 ret
.size PO_NativeSpriteFetch_Plan,.-PO_NativeSpriteFetch_Plan
