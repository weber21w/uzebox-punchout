/* Native SPI TR47 description. AVR ABI: state=r25:r24, ID=r23:r20,
 * output=r19:r18. Single bank-contained packet segments use the assembly
 * path; other layouts tail-call the unchanged generic C reference. Output
 * is committed only after complete validation. The native provider reports
 * no hardware IO failure; sticky IO errors from other paths remain sticky.
 * Nine interrupted index attempts match C's3x3 retries on this layout.
 * Only four registers are saved, no local buffer/static SRAM. */
#include <avr/io.h>
.section .text.PO_NativeDirectRecords_Describe,"ax",@progbits
.global PO_NativeDirectRecords_Describe
.type PO_NativeDirectRecords_Describe,@function
PO_NativeDirectRecords_Describe:
 mov r0,r18
 or r0,r19
 brne 1f
 rjmp .Lrecord_early_zero
1:
 mov r0,r24
 or r0,r25
 brne 1f
 rjmp .Lrecord_early_zero
1:
 movw r30,r24
 ldd r26,Z+12
 cpi r26,1
 breq 1f
 rjmp .Lrecord_fallback
1:
 ldd r26,Z+4
 ldd r27,Z+5
 or r26,r27
 breq 1f
 rjmp .Lrecord_fallback
1:
 ldd r26,Z+6
 ldd r27,Z+7
 ldd r0,Z+8
 cp r26,r0
 ldd r0,Z+9
 cpc r27,r0
 breq 1f
 rjmp .Lrecord_fallback
1:
 ldd r26,Z+10
 ldd r27,Z+11
 mov r0,r26
 or r0,r27
 brne 1f
 rjmp .Lrecord_early_zero
1:
 mov r0,r22
 or r0,r23
 breq 1f
 rjmp .Lrecord_early_zero
1:
 cp r20,r26
 cpc r21,r27
 brlo 1f
 rjmp .Lrecord_early_zero
1:
 ldd r0,Z+15
 tst r0
 breq .Lrecord_error_ok
 mov r26,r0
 cpi r26,3
 breq .Lrecord_error_ok
 rjmp .Lrecord_early_zero
.Lrecord_error_ok:
 /* Guard the specialization even for a non-initialized/corrupted state;
  * the generic reader remains authoritative for other state shapes. */
 ldd r26,Z+10
 ldd r27,Z+11
 cpi r27,hi8(21842)
 brlo .Lrecord_rows_ok
 breq 1f
 rjmp .Lrecord_fallback
1:
 cpi r26,lo8(21842)
 brlo .Lrecord_rows_ok
 rjmp .Lrecord_fallback
.Lrecord_rows_ok:
 lsl r26
 rol r27
 ldd r0,Z+10
 add r26,r0
 ldd r0,Z+11
 adc r27,r0
 adiw r26,12
 ldd r0,Z+8
 cp r26,r0
 ldd r0,Z+9
 cpc r27,r0
 brlo .Lrecord_pool_ok
 breq .Lrecord_pool_ok
 rjmp .Lrecord_fallback
.Lrecord_pool_ok:
 ldd r0,Z+3
 tst r0
 breq 1f
 rjmp .Lrecord_fallback
1:
 ldd r26,Z+2
 cpi r26,2
 brlo 1f
 rjmp .Lrecord_fallback
1:
 ld r26,Z
 ldd r27,Z+1
 ldd r0,Z+8
 add r26,r0
 ldd r0,Z+9
 adc r27,r0
 brcc .Lrecord_fast
 mov r0,r26
 or r0,r27
 breq .Lrecord_fast
.Lrecord_fallback:
 jmp PO_NativeDirectRecords_DescribeReference
.Lrecord_early_zero:
 clr r24
 ret
.Lrecord_fast:
 push r14
 push r15
 push r16
 push r17
 movw r14,r24
 movw r16,r18
 /* Physical index = segment base +12+3*ID, validated inside the packet. */
 movw r26,r20
 lsl r26
 rol r27
 add r26,r20
 adc r27,r21
 adiw r26,12
 ld r22,Z
 ldd r23,Z+1
 ldd r24,Z+2
 ldd r25,Z+3
 add r22,r26
 adc r23,r27
 adc r24,r1
 adc r25,r1
 movw r26,r22
 mov r23,r24
 ldi r18,9
 ldi r19,255
.Lrecord_retry:
 movw r30,r14
 std Z+15,r1
 lds r25,po_epoch
 std Z+14,r25
 lds r24,po_epoch
 cp r24,r25
 breq 1f
 rjmp .Lrecord_interrupted
1:
 cbi _SFR_IO_ADDR(PORTA),4
 ldi r24,3
 out _SFR_IO_ADDR(SPDR),r24
 .rept 15
 nop
 .endr
 out _SFR_IO_ADDR(SPDR),r23
 .rept 15
 nop
 .endr
 out _SFR_IO_ADDR(SPDR),r27
 .rept 15
 nop
 .endr
 out _SFR_IO_ADDR(SPDR),r26
 .rept 15
 nop
 .endr
 out _SFR_IO_ADDR(SPDR),r19
 .rept 16
 nop
 .endr
 in r20,_SFR_IO_ADDR(SPDR)
 out _SFR_IO_ADDR(SPDR),r19
 .rept 16
 nop
 .endr
 in r21,_SFR_IO_ADDR(SPDR)
 out _SFR_IO_ADDR(SPDR),r19
 .rept 16
 nop
 .endr
 in r22,_SFR_IO_ADDR(SPDR)
 sbi _SFR_IO_ADDR(PORTA),4
 lds r24,po_epoch
 cp r24,r25
 breq .Lrecord_received
.Lrecord_interrupted:
 movw r30,r14
 ldi r24,3
 std Z+15,r24
 dec r18
 brne 1f
 rjmp .Lrecord_return_zero
1:
 rjmp .Lrecord_retry
.Lrecord_received:
 cpi r22,254
 brlo 1f
 rjmp .Lrecord_format
1:
 cpi r22,253
 brne 1f
 mov r0,r20
 or r0,r21
 breq 1f
 rjmp .Lrecord_format
1:
 /* Interleaved prefix/length table, exact253 triangular windows +blank. */
 mov r30,r22
 clr r31
 lsl r30
 rol r31
 subi r30,lo8(-(PO_NativeDirectRecordWindows))
 sbci r31,hi8(-(PO_NativeDirectRecordWindows))
 lpm r24,Z+
 lpm r25,Z
 movw r30,r14
 ldd r26,Z+10
 ldd r27,Z+11
 lsl r26
 rol r27
 ldd r0,Z+10
 add r26,r0
 ldd r0,Z+11
 adc r27,r0
 adiw r26,12
 ldd r22,Z+8
 ldd r23,Z+9
 sub r22,r26
 sbc r23,r27
 cp r22,r20
 cpc r23,r21
 brsh 1f
 rjmp .Lrecord_format
1:
 sub r22,r20
 sbc r23,r21
 cp r22,r25
 cpc r23,r1
 brsh 1f
 rjmp .Lrecord_format
1:
 tst r25
 breq .Lrecord_blank
 add r26,r20
 adc r27,r21
 ld r20,Z
 ldd r21,Z+1
 ldd r22,Z+2
 ldd r23,Z+3
 add r20,r26
 adc r21,r27
 adc r22,r1
 adc r23,r1
 rjmp .Lrecord_commit
.Lrecord_blank:
 clr r20
 clr r21
 clr r22
 clr r23
.Lrecord_commit:
 movw r30,r16
 st Z+,r20
 st Z+,r21
 st Z+,r22
 st Z+,r23
 st Z+,r24
 st Z,r25
 ldi r24,1
 rjmp .Lrecord_return
.Lrecord_format:
 movw r30,r14
 ldi r24,1
 std Z+15,r24
.Lrecord_return_zero:
 clr r24
.Lrecord_return:
 pop r17
 pop r16
 pop r15
 pop r14
 ret
.size PO_NativeDirectRecords_Describe,.-PO_NativeDirectRecords_Describe

.section .progmem.data.PO_NativeDirectRecordWindows,"a",@progbits
.balign 2
.global PO_NativeDirectRecordWindows
.type PO_NativeDirectRecordWindows,@object
PO_NativeDirectRecordWindows:
.set .Lrecord_prefix,0
.rept 22
 .set .Lrecord_length,1
 .rept (22-.Lrecord_prefix)
  .byte .Lrecord_prefix,.Lrecord_length
  .set .Lrecord_length,.Lrecord_length+1
 .endr
 .set .Lrecord_prefix,.Lrecord_prefix+1
.endr
.byte 22,0
.size PO_NativeDirectRecordWindows,.-PO_NativeDirectRecordWindows
