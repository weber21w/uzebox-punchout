/* Private grouped-field decoder, same seven-argument ABI as its C model:
 * reader24,address22,bytes20,count18,index16,output14,work12. No SPI.
 * Read the sixteen payload bytes before the second epoch check. Public
 * output remains untouched on failure. Only ten saved registers, no frame.
 * The backend epoch provider is the frontend's volatile po_epoch byte.
 */
.macro gd_need condition,target
 \condition .Lgd_ok_\@
 rjmp \target
.Lgd_ok_\@:
.endm
.section .text.PO_NativeIndependent_CachedDecode,"ax",@progbits
.global PO_NativeIndependent_CachedDecode
.type PO_NativeIndependent_CachedDecode,@function
PO_NativeIndependent_CachedDecode:
 mov r0,r24
 or r0,r25
 gd_need brne,.Lgd_zero
 mov r0,r14
 or r0,r15
 gd_need brne,.Lgd_zero
 mov r0,r12
 or r0,r13
 gd_need brne,.Lgd_zero
 movw r30,r24
 ldd r19,Z+27
 tst r19
 gd_need breq,.Lgd_zero
 tst r20
 gd_need breq,.Lgd_zero
 cpi r18,1
 gd_need breq,.Lgd_zero
 tst r16
 gd_need breq,.Lgd_zero
 cpi r23,127
 gd_need breq,.Lgd_zero
 cpi r22,8
 gd_need brlo,.Lgd_zero
 movw r30,r12
 ldd r26,Z+16
 ldd r27,Z+17
 mov r0,r26
 or r0,r27
 gd_need brne,.Lgd_zero
 movw r30,r26
 subi r30,lo8(-128)
 sbci r31,hi8(-128)
 ld r19,Z
 cpi r19,182
 gd_need breq,.Lgd_zero
 ldd r19,Z+10
 ldd r20,Z+11
 cp r19,r24
 cpc r20,r25
 gd_need breq,.Lgd_zero
 ldd r19,Z+9
 cp r19,r22
 gd_need breq,.Lgd_zero
 ldd r20,Z+8
 ldi r19,1
 mov r21,r22
 tst r21
 breq .Lgd_mask
.Lgd_shift:
 lsl r19
 dec r21
 brne .Lgd_shift
.Lgd_mask:
 and r19,r20
 gd_need brne,.Lgd_zero
 lds r0,po_epoch
 ldd r19,Z+1
 cp r19,r0
 gd_need breq,.Lgd_interrupted
 /* The maximum selected offset is112, within the validated128B array. */
 mov r19,r22
 swap r19
 movw r30,r26
 add r30,r19
 adc r31,r1
 .irp reg,2,3,4,5,6,7,8,9,10,11
 push r\reg
 .endr
 .irp reg,2,3,4,5,6,7,8,9,10,11,18,19,20,21,22,23
 ld r\reg,Z+
 .endr
 lds r26,po_epoch
 cp r26,r0
 brne .Lgd_loaded_interrupted
 movw r26,r14
 .irp reg,2,3,4,5,6,7,8,9,10,11,18,19,20,21,22,23
 st X+,r\reg
 .endr
 .irp reg,11,10,9,8,7,6,5,4,3,2
 pop r\reg
 .endr
 ldi r24,1
 ret
.Lgd_loaded_interrupted:
 .irp reg,11,10,9,8,7,6,5,4,3,2
 pop r\reg
 .endr
.Lgd_interrupted:
 movw r30,r24
 std Z+26,r1
 ldi r19,3
 std Z+27,r19
.Lgd_zero:
 ldi r24,0
 ret
.size PO_NativeIndependent_CachedDecode,.-PO_NativeIndependent_CachedDecode
