/* Exact ten-byte command packing. Normal AVR C ABI: state=r25:r24,
 * OP pointer=r23:r22, trim=r20, record index=r19:r18. No callee-saved
 * register or r1 is modified. Full batches tail-call the checked C flush;
 * the per-row path has no frame and uses only caller-saved registers.
 * Offsets are checked with _Static_assert in the C reference translation. */
.section .text.PO_NativeDirectCommands_Emit,"ax",@progbits
.global PO_NativeDirectCommands_Emit
.type PO_NativeDirectCommands_Emit,@function
PO_NativeDirectCommands_Emit:
 movw r30,r24
 ldd r26,Z+2
 ldd r27,Z+3
 ldd r21,Z+45
 add r26,r21
 adc r27,r1
 movw r30,r22
 ld r0,Z+
 st X+,r0
 ld r0,Z+
 st X+,r0
 ld r0,Z
 st X+,r0
 movw r30,r24
 ldd r0,Z+17
 st X+,r0
 ldd r0,Z+18
 st X+,r0
 ldd r0,Z+19
 st X+,r0
 ldd r0,Z+20
 st X+,r0
 ldd r0,Z+21
 st X+,r0
 ldd r0,Z+22
 st X+,r0
 st X,r20
 subi r21,-10
 std Z+45,r21
 ldd r0,Z+46
 cp r21,r0
 breq .Lemit_flush
 ldi r24,1
 ret
.Lemit_flush:
 movw r22,r18
 jmp PO_NativeDirectCommands_Flush
.size PO_NativeDirectCommands_Emit,.-PO_NativeDirectCommands_Emit
