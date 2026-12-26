/* Paired streaming arena ABI214. Original C reference is frozen in
 * NativeStreamingForeground.c. Row ABI v24/Y22/row20 ->bool24; FullKey ABI
 * source24/output22/capacity20/work18 ->length24. No static/caller/SPI storage.
 */
.macro ss_need condition,target
 \condition .Lss_ok_\@
 rjmp \target
.Lss_ok_\@:
.endm
.section .text.PO_NativeStreamingForeground_Row,"ax",@progbits
.global PO_NativeStreamingForeground_Row
.hidden PO_NativeStreamingForeground_Row
.type PO_NativeStreamingForeground_Row,@function
PO_NativeStreamingForeground_Row:
 .irp reg,12,13,14,15,16,17
 push r\reg
 .endr
 movw r12,r24
 mov r14,r22
 movw r16,r20
 mov r0,r24
 or r0,r25
 ss_need brne,.Lss_zero
 mov r0,r20
 or r0,r21
 ss_need brne,.Lss_zero
 cpi r22,80
 ss_need brsh,.Lss_zero
 cpi r22,224
 ss_need brlo,.Lss_zero
 movw r30,r24
 ldd r26,Z+2
 ldd r27,Z+3
 mov r0,r26
 or r0,r27
 ss_need brne,.Lss_zero
 movw r30,r26
 ldd r24,Z+3
 cpi r24,214
 ss_need breq,.Lss_zero
 ld r26,Z
 ldd r27,Z+1
 mov r0,r26
 or r0,r27
 ss_need brne,.Lss_zero
 movw r30,r26
 subi r30,lo8(-331)
 sbci r31,hi8(-331)
 ldd r22,Z+2
 ldd r23,Z+3
 mov r0,r22
 or r0,r23
 ss_need brne,.Lss_zero
 ldd r15,Z+6
 movw r30,r12
 ldd r24,Z+4
 cp r24,r15
 ss_need breq,.Lss_zero
 movw r30,r22
 ld r24,Z
 ldd r25,Z+1
 cp r24,r12
 cpc r25,r13
 ss_need breq,.Lss_zero
 movw r30,r26
 subi r30,lo8(-331)
 sbci r31,hi8(-331)
 ldd r25,Z+7
 lds r24,po_native_prepare_open
 tst r24
 ss_need brne,.Lss_zero
 lds r24,po_epoch
 cp r24,r15
 ss_need breq,.Lss_zero
 lds r24,po_native_source_front
 cp r24,r25
 ss_need breq,.Lss_zero
 /* The stream identity is now checked. Keep arena instead of stream in
  * r12:13; a group miss recovers the same stream from the checked job. */
 movw r12,r26
 ldd r24,Z+8
 cpi r24,214
 brne .Lss_group
 ldd r24,Z+4
 cp r14,r24
 brlo .Lss_group
 ldd r24,Z+5
 cp r14,r24
 brsh .Lss_group
 rjmp .Lss_select
.Lss_group:
 /* Only group misses save the additional call-live anchors. */
 .irp reg,2,3,4,5,6,7,8,9,28,29
 push r\reg
 .endr
 movw r2,r22
 movw r28,r12
 subi r28,lo8(-331)
 sbci r29,hi8(-331)
 movw r30,r2
 ld r8,Z
 ldd r9,Z+1
 ldd r4,Z+12
 ldd r5,Z+13
 ldd r6,Z+4
 ldd r7,Z+5
 std Y+8,r1
 movw r30,r4
 subi r30,lo8(-390)
 sbci r31,hi8(-390)
 st Z,r1
 std Y+12,r14
 std Y+4,r14
 mov r20,r14
 inc r20
 cpi r20,224
 brsh .Lss_end_found
 /* Walk the event vector with a shifting mask, not a new indexed bit test
  * for every candidate. The caller owns all18 bytes for this preparation. */
 mov r18,r20
 subi r18,80
 mov r21,r18
 andi r21,7
 ldi r30,lo8(.Lss_bits)
 ldi r31,hi8(.Lss_bits)
 add r30,r21
 adc r31,r1
 lpm r19,Z
 lsr r18
 lsr r18
 lsr r18
 movw r30,r8
 adiw r30,8
 add r30,r18
 adc r31,r1
.Lss_end_loop:
 ld r18,Z
 and r18,r19
 brne .Lss_end_found
 inc r20
 lsl r19
 brne 1f
 adiw r30,1
 ldi r19,1
1:
 cpi r20,224
 brlo .Lss_end_loop
.Lss_end_found:
 std Y+5,r20
 movw r24,r28
 adiw r24,10
 movw r22,r12
 ldi r20,lo8(307)
 ldi r21,hi8(307)
 movw r18,r4
 call PO_NativeFieldForeground
 std Y+0,r24
 std Y+1,r25
 cpi r24,255
 brne 1f
 cpi r25,255
 ss_need brne,.Lss_slow_zero
1:
 movw r22,r24
 movw r24,r12
 movw r20,r4
 subi r20,lo8(-34)
 sbci r21,hi8(-34)
 call PO_NativeStreamingForeground_Normalize
 cpi r24,255
 brne 1f
 cpi r25,255
 ss_need brne,.Lss_slow_format
1:
 mov r18,r24
 or r18,r25
 breq .Lss_empty
 ldd r18,Y+5
 sub r18,r14
 cpi r18,9
 ss_need brlo,.Lss_slow_format
 movw r20,r24
 movw r24,r6
 movw r22,r4
 subi r22,lo8(-34)
 sbci r23,hi8(-34)
 movw r18,r28
 subi r18,24
 sbci r19,0
 call PO_NativeForegroundVector_Find
 std Y+9,r24
 rcall .Lss_active
 tst r24
 ss_need brne,.Lss_slow_interrupted
 ldd r24,Y+9
 tst r24
 ss_need brne,.Lss_slow_zero
 rjmp .Lss_group_ready
.Lss_empty:
 ldi r24,255
 std Y+9,r24
 movw r30,r6
 ldd r18,Z+16
 ldd r19,Z+17
 movw r26,r28
 sbiw r26,24
 ldi r20,8
 ldi r21,88
1:
 st X+,r18
 st X+,r19
 st X+,r21
 dec r20
 brne 1b
.Lss_group_ready:
 rcall .Lss_active
 tst r24
 ss_need brne,.Lss_slow_interrupted
 ldi r24,214
 std Y+8,r24
 .irp reg,29,28,9,8,7,6,5,4,3,2
 pop r\reg
 .endr
 rjmp .Lss_select
.Lss_slow_format:
 ldi r18,1
 rjmp .Lss_slow_fail
.Lss_slow_interrupted:
 ldi r18,3
.Lss_slow_fail:
 rcall .Lss_fail
 rjmp .Lss_slow_return
.Lss_slow_zero:
 clr r24
.Lss_slow_return:
 .irp reg,29,28,9,8,7,6,5,4,3,2
 pop r\reg
 .endr
 rjmp PO_NativeStreamingForeground_RowReady
.Lss_select:
 movw r30,r12
 subi r30,lo8(-331)
 sbci r31,hi8(-331)
 ldd r15,Z+6
 ldd r25,Z+7
 ldd r20,Z+9
 mov r21,r14
 andi r21,7
 ldi r30,lo8(.Lss_bits)
 ldi r31,hi8(.Lss_bits)
 add r30,r21
 adc r31,r1
 lpm r18,Z
 and r20,r18
 ss_need brne,.Lss_zero
 mov r18,r21
 lsl r21
 add r21,r18
 movw r30,r12
 subi r30,lo8(-307)
 sbci r31,hi8(-307)
 add r30,r21
 adc r31,r1
 ld r18,Z+
 ld r19,Z+
 ld r20,Z
 movw r30,r12
 subi r30,lo8(-333)
 sbci r31,hi8(-333)
 ld r26,Z+
 ld r27,Z
 movw r30,r26
 ldd r26,Z+4
 ldd r27,Z+5
 movw r30,r26
 ldd r22,Z+12
 ldd r23,Z+13
 cp r18,r22
 cpc r19,r23
 ss_need brlo,.Lss_record_bad
 cpi r20,16
 ss_need brsh,.Lss_record_bad
 cpi r20,144
 ss_need brlo,.Lss_record_bad
 movw r30,r16
 st Z+,r18
 st Z+,r19
 st Z+,r1
 st Z+,r1
 adiw r30,4
 st Z,r20
 lds r24,po_native_prepare_open
 tst r24
 ss_need brne,.Lss_zero
 lds r24,po_epoch
 cp r24,r15
 ss_need breq,.Lss_zero
 lds r24,po_native_source_front
 cp r24,r25
 ss_need breq,.Lss_zero
 ldi r24,1
 rjmp PO_NativeStreamingForeground_RowReady
.Lss_record_bad:
 ldi r18,1
 rcall .Lss_fail
 rjmp PO_NativeStreamingForeground_RowReady
.Lss_zero:
 clr r24
.global PO_NativeStreamingForeground_RowReady
.hidden PO_NativeStreamingForeground_RowReady
PO_NativeStreamingForeground_RowReady:
 .irp reg,17,16,15,14,13,12
 pop r\reg
 .endr
 ret
/* Slow-path admission keeps metadata in Y. Leaf, no saved-register writes. */
.Lss_active:
 lds r24,po_native_prepare_open
 tst r24
 breq 1f
 lds r24,po_epoch
 ldd r0,Y+6
 cp r24,r0
 brne 1f
 lds r24,po_native_source_front
 ldd r0,Y+7
 cp r24,r0
 brne 1f
 ldi r24,1
 ret
1:
 clr r24
 ret
/* Exact C fail(): ready=0,frame.valid=0,index.error=why,return0.
 * arena12/why18; all anchors survive. */
.Lss_fail:
 movw r30,r12
 subi r30,lo8(-339)
 sbci r31,hi8(-339)
 st Z,r1
 sbiw r30,6
 ld r26,Z+
 ld r27,Z
 movw r30,r26
 ldd r20,Z+4
 ldd r21,Z+5
 ldd r26,Z+6
 ldd r27,Z+7
 movw r30,r26
 std Z+3,r1
 movw r30,r20
 std Z+21,r18
 clr r24
 ret
.size PO_NativeStreamingForeground_Row,.-PO_NativeStreamingForeground_Row

.section .text.PO_NativeStreamingForeground_FullKey,"ax",@progbits
.global PO_NativeStreamingForeground_FullKey
.hidden PO_NativeStreamingForeground_FullKey
.type PO_NativeStreamingForeground_FullKey,@function
PO_NativeStreamingForeground_FullKey:
 .irp reg,10,11,12,13,14,15,16,17,28,29
 push r\reg
 .endr
 movw r10,r24
 movw r12,r22
 movw r14,r18
 mov r0,r24
 or r0,r25
 ss_need brne,.Lsk_bad
 mov r0,r22
 or r0,r23
 ss_need brne,.Lsk_bad
 mov r0,r18
 or r0,r19
 ss_need brne,.Lsk_bad
 cpi r20,lo8(307)
 ldi r26,hi8(307)
 cpc r21,r26
 ss_need brsh,.Lsk_bad
 movw r30,r18
 ldd r16,Z+18
 ldd r17,Z+19
 mov r0,r16
 or r0,r17
 ss_need brne,.Lsk_bad
 movw r28,r16
 subi r28,lo8(-331)
 sbci r29,hi8(-331)
 ldd r24,Y+8
 cpi r24,214
 ss_need breq,.Lsk_bad
 rcall .Lsk_active
 tst r24
 ss_need brne,.Lsk_bad
 ldd r30,Y+2
 ldd r31,Y+3
 ldd r24,Z+12
 ldd r25,Z+13
 cp r24,r14
 cpc r25,r15
 ss_need breq,.Lsk_bad
 movw r30,r10
 ldd r24,Z+2
 ldd r25,Y+4
 cp r24,r25
 ss_need brsh,.Lsk_bad
 ldd r25,Y+5
 cp r24,r25
 ss_need brlo,.Lsk_bad
 ld r24,Z
 ldd r25,Z+1
 ldd r18,Y+10
 ldd r19,Y+11
 cp r24,r18
 cpc r25,r19
 ss_need breq,.Lsk_bad
 .irp offset,3,4,5,6
 ldd r24,Z+\offset
 ldd r25,Y+(\offset+10)
 cp r24,r25
 ss_need breq,.Lsk_bad
 .endr
 ldd r24,Y+0
 ldd r25,Y+1
 cpi r24,2
 cpc r25,r1
 ss_need brsh,.Lsk_bad
 cpi r24,lo8(308)
 ldi r18,hi8(308)
 cpc r25,r18
 ss_need brlo,.Lsk_bad
 movw r20,r24
 movw r26,r16
 movw r30,r12
 /* A short loop keeps flash bounded and avoids block dispatch on the
  * common two-byte empty key. All lengths2..307 retain exact C behavior. */
.Lsk_byte:
 ld r18,X+
 st Z+,r18
 subi r20,1
 sbci r21,0
 brne .Lsk_byte
.Lsk_header:
 movw r30,r10
 ldd r18,Z+6
 ldd r19,Z+7
 movw r30,r12
 st Z+,r18
 st Z,r19
 rcall .Lsk_active
 tst r24
 ss_need brne,.Lsk_bad
 ldd r24,Y+0
 ldd r25,Y+1
 rjmp .Lsk_return
.Lsk_bad:
 ldi r24,255
 ldi r25,255
.Lsk_return:
 .irp reg,29,28,17,16,15,14,13,12,11,10
 pop r\reg
 .endr
 ret
.Lsk_active:
 lds r24,po_native_prepare_open
 tst r24
 breq 1f
 lds r24,po_epoch
 ldd r0,Y+6
 cp r24,r0
 brne 1f
 lds r24,po_native_source_front
 ldd r0,Y+7
 cp r24,r0
 brne 1f
 ldi r24,1
 ret
1:
 clr r24
 ret
.size PO_NativeStreamingForeground_FullKey,.-PO_NativeStreamingForeground_FullKey
.section .progmem.data.NativeStreamingMasks,"a",@progbits
.Lss_bits:
 .byte 1,2,4,8,16,32,64,128
