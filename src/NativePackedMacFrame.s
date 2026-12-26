/* Exact packed human Mac stage: size/null/attract gate, bank11, input,
 * sequence, pending pose, then restore the current opponent bank byte.
 * r24:RAM,r22:logical size ->r24:error. Y:RAM,r16:size survive callbacks.
 * No new static RAM, SPI protocol, script/pose data or clock definition.
 */
.section .text.PO_NativePackedMac_Frame,"ax",@progbits
.global PO_NativePackedMac_Frame
.type PO_NativePackedMac_Frame,@function
PO_NativePackedMac_Frame:
 mov r18,r24
 or r18,r25
 breq .Lmac_frame_memory
 cpi r23,8
 brlo .Lmac_frame_memory
 movw r30,r24
 ldd r18,Z+4
 cpi r18,255
 breq .Lmac_frame_run
 ldi r24,4
 ret
.Lmac_frame_memory:
 ldi r24,1
 ret
.Lmac_frame_run:
 push r16
 push r17
 push r28
 push r29
 movw r28,r24
 movw r16,r22
 ldi r18,11
 std Y+13,r18
 call PO_Input_SelectFight
 movw r24,r28
 movw r22,r16
 call PO_MacSequence_Frame
 tst r24
 brne .Lmac_frame_restore
 movw r24,r28
 movw r22,r16
 call PO_NativeFight_MacPose
.Lmac_frame_restore:
 ldd r18,Y+2
 std Y+13,r18
 pop r29
 pop r28
 pop r17
 pop r16
 ret
.size PO_NativePackedMac_Frame,.-PO_NativePackedMac_Frame
