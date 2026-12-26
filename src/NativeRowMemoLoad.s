/* RM01 native cached-row reader, exact portable Load contract.
 * state24,y22,high20,viewport18,to16. Misses before IO are leaves.
 * Native standard provider owns po_epoch/open; each SPI transfer completes.
 * Caller validates disjoint state/output/arena spans. No publication/pinning.
 */
#include <avr/io.h>
.macro memo_load_require condition,target
 \condition 1f
 rjmp \target
1:
.endm
.macro memo_load_window state,target
 lds r26,po_native_prepare_open
 tst r26
 memo_load_require brne,\target
 movw r30,\state
 lds r26,po_epoch
 ldd r27,Z+9
 cp r26,r27
 memo_load_require breq,\target
.endm
.section .text.PO_NativeRowMemo_Load,"ax",@progbits
.global PO_NativeRowMemo_Load
.hidden PO_NativeRowMemo_Load
.global PO_NativeRowMemoReference_Load
.type PO_NativeRowMemo_Load,@function
.type PO_NativeRowMemoReference_Load,@function
PO_NativeRowMemo_Load:
PO_NativeRowMemoReference_Load:
 mov r0,r24
 or r0,r25
 breq .Lml_zero
 mov r0,r16
 or r0,r17
 brne 1f
.Lml_zero:
 clr r24
 ret
1:
 movw r30,r24
 ldd r26,Z+11
 cpi r26,1
 memo_load_require breq,.Lml_phase_leaf
 ldd r26,Z+13
 cpi r26,144
 memo_load_require brlo,.Lml_phase_leaf
 subi r26,lo8(-80)
 cp r26,r22
 memo_load_require breq,.Lml_phase_leaf
 cpi r20,2
 memo_load_require brlo,.Lml_format_leaf
 memo_load_window r24,.Lml_window_leaf
 ldd r26,Z+12
 tst r26
 breq .Lml_miss_leaf
 ldd r23,Z+13
 .rept 3
 lsr r23
 .endr
 movw r26,r24
 subi r26,lo8(-14)
 sbci r27,hi8(-14)
 add r26,r23
 adc r27,r1
 ld r23,X
 ldd r26,Z+13
 andi r26,7
 ldi r27,1
 tst r26
 breq 2f
1:
 lsl r27
 dec r26
 brne 1b
2:
 and r23,r27
 breq .Lml_frame
.Lml_miss_leaf:
 ldi r24,1
 ret
.Lml_phase_leaf:
 ldi r26,4
 rjmp .Lml_leaf_fail
.Lml_format_leaf:
 ldi r26,1
 rjmp .Lml_leaf_fail
.Lml_window_leaf:
 ldi r26,3
.Lml_leaf_fail:
 movw r30,r24
 std Z+10,r26
 std Z+11,r1
 clr r24
 ret
.Lml_frame:
 .irp reg,10,11,12,13,14,15,28,29
 push r\reg
 .endr
 .rept 12
 push r1
 .endr
 in r28,_SFR_IO_ADDR(SPL)
 in r29,_SFR_IO_ADDR(SPH)
 movw r14,r24
 mov r12,r22
 mov r13,r20
 mov r10,r18
 ldd r11,Z+13
 ld r22,Z
 ldd r23,Z+1
 ldd r24,Z+2
 ldd r25,Z+3
 ldi r26,12
 mul r11,r26
 add r22,r0
 adc r23,r1
 clr r1
 adc r24,r1
 adc r25,r1
 ldi r26,2
 add r23,r26
 adc r24,r1
 adc r25,r1
 /* Same wrapping32-bit addition and range/bank checks as io(). */
 tst r25
 memo_load_require breq,.Lml_format
 cpi r24,2
 memo_load_require brlo,.Lml_format
 cpi r22,245
 ldi r26,255
 cpc r23,r26
 memo_load_require brlo,.Lml_format
 memo_load_window r14,.Lml_window
 movw r20,r28
 subi r20,lo8(-1)
 sbci r21,hi8(-1)
 ldi r18,12
 call PO_NativeSourceCache_Read
 memo_load_window r14,.Lml_window
 tst r24
 memo_load_require brne,.Lml_io
 mov r18,r12
 ldi r19,167
 eor r18,r19
 .irp off,1,2,3,4,5,6,7,8,9,10,11
 ldd r19,Y+\off
 eor r18,r19
 .endr
 ldd r19,Y+12
 cp r18,r19
 memo_load_require breq,.Lml_format
 ldd r18,Y+3
 cpi r18,2
 memo_load_require brlo,.Lml_format
 /* ID bound, nonzero A<4000/B<8000, and canvasX16..143. */
 ldd r18,Y+1
 ldd r19,Y+2
 ldd r26,Z+4
 ldd r27,Z+5
 cp r18,r26
 cpc r19,r27
 memo_load_require brlo,.Lml_format
 ldd r18,Y+5
 ldd r19,Y+6
 mov r0,r18
 or r0,r19
 memo_load_require brne,.Lml_format
 cpi r19,64
 memo_load_require brlo,.Lml_format
 ldd r18,Y+7
 ldd r19,Y+8
 mov r0,r18
 or r0,r19
 memo_load_require brne,.Lml_format
 cpi r19,128
 memo_load_require brlo,.Lml_format
 ldd r18,Y+9
 subi r18,16
 cpi r18,128
 memo_load_require brlo,.Lml_format
 ldd r18,Y+3
 cp r18,r13
 memo_load_require breq,.Lml_miss
 ldd r18,Y+4
 cp r18,r10
 memo_load_require breq,.Lml_miss
 std Y+3,r1
 std Y+4,r1
 movw r30,r28
 adiw r30,1
 movw r26,r16
 .rept 11
 ld r18,Z+
 st X+,r18
 .endr
 movw r30,r14
 mov r18,r11
 inc r18
 std Z+13,r18
 ldi r24,2
 rjmp .Lml_return
.Lml_miss:
 ldi r24,1
 rjmp .Lml_return
.Lml_format:
 ldi r24,1
 rjmp .Lml_fail
.Lml_io:
 ldi r24,2
 rjmp .Lml_fail
.Lml_window:
 ldi r24,3
.Lml_fail:
 movw r30,r14
 std Z+10,r24
 std Z+11,r1
 clr r24
.Lml_return:
 .rept 12
 pop r0
 .endr
 .irp reg,29,28,15,14,13,12,11,10
 pop r\reg
 .endr
 ret
.size PO_NativeRowMemo_Load,.-PO_NativeRowMemo_Load
.size PO_NativeRowMemoReference_Load,.-PO_NativeRowMemoReference_Load
