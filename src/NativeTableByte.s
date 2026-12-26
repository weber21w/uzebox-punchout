/* PO_ROM_MAC_MOTION=1 native table reader. Same 16-byte cache and sparse
 * map/directory lookup as PlayableStorage.c, including error-then-block0,
 * 16-bit range/base wrap and 32-bit directory arithmetic. Hit is a leaf.
 * Only actual SPI reads retry on epoch change, as in the original provider.
 */
#include <avr/io.h>
.macro table_address
 /* base20:21, offset24:25 -> address20..23, <=589815. */
 clr r22
 clr r23
 .rept 3
 lsl r20
 rol r21
 rol r22
 .endr
 add r20,r24
 adc r21,r25
 adc r22,r1
.endm
.section .text.PO_TableByte,"ax",@progbits
.global PO_TableByte
.type PO_TableByte,@function
PO_TableByte:
 lds r18,cached_match
 lds r19,po_opponent
 cp r18,r19
 breq 1f
 rjmp .Ltable_locate
1:
 lds r18,lo
 lds r19,lo+1
 cp r24,r18
 cpc r25,r19
 brsh 1f
 rjmp .Ltable_locate
1:
 lds r20,hi
 lds r21,hi+1
 cp r24,r20
 cpc r25,r21
 brlo 1f
 rjmp .Ltable_locate
1:
 sub r24,r18
 sbc r25,r19
 lds r20,base
 lds r21,base+1
 table_address
.Ltable_located:
 mov r24,r20
 andi r24,15
 andi r20,240
 lds r18,valid
 tst r18
 breq .Ltable_refill
 lds r18,block
 cp r20,r18
 brne .Ltable_refill
 lds r18,block+1
 cp r21,r18
 brne .Ltable_refill
 lds r18,block+2
 cp r22,r18
 brne .Ltable_refill
 lds r18,block+3
 cp r23,r18
 brne .Ltable_refill
 ldi r26,lo8(bytes)
 ldi r27,hi8(bytes)
 add r26,r24
 adc r27,r1
 ld r24,X
 ret
.Ltable_refill:
 .irp reg,12,13,14,15,16,17
 push r\reg
 .endr
 movw r12,r20
 movw r14,r22
 mov r16,r24
.Ltable_refill_retry:
 lds r17,po_epoch
 mov r24,r14
 movw r22,r12
 ldi r20,lo8(bytes)
 ldi r21,hi8(bytes)
 ldi r18,16
 clr r19
 call SpiRamReadInto
 lds r18,po_epoch
 cp r18,r17
 brne .Ltable_refill_retry
 sts block,r12
 sts block+1,r13
 sts block+2,r14
 sts block+3,r15
 ldi r18,1
 sts valid,r18
 ldi r26,lo8(bytes)
 ldi r27,hi8(bytes)
 add r26,r16
 adc r27,r1
 ld r24,X
 .irp reg,17,16,15,14,13,12
 pop r\reg
 .endr
 ret
.Ltable_locate:
 .irp reg,10,11,12,13,14,15,16,17,28,29
 push r\reg
 .endr
 .rept 6
 push r1
 .endr
 in r28,_SFR_IO_ADDR(SPL)
 in r29,_SFR_IO_ADDR(SPH)
 movw r12,r24
 cpi r25,128
 brsh 1f
 rjmp .Ltable_directory
1:
 lds r14,native_map
 lds r15,native_map+1
 lds r16,native_map+2
 lds r17,native_map+3
 mov r18,r25
 subi r18,128
 lsl r18
 add r14,r18
 adc r15,r1
 adc r16,r1
 adc r17,r1
 ldi r18,2
 mov r10,r18
 rcall .Ltable_read_local
 ldd r24,Y+1
 ldd r25,Y+2
 cpi r25,2
 brlo 1f
 ldi r18,31
 rjmp .Ltable_location_error
1:
 sts lo,r1
 sts lo+1,r13
 mov r18,r13
 inc r18
 sts hi,r1
 sts hi+1,r18
 mov r20,r12
 mov r21,r24
 mov r22,r25
 clr r23
 .rept 5
 lsl r24
 rol r25
 .endr
 sts base,r24
 sts base+1,r25
 lds r18,po_opponent
 sts cached_match,r18
 rjmp .Ltable_location_done
.Ltable_directory:
 ldi r18,lo8(32796)
 mov r14,r18
 ldi r18,hi8(32796)
 mov r15,r18
 clr r16
 clr r17
 ldi r18,4
 mov r10,r18
 rcall .Ltable_read_local
 ldd r14,Y+1
 ldd r15,Y+2
 ldd r16,Y+3
 ldd r17,Y+4
 ldi r18,6
 mov r10,r18
.Ltable_directory_next:
 rcall .Ltable_read_local
 ldd r24,Y+3
 ldd r25,Y+4
 mov r18,r24
 or r18,r25
 breq .Ltable_directory_missing
 ldd r18,Y+1
 ldd r19,Y+2
 cp r12,r18
 cpc r13,r19
 brlo .Ltable_directory_skip
 cp r12,r24
 cpc r13,r25
 brsh .Ltable_directory_skip
 sts lo,r18
 sts lo+1,r19
 sts hi,r24
 sts hi+1,r25
 movw r24,r12
 sub r24,r18
 sbc r25,r19
 ldd r20,Y+5
 ldd r21,Y+6
 sts base,r20
 sts base+1,r21
 lds r18,po_opponent
 sts cached_match,r18
 table_address
 rjmp .Ltable_location_done
.Ltable_directory_skip:
 ldi r18,6
 add r14,r18
 adc r15,r1
 adc r16,r1
 adc r17,r1
 rjmp .Ltable_directory_next
.Ltable_directory_missing:
 ldi r18,30
.Ltable_location_error:
 sts po_error,r18
 clr r20
 clr r21
 clr r22
 clr r23
.Ltable_location_done:
 .rept 6
 pop r0
 .endr
 .irp reg,29,28,17,16,15,14,13,12,11,10
 pop r\reg
 .endr
 rjmp .Ltable_located
/* Address14..17, length10, destinationY+1. Kernel provider completes every
 * transfer. Rebuild all clobbered arguments on every epoch retry. */
.Ltable_read_local:
 lds r11,po_epoch
 mov r24,r16
 movw r22,r14
 movw r20,r28
 subi r20,lo8(-1)
 sbci r21,hi8(-1)
 mov r18,r10
 clr r19
 call SpiRamReadInto
 lds r18,po_epoch
 cp r18,r11
 brne .Ltable_read_local
 ret
.size PO_TableByte,.-PO_TableByte
