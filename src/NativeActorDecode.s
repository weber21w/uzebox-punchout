/* ABI: state24/address22/bytes20/count18/index16/to14.
 * Exact physical/Mac-virtual/referee-virtual program decoder. The original
 * C physical wrapper's second16-byte temporary is unnecessary: the predictor
 * already preserves output on failure, and coordinate placement cannot fail.
 * Virtual selections use only an8-byte local frame (row5,kind,clip,skip).
 */
.macro decode_require condition
 \condition 1f
 rjmp .Ldecode_bad
1:
.endm
.section .text.PO_NativeActor_Decode,"ax",@progbits
.global PO_NativeActor_Decode
.type PO_NativeActor_Decode,@function
PO_NativeActor_Decode:
 sbrc r23,7
 rjmp .Ldecode_virtual
 /* Physical path: preserve the output pointer across the atomic predictor,
  * then apply the original byte-wrapped crop16 -> crop8 displacement. */
 mov r0,r14
 or r0,r15
 brne 1f
 clr r24
 ret
1:
 push r14
 push r15
 call PO_NativeRowPredict_DecodeStorage
 tst r24
 breq .Lphysical_return
 movw r30,r14
 ldd r18,Z+15
 sbrs r18,1
 rjmp 1f
 ldd r19,Z+12
 subi r19,lo8(-8)
 std Z+12,r19
1:
 sbrs r18,2
 rjmp .Lphysical_return
 ldd r19,Z+13
 subi r19,lo8(-8)
 std Z+13,r19
.Lphysical_return:
 pop r15
 pop r14
 ret
.Ldecode_virtual:
 push r14
 push r15
 push r16
 push r17
 push r28
 push r29
 in r28,0x3d
 in r29,0x3e
 sbiw r28,8
 in r0,0x3f
 cli
 out 0x3e,r29
 out 0x3f,r0
 out 0x3d,r28
 mov r0,r24
 or r0,r25
 tst r0
 decode_require brne
 mov r0,r14
 or r0,r15
 tst r0
 decode_require brne
 movw r30,r24
 ldd r19,Z+27
 tst r19
 decode_require breq
 tst r18
 decode_require breq
 tst r16
 decode_require breq
 std Y+7,r20
 std Y+8,r1
 mov r19,r23
 andi r19,192
 cpi r19,192
 breq .Ldecode_referee
 /* 8000..BFFF: Mac glyph/fine. */
 tst r20
 decode_require breq
 ldi r18,1
 std Y+6,r18
 movw r24,r22
 andi r25,127
 rjmp .Ldecode_glyph
.Ldecode_referee:
 cpi r20,66
 decode_require brlo
 ldi r18,2
 std Y+6,r18
 movw r24,r22
 andi r25,63
.Ldecode_glyph:
 andi r22,7
 .rept 3
 lsr r25
 ror r24
 .endr
 ldd r18,Z+14
 ldd r19,Z+15
 cp r18,r24
 cpc r19,r25
 decode_require brsh
 ldd r18,Y+6
 cpi r18,2
 breq .Lselect_referee
 movw r20,r28
 subi r20,lo8(-1)
 sbci r21,hi8(-1)
 call PO_NativeSoloMac_Select
 tst r24
 decode_require brne
 /* If this is a dual Mac row, obtain the same calibrated A bridge PC. */
 ldd r18,Y+5
 tst r18
 breq .Lsolo_single
 call PO_NativeSoloMac_BridgePC
 movw r16,r24
 rjmp .Lsolo_program
.Lsolo_single:
 ldd r16,Y+1
 ldd r17,Y+2
.Lsolo_program:
 movw r30,r14
 .irp off,0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15
 std Z+\off,r1
 .endr
 std Z+8,r16
 std Z+9,r17
 ldd r18,Y+3
 subi r18,lo8(-8)
 std Z+12,r18
 ldi r19,2
 ldd r20,Y+5
 tst r20
 breq 1f
 ldd r20,Y+1
 ldd r21,Y+2
 std Z+10,r20
 std Z+11,r21
 std Z+13,r18
 ldi r19,6
1:
 std Z+15,r19
 rjmp .Ldecode_good
.Lselect_referee:
 ldd r20,Z+23
 movw r18,r28
 subi r18,lo8(-1)
 sbci r19,hi8(-1)
 call PO_NativeReferee_Select
 tst r24
 decode_require brne
 ldd r22,Y+7
 tst r22
 breq .Lreferee_program
 ldd r18,Y+5
 tst r18
 decode_require breq
 dec r22
 movw r24,r28
 adiw r24,1
 call PO_NativeReferee_Clip
 cpi r24,36
 decode_require brlo
 std Y+8,r24
.Lreferee_program:
 movw r30,r14
 .irp off,0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15
 std Z+\off,r1
 .endr
 ldd r18,Y+1
 ldd r19,Y+2
 ldd r20,Y+3
 ldd r21,Y+5
 tst r21
 breq .Lreferee_light
 st Z,r18
 std Z+1,r19
 std Z+4,r18
 std Z+5,r19
 std Z+14,r20
 ldi r18,33
 std Z+15,r18
 rjmp .Ldecode_good
.Lreferee_light:
 std Z+10,r18
 std Z+11,r19
 std Z+12,r20
 ldd r18,Y+4
 std Z+13,r18
 ldd r18,Y+8
 std Z+14,r18
 ldi r18,32
 std Z+15,r18
.Ldecode_good:
 ldi r24,1
 rjmp .Ldecode_return
.Ldecode_bad:
 clr r24
.Ldecode_return:
 adiw r28,8
 in r0,0x3f
 cli
 out 0x3e,r29
 out 0x3f,r0
 out 0x3d,r28
 pop r29
 pop r28
 pop r17
 pop r16
 pop r15
 pop r14
 ret
.size PO_NativeActor_Decode,.-PO_NativeActor_Decode
