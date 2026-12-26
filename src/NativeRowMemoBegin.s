/* RM01 Begin transaction: exact C reference IO ordering and failure semantics.
 * Private owned/disjoint state24,cfg22,OAM20,work18. Same32B state/work448.
 * Header16 plus one invalidation byte live on the stack; no static allocation.
 */
#include <avr/io.h>
/* Bound against PunchOutNativeTileStorage.h by the executable harness. */
#define PO_NATIVE_TILE_SHADOW 7962
.macro mb_require condition,target
 \condition 1f
 rjmp \target
1:
.endm
.macro mb_address offset
 movw r30,r2
 ld r22,Z
 ldd r23,Z+1
 ldd r24,Z+2
 ldd r25,Z+3
 subi r22,lo8(-(\offset))
 sbci r23,hi8(-(\offset))
 sbci r24,hlo8(-(\offset))
 sbci r25,hhi8(-(\offset))
.endm
.macro mb_local pair,offset
 movw \pair,r28
 subi \pair,lo8(-(\offset))
 /* Only even low registers are passed here. */
 .ifc \pair,r20
 sbci r21,hi8(-(\offset))
 .endif
 .ifc \pair,r24
 sbci r25,hi8(-(\offset))
 .endif
.endm
.macro mb_call target
 call \target
 tst r24
 mb_require brne,.Lmb_return
.endm
.section .text.PO_NativeRowMemo_Begin,"ax",@progbits
.global PO_NativeRowMemo_Begin
.hidden PO_NativeRowMemo_Begin
.global PO_NativeRowMemoReference_Begin
.type PO_NativeRowMemo_Begin,@function
.type PO_NativeRowMemoReference_Begin,@function
PO_NativeRowMemo_Begin:
PO_NativeRowMemoReference_Begin:
 .irp reg,24,22,20,18
 mov r0,r\reg
 .if \reg == 24
 or r0,r25
 .elseif \reg == 22
 or r0,r23
 .elseif \reg == 20
 or r0,r21
 .else
 or r0,r19
 .endif
 brne 1f
 clr r24
 ret
1:
 .endr
 .irp reg,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,28,29
 push r\reg
 .endr
 .rept 17
 push r1
 .endr
 in r28,_SFR_IO_ADDR(SPL)
 in r29,_SFR_IO_ADDR(SPH)
 movw r2,r24
 movw r4,r22
 movw r6,r20
 movw r8,r18
 movw r30,r2
 ldd r14,Z+10
 std Z+10,r1
 std Z+11,r1
 std Z+12,r1
 std Z+13,r1
 lds r24,po_epoch
 std Z+9,r24
 movw r26,r4
 ld r24,X+
 ldd r25,Z+8
 cp r24,r25
 mb_require breq,.Lmb_format
 ld r24,X+
 cpi r24,8
 breq 1f
 cpi r24,16
 mb_require breq,.Lmb_format
1:
 ld r24,X+
 cpi r24,32
 mb_require brlo,.Lmb_format
 ld r24,X+
 cpi r24,4
 mb_require brlo,.Lmb_format
 adiw r26,2
 ld r24,X+
 cpi r24,2
 mb_require brlo,.Lmb_format
 ld r24,X+
 ldd r25,Z+6
 cp r24,r25
 mb_require breq,.Lmb_format
 ld r24,X
 ldd r25,Z+7
 cp r24,r25
 mb_require breq,.Lmb_format
 mb_address 0
 mb_local r20,1
 ldi r18,16
 mb_call .Lmb_read
 .irp off,1,2,3,4
 ldd r24,Y+\off
 .if \off == 1
 cpi r24,'R'
 .elseif \off == 2
 cpi r24,'M'
 .elseif \off == 3
 cpi r24,'0'
 .else
 cpi r24,'1'
 .endif
 mb_require breq,.Lmb_format
 .endr
 ldd r24,Y+5
 cpi r24,2
 mb_require brlo,.Lmb_format
 tst r24
 breq .Lmb_not_ready
 tst r14
 brne .Lmb_not_ready
 mb_local r24,6
 movw r22,r4
 call PO_NativeRowMemo_ConfigChanged
 tst r24
 brne .Lmb_not_ready
 ldi r24,1
 rjmp .Lmb_set_ready
.Lmb_not_ready:
 clr r24
.Lmb_set_ready:
 movw r30,r2
 std Z+12,r24
 ldi r18,255
 tst r24
 breq 1f
 clr r18
1:
 movw r26,r2
 adiw r26,14
 ldi r19,18
1:
 st X+,r18
 dec r19
 brne 1b
 mb_address 4
 mb_local r20,17
 ldi r18,1
 mb_call .Lmb_write
 mb_local r24,6
 ldi r22,9
 clr r23
 call .Lmb_sum
 movw r10,r24
 movw r24,r4
 ldi r22,9
 clr r23
 call .Lmb_sum
 movw r12,r24
 movw r30,r2
 ldd r24,Z+12
 tst r24
 brne 1f
 rjmp .Lmb_new_oam
1:
 mb_address 16
 movw r20,r8
 ldi r18,128
 mb_call .Lmb_read
 mb_address 144
 movw r20,r8
 subi r20,lo8(-128)
 sbci r21,hi8(-128)
 ldi r18,128
 mb_call .Lmb_read
 movw r24,r8
 clr r22
 ldi r23,1
 call .Lmb_sum
 add r10,r24
 adc r11,r25
 movw r24,r8
 movw r22,r6
 movw r30,r4
 ldd r20,Z+1
 movw r18,r2
 subi r18,lo8(-14)
 sbci r19,hi8(-14)
 call PO_NativeRowMemo_MarkOAM
 /* MarkView's sixth argument occupies r14 and its mask r12:r13. */
 push r12
 push r13
 movw r30,r8
 ld r24,Z
 ldd r22,Y+10
 ldd r20,Y+11
 movw r30,r6
 ld r18,Z
 movw r30,r4
 ldd r16,Z+4
 ldd r14,Z+5
 movw r12,r2
 ldi r25,14
 add r12,r25
 adc r13,r1
 call PO_NativeRowMemo_MarkView
 pop r13
 pop r12
.Lmb_new_oam:
 movw r24,r6
 clr r22
 ldi r23,1
 call .Lmb_sum
 add r12,r24
 adc r13,r25
 mb_address 16
 movw r20,r6
 ldi r18,128
 mb_call .Lmb_write
 mb_address 144
 movw r20,r6
 subi r20,lo8(-128)
 sbci r21,hi8(-128)
 ldi r18,128
 mb_call .Lmb_write
 movw r30,r2
 ldd r24,Z+12
 tst r24
 breq .Lmb_new_shadow
 mb_address 272
 movw r20,r8
 ldi r18,211
 mb_call .Lmb_read
 movw r24,r8
 ldi r22,211
 clr r23
 call .Lmb_sum
 add r10,r24
 adc r11,r25
.Lmb_new_shadow:
 ldi r22,lo8(PO_NATIVE_TILE_SHADOW)
 ldi r23,hi8(PO_NATIVE_TILE_SHADOW)
 ldi r24,hlo8(PO_NATIVE_TILE_SHADOW)
 ldi r25,hhi8(PO_NATIVE_TILE_SHADOW)
 movw r20,r8
 subi r20,lo8(-211)
 sbci r21,hi8(-211)
 ldi r18,211
 mb_call .Lmb_read
 movw r30,r2
 ldd r24,Z+12
 tst r24
 breq .Lmb_store_shadow
 ldd r24,Y+15
 ldd r25,Y+16
 cp r10,r24
 cpc r11,r25
 mb_require breq,.Lmb_format
 movw r24,r8
 movw r22,r8
 subi r22,lo8(-211)
 sbci r23,hi8(-211)
 movw r20,r2
 subi r20,lo8(-14)
 sbci r21,hi8(-14)
 call PO_NativeRowMemo_MarkShadow
.Lmb_store_shadow:
 movw r24,r8
 subi r24,lo8(-211)
 sbci r25,hi8(-211)
 ldi r22,211
 clr r23
 call .Lmb_sum
 add r12,r24
 adc r13,r25
 mb_address 272
 movw r20,r8
 subi r20,lo8(-211)
 sbci r21,hi8(-211)
 ldi r18,211
 mb_call .Lmb_write
 mb_address 5
 movw r20,r4
 ldi r18,9
 mb_call .Lmb_write
 std Y+1,r12
 std Y+2,r13
 mb_address 14
 mb_local r20,1
 ldi r18,2
 mb_call .Lmb_write
 movw r30,r2
 ldi r24,1
 std Z+11,r24
 rjmp .Lmb_return
.Lmb_format:
 ldi r24,1
 rcall .Lmb_fail
.Lmb_return:
 .rept 17
 pop r0
 .endr
 .irp reg,29,28,17,16,15,14,13,12,11,10,9,8,7,6,5,4,3,2
 pop r\reg
 .endr
 ret
/* Sum exactly n bytes, modulo65536. */
.Lmb_sum:
 movw r26,r24
 clr r24
 clr r25
1:
 ld r18,X+
 add r24,r18
 adc r25,r1
 subi r22,1
 sbci r23,0
 brne 1b
 ret
/* Guarded SPI calls. Both return with state Z, scratch X, r1=0. */
.Lmb_read:
 clr r16
 rjmp .Lmb_io
.Lmb_write:
 ldi r16,1
.Lmb_io:
 tst r18
 breq .Lmb_io_format
 tst r25
 brne .Lmb_io_format
 cpi r24,2
 brsh .Lmb_io_format
 movw r26,r22
 add r26,r18
 adc r27,r1
 brcc 1f
 mov r0,r26
 or r0,r27
 brne .Lmb_io_format
1:
 rcall .Lmb_window_check
 tst r0
 breq .Lmb_io_window
 tst r16
 breq 1f
 call PO_NativeSourceCache_Write
 rjmp 2f
1:
 call PO_NativeSourceCache_Read
2:
 rcall .Lmb_window_check
 tst r0
 breq .Lmb_io_window
 tst r24
 breq .Lmb_io_error
 ldi r24,1
 ret
.Lmb_io_format:
 ldi r24,1
 rjmp .Lmb_fail
.Lmb_io_error:
 ldi r24,2
 rjmp .Lmb_fail
.Lmb_io_window:
 ldi r24,3
.Lmb_fail:
 movw r30,r2
 std Z+10,r24
 std Z+11,r1
 clr r24
 ret
.Lmb_window_check:
 movw r30,r2
 lds r26,po_native_prepare_open
 tst r26
 breq 1f
 lds r26,po_epoch
 ldd r27,Z+9
 cp r26,r27
 brne 1f
 ldi r26,1
 mov r0,r26
 ret
1:
 clr r0
 ret
.size PO_NativeRowMemo_Begin,.-PO_NativeRowMemo_Begin
.size PO_NativeRowMemoReference_Begin,.-PO_NativeRowMemoReference_Begin
