/* Exact modulo65536 byte sum. ABI pointer24,length22 -> sum24.
 * Caller supplies a stable owned span; length0 performs no read, including
 * a NULL pointer. Sixteen-byte unrolling, no frame/static SRAM/SPI. */
.section .text.PO_NativeSnapshot_Sum,"ax",@progbits
.global PO_NativeSnapshot_Sum
.type PO_NativeSnapshot_Sum,@function
PO_NativeSnapshot_Sum:
 movw r26,r24
 clr r24
 clr r25
.Lsum16:
 cpi r22,16
 cpc r23,r1
 brlo .Lsum_tail
 .rept 16
 ld r18,X+
 add r24,r18
 adc r25,r1
 .endr
 subi r22,16
 sbci r23,0
 rjmp .Lsum16
.Lsum_tail:
 tst r22
 breq .Lsum_done
.Lsum_byte:
 ld r18,X+
 add r24,r18
 adc r25,r1
 dec r22
 brne .Lsum_byte
.Lsum_done:
 ret
.size PO_NativeSnapshot_Sum,.-PO_NativeSnapshot_Sum
