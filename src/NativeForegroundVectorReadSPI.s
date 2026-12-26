/* Production SPI variant of the checked FG64 read. Same logical/read/epoch
 * semantics as ReadChecked with PlayableNativeRows' always-success physical
 * provider. Validated bounds permit calling the kernel directly, avoiding
 * its redundant C range checks. Generic failing providers use the other ASM
 * variant. Three saved bytes, no local frame/static SRAM. */
.section .text.PO_NativeForegroundVector_ReadChecked,"ax",@progbits
.global PO_NativeForegroundVector_ReadChecked
.type PO_NativeForegroundVector_ReadChecked,@function
PO_NativeForegroundVector_ReadChecked:
 push r15
 push r16
 push r17
 movw r16,r24
 movw r30,r24
 tst r18
 brne 1f
 rjmp .Lfs_format
1:
 ldd r24,Z+4
 ldd r25,Z+5
 cp r22,r24
 cpc r23,r25
 brlo 1f
 rjmp .Lfs_format
1:
 sub r24,r22
 sbc r25,r23
 cp r24,r18
 cpc r25,r1
 brsh 1f
 rjmp .Lfs_format
1:
 movw r26,r22
 ld r22,Z
 ldd r23,Z+1
 ldd r24,Z+2
 ldd r25,Z+3
 add r22,r26
 adc r23,r27
 adc r24,r1
 adc r25,r1
 tst r25
 breq 1f
 rjmp .Lfs_format
1:
 cpi r24,2
 brlo 1f
 rjmp .Lfs_format
1:
 movw r26,r22
 add r26,r18
 adc r27,r1
 brcc .Lfs_range_ok
 or r26,r27
 breq .Lfs_range_ok
 rjmp .Lfs_format
.Lfs_range_ok:
 ldd r15,Z+20
 lds r19,po_epoch
 cp r15,r19
 breq 1f
 rjmp .Lfs_interrupted
1:
 /* The kernel count is16-bit even though this API's count is8-bit. */
 clr r19
 call SpiRamReadInto
 lds r24,po_epoch
 cp r15,r24
 brne .Lfs_interrupted
 ldi r24,1
 rjmp .Lfs_return
.Lfs_format:
 ldi r18,1
 rjmp .Lfs_fail
.Lfs_interrupted:
 ldi r18,3
.Lfs_fail:
 movw r30,r16
 std Z+21,r18
 clr r24
.Lfs_return:
 pop r17
 pop r16
 pop r15
 ret
.size PO_NativeForegroundVector_ReadChecked,.-PO_NativeForegroundVector_ReadChecked
