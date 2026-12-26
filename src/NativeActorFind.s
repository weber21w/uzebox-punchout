/* reader24/key22/foreground20/length18/to16 ->bool24.
 * Exactly the original referee then solo-Mac admission rules. No opacity
 * guesses, sprite reordering, replacement through behind sprites or edge
 * wrap. Fallback is the original Extended_Find with length2->0 normalization.
 * Anchors r2:reader,r4:key,r6:fg,r8:length,r10:to,r12:match,r13:kind(1ref),
 * left14:15/right16:17. Eight private bytes: row5,virtualAddress2,clip1.
 */
.macro find_require condition
 \condition 1f
 rjmp .Lfind_fallback
1:
.endm
.section .text.PO_NativeActor_Find,"ax",@progbits
.global PO_NativeActor_Find
.type PO_NativeActor_Find,@function
PO_NativeActor_Find:
 mov r0,r24
 or r0,r25
 breq .Lfind_early_bad
 mov r0,r22
 or r0,r23
 breq .Lfind_early_bad
 mov r0,r16
 or r0,r17
 breq .Lfind_early_bad
 mov r0,r18
 or r0,r19
 breq .Lfind_entry
 mov r0,r20
 or r0,r21
 brne .Lfind_entry
.Lfind_early_bad:
 clr r24
 ret
.Lfind_entry:
 .irp reg,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,28,29
 push r\reg
 .endr
 in r28,0x3d
 in r29,0x3e
 sbiw r28,8
 in r0,0x3f
 cli
 out 0x3e,r29
 out 0x3f,r0
 out 0x3d,r28
 movw r2,r24
 movw r4,r22
 movw r6,r20
 movw r8,r18
 movw r10,r16
 movw r30,r2
 ldd r24,Z+27
 tst r24
 find_require breq
 ldd r12,Z+23
 /* Overlay admission requires an explicit foreground header, length2+5N,
  * N0..61. For n=length-2<=305, folding high+low preserves residue mod5
  * without overflow. For byte b, b%5==0 iff (b*205 mod256)<52. */
 movw r24,r8
 sbiw r24,2
 find_require brsh
 cpi r24,lo8(306)
 ldi r18,hi8(306)
 cpc r25,r18
 find_require brlo
 add r24,r25
 ldi r25,205
 mul r24,r25
 mov r24,r0
 clr r1
 cpi r24,52
 find_require brlo
 movw r30,r6
 ld r24,Z
 cp r24,r12
 find_require breq
 movw r30,r4
 ldd r22,Z+4
 cpi r22,8
 find_require brlo
 ld r24,Z
 ldd r25,Z+1
 mov r0,r24
 or r0,r25
 breq .Lfind_referee
 /* Solo Mac: no referee, origin9..16, class in the actual table. */
 clr r13
 ldd r18,Z+2
 ldd r19,Z+3
 or r18,r19
 find_require breq
 ldd r18,Z+5
 subi r18,9
 cpi r18,8
 find_require brlo
 ldd r18,Z+6
 tst r18
 find_require breq
 rjmp .Lfind_class
.Lfind_referee:
 ldi r18,1
 mov r13,r18
 mov r18,r12
 cpi r18,14
 find_require brlo
 ldd r18,Z+5
 tst r18
 find_require breq
 ldd r18,Z+6
 cpi r18,8
 brlo 1f
 subi r18,16
 cpi r18,17
 find_require brlo
1:
 ldd r24,Z+2
 ldd r25,Z+3
.Lfind_class:
 movw r30,r2
 ldd r18,Z+14
 ldd r19,Z+15
 cp r18,r24
 cpc r19,r25
 find_require brsh
 movw r14,r24
 .rept 3
 lsl r24
 rol r25
 .endr
 or r24,r22
 ori r25,128
 tst r13
 breq 1f
 ori r25,64
1:
 std Y+6,r24
 std Y+7,r25
 std Y+8,r1
 movw r24,r14
 tst r13
 brne .Lfind_select_referee
 movw r20,r28
 subi r20,lo8(-1)
 sbci r21,hi8(-1)
 call PO_NativeSoloMac_Select
 tst r24
 find_require brne
 /* Mac left uses original crop16 coordinates. */
 movw r30,r4
 ldd r24,Z+5
 clr r25
 .rept 3
 lsl r24
 .endr
 rjmp .Lfind_mac_camera
.Lfind_select_referee:
 mov r20,r12
 movw r18,r28
 subi r18,lo8(-1)
 sbci r19,hi8(-1)
 call PO_NativeReferee_Select
 tst r24
 find_require brne
 movw r30,r4
 ldd r24,Z+6
 clr r25
 .rept 3
 lsl r24
 rol r25
 .endr
 ldd r18,Y+3
 clr r19
 sbrc r18,7
 ldi r19,255
 add r24,r18
 adc r25,r19
 adiw r24,8
.Lfind_mac_camera:
 movw r30,r6
 ldd r18,Z+1
 sub r24,r18
 sbc r25,r1
 subi r24,lo8(-176)
 sbci r25,hi8(-176)
 movw r14,r24
 ldd r18,Y+4
 add r24,r18
 adc r25,r1
 movw r16,r24
 tst r13
 brne .Lfind_referee_bounds
 /* Signed Mac left>=-8, right<=216. */
 ldi r24,lo8(-8)
 ldi r25,hi8(-8)
 cp r14,r24
 cpc r15,r25
 find_require brge
 ldi r24,217
 clr r25
 cp r16,r24
 cpc r17,r25
 find_require brlt
 rjmp .Lfind_sprites
.Lfind_referee_bounds:
 tst r15
 find_require breq
 mov r24,r14
 cpi r24,225
 find_require brlo
 ldd r24,Y+5
 tst r24
 breq .Lfind_referee_light
 /* A heavy SPI replacement is legal only with explicit empty FG. */
 mov r24,r8
 mov r25,r9
 sbiw r24,2
 find_require breq
 mov r24,r14
 cpi r24,16
 find_require brsh
 cpi r24,144
 find_require brlo
 rjmp .Lfind_commit
.Lfind_referee_light:
 ldi r24,225
 cp r16,r24
 cpc r17,r1
 brlo .Lfind_sprites
 sub r24,r14
 std Y+8,r24
 ldi r24,224
 mov r16,r24
 clr r17
.Lfind_sprites:
 movw r26,r6
 adiw r26,2
 movw r22,r8
 subi r22,2
 sbci r23,0
 or r22,r23
 breq .Lfind_commit
 /* Restore the low byte: OR was only for zero, not the remaining count. */
 movw r22,r8
 subi r22,2
 sbci r23,0
.Lfind_sprite:
 ld r18,X+
 ld r20,X+
 ld r19,X+
 ld r21,X+
 ld r20,X+
 cpi r18,32
 find_require brlo
 cpi r19,8
 find_require brlo
 mov r24,r21
 andi r24,28
 find_require breq
 cpi r20,9
 find_require brsh
 cpi r20,240
 find_require brlo
 sbrc r21,5
 rjmp .Lfind_next_sprite
 tst r13
 breq .Lfind_front_sprite
 cp r14,r16
 cpc r15,r17
 brge .Lfind_next_sprite
.Lfind_front_sprite:
 mov r24,r20
 clr r25
 tst r13
 breq 1f
 subi r24,8
 sbci r25,0
 rjmp 2f
1:
 subi r24,16
 sbci r25,0
2:
 cp r24,r16
 cpc r25,r17
 brge .Lfind_next_sprite
 adiw r24,8
 cp r14,r24
 cpc r15,r25
 find_require brge
.Lfind_next_sprite:
 subi r22,5
 sbci r23,0
 brne .Lfind_sprite
.Lfind_commit:
 movw r26,r10
 ldd r24,Y+6
 ldd r25,Y+7
 ldd r18,Y+8
 st X+,r24
 st X+,r25
 st X+,r18
 .rept 4
 st X+,r1
 .endr
 ldi r24,1
 rjmp .Lfind_return
.Lfind_fallback:
 /* Restore the original ABI BEFORE freeing this frame. A tail call keeps
  * the C metadata fallback from nesting under the assembly selector frame. */
 movw r24,r2
 movw r22,r4
 movw r20,r6
 movw r18,r8
 adiw r28,8
 in r0,0x3f
 cli
 out 0x3e,r29
 out 0x3f,r0
 out 0x3d,r28
 .irp reg,29,28,17,16,15,14,13,12,11,10,9,8,7,6,5,4,3,2
 pop r\reg
 .endr
 tst r19
 brne .Lfind_tail
 cpi r18,2
 brne .Lfind_tail
 movw r30,r24
 ldd r26,Z+23
 movw r30,r20
 ld r27,Z
 cp r26,r27
 breq 1f
 clr r24
 ret
1:
 clr r18
 clr r19
 clr r20
 clr r21
.Lfind_tail:
 mov r0,r18
 or r0,r19
 brne 1f
 clr r20
 clr r21
1:
 jmp PO_NativeRowExtended_Find
.Lfind_return:
 /* Common epilogue has no extra call/return stack depth. */
 adiw r28,8
 in r0,0x3f
 cli
 out 0x3e,r29
 out 0x3f,r0
 out 0x3d,r28
 .irp reg,29,28,17,16,15,14,13,12,11,10,9,8,7,6,5,4,3,2
 pop r\reg
 .endr
 ret
.size PO_NativeActor_Find,.-PO_NativeActor_Find
