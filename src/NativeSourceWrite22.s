/* Cache/command writes,17 clocks between payload bytes. The general entry
 * requires a nonzero byte count. Normal AVR C ABI: bank=r24,address=r23:r22,
 * source=r21:r20,count=r18. Clobbers only r19,r25,X and flags. */
#include <avr/io.h>
.section .text.PO_NativeSourceWrite22,"ax",@progbits
.global PO_NativeSourceWrite22
PO_NativeSourceWrite22:
 ldi r18,22
.global PO_NativeSourceWrite
PO_NativeSourceWrite:
 cbi _SFR_IO_ADDR(PORTA),4
 ldi r25,2
 out _SFR_IO_ADDR(SPDR),r25
 .rept 15
 nop
 .endr
 out _SFR_IO_ADDR(SPDR),r24
 .rept 15
 nop
 .endr
 out _SFR_IO_ADDR(SPDR),r23
 .rept 15
 nop
 .endr
 out _SFR_IO_ADDR(SPDR),r22
 movw r26,r20
 mov r19,r18
 .rept 12
 nop
 .endr
.Lsource_write22:
 ld r25,X+
 out _SFR_IO_ADDR(SPDR),r25
 dec r19
 breq .Lsource_write22_done
 .rept 10
 nop
 .endr
 rjmp .Lsource_write22
.Lsource_write22_done:
 .rept 12
 nop
 .endr
 sbi _SFR_IO_ADDR(PORTA),4
 ret
