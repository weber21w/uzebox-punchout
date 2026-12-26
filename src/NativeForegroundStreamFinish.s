/* Private FG64 continuation: state24,key22,relative vector20,output18.
 * Streaming admission owns arena432 and output MUST be arena+307. Match
 * scratch is dead at the tail handoff. Raw25 occupies349..373 and temporary
 * selections24 occupy374..397. Full key and live state0..348 are untouched.
 * Keep the checked read, full decoder and final epoch check before committing
 * any output, exactly as the generic C finish. No additional allocation.
 */
.section .native_fg_init,"ax",@progbits
.global PO_NativeForegroundStream_Finish
.hidden PO_NativeForegroundStream_Finish
.type PO_NativeForegroundStream_Finish,@function
PO_NativeForegroundStream_Finish:
 .irp r,10,11,12,13,16,17,28,29
 push r\r
 .endr
 movw r10,r24
 movw r12,r22
 movw r28,r18
 adiw r28,42
 movw r30,r24
 ldd r18,Z+10
 ldd r19,Z+11
 movw r22,r20
 sub r22,r18
 sbc r23,r19
 brcc 1f
 rjmp .Lsfinish_format
1:
 /* Exact unsigned16 divisibility25: (n*23593 mod65536) <2622 iff
  * n is a multiple of25, since25*23593 ==1 mod65536 and25*2621 <=65535.
  * Compute only the low16 product, without a division helper or table.
  * These hidden boundaries permit exhaustive testing of the linked code.
  */
.global PO_NativeForegroundStream_Align25Begin
.hidden PO_NativeForegroundStream_Align25Begin
PO_NativeForegroundStream_Align25Begin:
 ldi r18,41
 mul r22,r18
 mov r19,r0
 mov r24,r1
 mul r23,r18
 add r24,r0
 ldi r18,92
 mul r22,r18
 add r24,r0
 clr r1
.global PO_NativeForegroundStream_Align25End
.hidden PO_NativeForegroundStream_Align25End
PO_NativeForegroundStream_Align25End:
 cpi r19,62
 ldi r18,10
 cpc r24,r18
 brsh .Lsfinish_format
 movw r22,r20
 movw r24,r10
 movw r20,r28
 ldi r18,25
 call PO_NativeForegroundVector_ReadChecked
 tst r24
 breq .Lsfinish_return
 movw r24,r10
 movw r22,r12
 movw r20,r28
 ldi r18,25
 movw r16,r28
 subi r16,-25
 sbci r17,255
 call PO_NativeForegroundFixed_Decode
 movw r30,r10
 ldd r18,Z+20
 lds r19,po_epoch
 cp r18,r19
 brne .Lsfinish_interrupted
 tst r24
 breq .Lsfinish_return
 /* Commit eight3-byte selections only after the final epoch check. */
 movw r30,r28
 adiw r30,25
 movw r26,r28
 sbiw r26,42
 ldi r18,8
.Lsfinish_copy:
 .rept 3
 ld r19,Z+
 st X+,r19
 .endr
 dec r18
 brne .Lsfinish_copy
 rjmp .Lsfinish_return
.Lsfinish_format:
 ldi r18,1
 rjmp .Lsfinish_fail
.Lsfinish_interrupted:
 ldi r18,3
.Lsfinish_fail:
 movw r30,r10
 std Z+21,r18
 clr r24
.Lsfinish_return:
 .irp r,29,28,17,16,13,12,11,10
 pop r\r
 .endr
 ret
.size PO_NativeForegroundStream_Finish,.-PO_NativeForegroundStream_Finish
