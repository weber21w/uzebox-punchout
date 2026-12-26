/* The 32-bit-address C ABI places address bits 16..23 in r24 and bits 0..15
 * in r23:r22, exactly matching the SPI bank/address ABI. Bits 24..31 are
 * zero for the two-bank movie format and are not used by either helper. */
.section .text.MovieWriteEpoch,"ax",@progbits
.global MovieWriteEpoch
.type MovieWriteEpoch,@function
MovieWriteEpoch:
 push r16
 mov r0,r24
 movw r30,r18
.Lmovie_write_retry:
 lds r16,po_epoch
 mov r24,r0
 movw r18,r30
 call SpiRamWriteFrom
 lds r25,po_epoch
 cp r16,r25
 brne .Lmovie_write_retry
 pop r16
 ret
.size MovieWriteEpoch,.-MovieWriteEpoch
