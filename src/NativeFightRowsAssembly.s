/* Complete row coordinator. Select instead of NativeFightRowsMemoMapper.c.
 * Original adapters still decide graphics/priority/source/clip semantics.
 * No static allocation, SPI writes, frontend publication or game clock.
 *
 * ABI: state24, source22, top20, tired18, fallbackID16, fallbackX14,
 *      work12, capacity10, output8 (pointers/words use low:high pairs).
 * Preserved anchors r2:3=state, r4:5=source, r6:7=work, r8:9=output.
 * 63-byte local frame, all accesses within Y+1..63:
 * program1..16; glyph17..25 -> view17..21; source26..33 -> selection26..32;
 * row34..44; ids45..48; first49..50; high51; viewport52; band53; y54;
 * epoch55; actor56; top57; tired58; fallbackX59; fallbackID60..61;
 * memoEpoch62. Private caller work layout is unchanged from MapperBatch.
 */
.macro reject_if condition
 \condition 1f
 rjmp .Lrow_bad
1:
.endm

/* Exact non-wrapping-distance alias predicate from the portable producer:
 * a<=b ? b-a<n : a-b<m. Clobbers r24..27 only; anchors unchanged.
 */
.macro disjoint al,ah,n,bl,bh,m
 cp \al,\bl
 cpc \ah,\bh
 brlo 1f
 breq 1f
 mov r24,\al
 mov r25,\ah
 sub r24,\bl
 sbc r25,\bh
 ldi r26,lo8(\m)
 ldi r27,hi8(\m)
 rjmp 2f
1:
 mov r24,\bl
 mov r25,\bh
 sub r24,\al
 sbc r25,\ah
 ldi r26,lo8(\n)
 ldi r27,hi8(\n)
2:
 cp r24,r26
 cpc r25,r27
 reject_if brsh
.endm

.macro admitted
 lds r24,po_native_prepare_open
 tst r24
 reject_if brne
 lds r24,po_epoch
 ldd r25,Y+55
 cp r24,r25
 reject_if breq
.endm

.section .text.PO_NativeFightRows_AssemblyBuild,"ax",@progbits
.global PO_NativeFightRows_AssemblyBuild
.type PO_NativeFightRows_AssemblyBuild,@function
PO_NativeFightRows_AssemblyBuild:
 .irp reg,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,28,29
 push r\reg
 .endr
 in r28,0x3d
 in r29,0x3e
 sbiw r28,63
 in r0,0x3f
 cli
 out 0x3e,r29
 out 0x3f,r0
 out 0x3d,r28
 movw r2,r24
 movw r4,r22
 movw r6,r12
 std Y+57,r20
 std Y+58,r18
 std Y+59,r14
 std Y+60,r16
 std Y+61,r17

 /* Validate before touching caller scratch or result. */
 mov r24,r2
 or r24,r3
 reject_if brne
 movw r30,r2
 ld r18,Z
 ldd r19,Z+1
 mov r24,r18
 or r24,r19
 reject_if brne
 mov r24,r4
 or r24,r5
 reject_if brne
 movw r30,r4
 ld r20,Z
 ldd r21,Z+1
 mov r24,r20
 or r24,r21
 reject_if brne
 mov r24,r6
 or r24,r7
 reject_if brne
 mov r24,r8
 or r24,r9
 reject_if brne
 ldi r24,lo8(432)
 ldi r25,hi8(432)
 cp r10,r24
 cpc r11,r25
 reject_if brsh
 ldd r24,Z+2
 cpi r24,80
 reject_if brsh
 cpi r24,224
 reject_if brlo
 std Y+54,r24
 lsr r24
 lsr r24
 lsr r24
 std Y+53,r24
 ldd r24,Z+3
 cpi r24,8
 breq 1f
 cpi r24,16
 reject_if breq
1:
 ldd r24,Z+4
 cpi r24,32
 reject_if brlo
 ldd r24,Z+5
 cpi r24,4
 reject_if brlo
 ldd r24,Z+6
 cpi r24,14
 reject_if brlo
 movw r30,r2
 ldd r25,Z+23
 cp r24,r25
 reject_if breq
 ldd r24,Y+58
 cpi r24,2
 reject_if brlo
 disjoint r2,r3,28,r6,r7,432
 disjoint r18,r19,16,r6,r7,432
 disjoint r4,r5,8,r6,r7,432
 disjoint r20,r21,256,r6,r7,432
 disjoint r8,r9,11,r2,r3,28
 disjoint r8,r9,11,r4,r5,8
 disjoint r8,r9,11,r20,r21,256
 disjoint r8,r9,11,r18,r19,16
 lds r24,po_epoch
 std Y+55,r24
 admitted

 /* Original sprite-zero viewport, with a 16-bit split (OAM Y254/255). */
 movw r30,r20
 ld r24,Z
 clr r25
 adiw r24,2
 ldd r22,Y+54
 clr r23
 movw r30,r4
 ldd r18,Z+7
 ldd r16,Y+57
 cp r22,r24
 cpc r23,r25
 brlo .Lviewport_top
 brne .Lviewport_bottom
 andi r16,248
 andi r18,7
 or r18,r16
 rjmp .Lviewport_done
.Lviewport_top:
 mov r18,r16
.Lviewport_bottom:
.Lviewport_done:
 std Y+52,r18
 /* Batch query: work24,OAM22,y20,height18,top16,bottom14. */
 ld r22,Z
 ldd r23,Z+1
 ldd r20,Y+54
 ldd r18,Z+3
 ldd r16,Y+57
 ldd r14,Z+7
 movw r24,r6
 call PO_NativeMapperBatch_LineHigh
 cpi r24,2
 reject_if brlo
 std Y+51,r24
 std Y+45,r1
 std Y+46,r1
 std Y+47,r1
 std Y+48,r1
 std Y+49,r1
 std Y+50,r1
 std Y+56,r1

.Lactor:
 ldd r24,Y+56
 ldd r22,Y+53
 tst r24
 brne .Lref_band
 cpi r22,11
 brsh 1f
 rjmp .Lactor_next
1:
 cpi r22,28
 brlo 1f
 rjmp .Lactor_next
1:
 rjmp .Lclassify
.Lref_band:
 cpi r22,24
 breq .Lclassify
 cpi r22,17
 brsh 1f
 rjmp .Lactor_next
1:
 cpi r22,23
 brlo 1f
 rjmp .Lactor_next
1:
.Lclassify:
 .irp off,17,18,19,20,21,22,23,24,25
 std Y+\off,r1
 .endr
 movw r30,r4
 ldd r24,Z+5
 std Y+22,r24
 ldd r24,Y+51
 std Y+23,r24
 ldd r24,Y+56
 std Y+24,r24
 lds r24,po_epoch
 std Y+62,r24
 movw r24,r28
 adiw r24,17
 ldd r22,Y+53
 ldd r20,Y+52
 movw r18,r6
 ldd r16,Y+51
 call PO_NativeFightGlyph_MemoProbe
 cpi r24,255
 brne .Lhave_class
 cpi r25,255
 brne .Lhave_class
 movw r24,r28
 adiw r24,17
 ldd r22,Y+53
 ldd r20,Y+52
 movw r18,r6
 ldd r16,Y+51
 call PO_NativeGlyph_LineStateExtended
 cpi r24,255
 brne .Lstore_class
 cpi r25,255
 reject_if brne
.Lstore_class:
 /* Preserve ID across the void memo call, without another local frame. */
 movw r10,r24
 movw r14,r24
 movw r24,r28
 adiw r24,17
 ldd r22,Y+53
 ldd r20,Y+52
 movw r18,r6
 ldd r16,Y+51
 ldd r12,Y+62
 call PO_NativeFightGlyph_MemoStore
 movw r24,r10
.Lhave_class:
 ldd r18,Y+56
 movw r30,r28
 adiw r30,45
 add r30,r18
 adc r31,r1
 add r30,r18
 adc r31,r1
 st Z+,r24
 st Z,r25
 movw r30,r28
 adiw r30,49
 add r30,r18
 adc r31,r1
 ldd r24,Y+25
 st Z,r24
.Lactor_next:
 ldd r24,Y+56
 inc r24
 std Y+56,r24
 cpi r24,2
 brsh 1f
 rjmp .Lactor
1:
 movw r24,r6
 subi r24,lo8(-341)
 sbci r25,hi8(-341)
 ldd r22,Y+45
 ldd r23,Y+46
 ldd r20,Y+47
 ldd r21,Y+48
 ldd r18,Y+54
 ldd r16,Y+49
 ldd r14,Y+50
 call PO_NativeRow_Key
 tst r24
 reject_if brne
 .irp off,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16
 std Y+\off,r1
 .endr
 ldd r24,Y+45
 ldd r25,Y+46
 ldd r18,Y+47
 ldd r19,Y+48
 or r24,r25
 or r24,r18
 or r24,r19
 brne .Lforeground
 rjmp .Ldecoded
.Lforeground:
 movw r26,r4
 movw r30,r28
 adiw r30,26
 .rept 8
 ld r18,X+
 st Z+,r18
 .endr
 ldd r18,Y+52
 std Y+33,r18
 movw r24,r28
 adiw r24,26
 movw r22,r6
 subi r22,lo8(-34)
 sbci r23,hi8(-34)
 ldi r20,lo8(307)
 ldi r21,hi8(307)
 call PO_NativeSoloMac_Foreground
 cpi r24,255
 brne 1f
 cpi r25,255
 reject_if brne
1:
 movw r18,r24
 movw r24,r2
 movw r22,r6
 subi r22,lo8(-341)
 sbci r23,hi8(-341)
 movw r20,r6
 subi r20,lo8(-34)
 sbci r21,hi8(-34)
 movw r16,r28
 subi r16,lo8(-26)
 sbci r17,hi8(-26)
 call PO_NativeReferee_Find
 tst r24
 reject_if brne
 ldd r24,Y+32
 sbrc r24,0
 rjmp .Ldecoded
 movw r24,r2
 ldd r22,Y+26
 ldd r23,Y+27
 ldd r20,Y+28
 ldd r18,Y+29
 ldd r16,Y+30
 movw r14,r28
 ldi r30,1
 add r14,r30
 adc r15,r1
 call PO_NativeReferee_Decode
 tst r24
 reject_if brne
.Ldecoded:
 movw r30,r2
 ldd r24,Z+27
 tst r24
 reject_if breq
 admitted
 /* Glyph storage is now the five-byte row view. */
 movw r30,r2
 ldd r24,Z+18
 ldd r25,Z+19
 std Y+17,r24
 std Y+18,r25
 movw r30,r6
 subi r30,lo8(-341)
 sbci r31,hi8(-341)
 ldd r24,Y+45
 ldd r25,Y+46
 or r24,r25
 breq 1f
 ldd r24,Z+5
 rjmp 2f
1:
 ldd r24,Z+6
2:
 std Y+19,r24
 ldd r24,Y+52
 std Y+20,r24
 ldd r24,Y+58
 std Y+21,r24
 movw r24,r28
 adiw r24,1
 movw r22,r28
 subi r22,lo8(-17)
 sbci r23,hi8(-17)
 ldd r18,Y+60
 ldd r19,Y+61
 clr r20
 clr r21
 ldd r16,Y+59
 movw r14,r28
 ldi r30,34
 add r14,r30
 adc r15,r1
 call PO_NativeReferee_Row
 tst r24
 reject_if brne
 ldd r24,Y+54
 cpi r24,88
 brlo .Ledge
 rjmp .Lcommit
.Ledge:
 ldd r24,Y+38
 ldd r25,Y+39
 ldd r18,Y+17
 ldd r19,Y+18
 cp r24,r18
 cpc r25,r19
 reject_if breq
 ldd r24,Y+40
 ldd r25,Y+41
 cp r24,r18
 cpc r25,r19
 reject_if breq
 movw r30,r4
 ldd r20,Z+3
 ld r24,Z
 ldd r25,Z+1
 movw r30,r24
 adiw r30,12
 ldi r22,61
 ldd r21,Y+54
.Ledge_scan:
 ldd r24,Z+3
 cpi r24,9
 brlo .Ledge_next
 cpi r24,16
 brsh .Ledge_next
 ld r24,Z
 mov r25,r21
 sub r25,r24
 brlo .Ledge_next
 breq .Ledge_next
 dec r25
 cp r25,r20
 reject_if brsh
.Ledge_next:
 adiw r30,4
 dec r22
 brne .Ledge_scan
 /* Retain the original second cache admission on the background edge. */
 movw r30,r4
 ld r22,Z
 ldd r23,Z+1
 ldd r20,Y+54
 ldd r18,Z+3
 ldd r16,Y+57
 ldd r14,Z+7
 movw r24,r6
 call PO_NativeMapperBatch_LineHigh
 cpi r24,2
 reject_if brlo
 clr r18
 tst r24
 breq 1f
 movw r30,r4
 ldd r18,Z+5
1:
 movw r30,r4
 ldd r24,Z+6
 ldd r22,Y+54
 ldd r20,Y+52
 call PO_NativeFightEdge_Select
 mov r18,r24
 or r18,r25
 reject_if brne
 std Y+38,r24
 std Y+39,r25
 std Y+43,r1
.Lcommit:
 admitted
 movw r26,r8
 movw r30,r28
 adiw r30,34
 .rept 11
 ld r18,Z+
 st X+,r18
 .endr
 ldi r24,1
 rjmp .Lrow_return
.Lrow_bad:
 clr r24
.Lrow_return:
 adiw r28,63
 in r0,0x3f
 cli
 out 0x3e,r29
 out 0x3f,r0
 out 0x3d,r28
 .irp reg,29,28,17,16,15,14,13,12,11,10,9,8,7,6,5,4,3,2
 pop r\reg
 .endr
 ret
.size PO_NativeFightRows_AssemblyBuild,.-PO_NativeFightRows_AssemblyBuild
