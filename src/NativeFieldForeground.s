/* Full307-byte key, source24/output22/capacity20/work18 -> length24.
 * Original sprite-row bytes in natural order, all61 port sprites, not first8.
 * Per-body-band group masks only omit groups with no visible candidate at
 * ANY Y in this band. Each remaining sprite still gets the exact Y/X test.
 * No SPI/static allocation. Validate before private-scratch writes; the
 * caller retains the original final field admission responsibility.
 */
.macro fg_require condition
 \condition 1f
 rjmp .Lfield_fg_bad
1:
.endm
.section .text.PO_NativeFieldForeground,"ax",@progbits
.global PO_NativeFieldForeground
.type PO_NativeFieldForeground,@function
PO_NativeFieldForeground:
 .irp reg,10,11,12,13,14,15,16,17,28,29
 push r\reg
 .endr
 mov r0,r24
 or r0,r25
 tst r0
 fg_require brne
 mov r0,r22
 or r0,r23
 tst r0
 fg_require brne
 cpi r20,lo8(307)
 ldi r26,hi8(307)
 cpc r21,r26
 fg_require brsh
 mov r0,r18
 or r0,r19
 tst r0
 fg_require brne
 movw r26,r18
 subi r26,lo8(-432)
 sbci r27,hi8(-432)
 fg_require brcs
 movw r10,r24
 movw r28,r22
 movw r30,r24
 ld r26,Z+
 ld r27,Z+
 mov r0,r26
 or r0,r27
 tst r0
 fg_require brne
 /* Keep work in r20 before loading the source's Y/height into r18/19. */
 movw r20,r18
 ld r18,Z+
 cpi r18,80
 fg_require brsh
 cpi r18,224
 fg_require brlo
 ld r19,Z+
 cpi r19,8
 breq 1f
 cpi r19,16
 fg_require breq
1:
 ld r16,Z+
 cpi r16,32
 fg_require brlo
 ld r17,Z+
 cpi r17,32
 fg_require brlo
 ld r24,Z
 cpi r24,14
 fg_require brlo
 movw r30,r20
 subi r30,lo8(-428)
 sbci r31,hi8(-428)
 ld r24,Z+
 mov r25,r19
 ori r25,192
 cp r24,r25
 fg_require breq
 ld r22,Z+
 lds r0,po_epoch
 cp r22,r0
 fg_require breq
 ld r24,Z+
 cp r24,r26
 fg_require breq
 ld r24,Z
 cp r24,r27
 fg_require breq
 mov r24,r18
 lsr r24
 lsr r24
 lsr r24
 subi r24,10
 movw r30,r20
 subi r30,lo8(-370)
 sbci r31,hi8(-370)
 add r30,r24
 adc r31,r1
 ld r14,Z
 lds r0,po_epoch
 cp r22,r0
 fg_require breq
 lds r0,po_native_prepare_open
 tst r0
 fg_require brne
 adiw r28,2
 clr r23
 tst r14
 brne 1f
 rjmp .Lfield_fg_finish
1:
 adiw r26,12
 ldi r24,8
 mov r12,r24
 ldi r24,5
 mov r15,r24
.Lfield_fg_group:
 sbrs r14,0
 rjmp .Lfield_fg_skip_group
 mov r13,r15
.Lfield_fg_sprite:
 ld r24,X+
 ld r20,X+
 ld r21,X+
 ld r25,X+
 inc r24
 breq .Lfield_fg_next_sprite
 cp r18,r24
 brlo .Lfield_fg_next_sprite
 neg r24
 add r24,r18
 cp r24,r19
 brsh .Lfield_fg_next_sprite
 cpi r25,9
 brlo .Lfield_fg_next_sprite
 cpi r25,240
 brsh .Lfield_fg_next_sprite
 sbrs r21,7
 rjmp 1f
 mov r0,r19
 dec r0
 sub r0,r24
 mov r24,r0
1:
 mov r0,r16
 cpi r19,16
 brne 1f
 sbrc r20,0
 mov r0,r17
 andi r20,254
 sbrc r24,3
 inc r20
1:
 sbrs r21,7
 rjmp 1f
 add r24,r18
 rjmp 2f
1:
 sub r24,r18
2:
 andi r24,7
 andi r21,227
 st Y+,r0
 st Y+,r20
 st Y+,r24
 st Y+,r21
 st Y+,r25
 inc r23
.Lfield_fg_next_sprite:
 dec r13
 brne .Lfield_fg_sprite
 rjmp .Lfield_fg_next_group
.Lfield_fg_skip_group:
 mov r24,r15
 lsl r24
 lsl r24
 add r26,r24
 adc r27,r1
.Lfield_fg_next_group:
 dec r12
 breq .Lfield_fg_finish
 lsr r14
 ldi r24,8
 mov r15,r24
 rjmp .Lfield_fg_group
.Lfield_fg_finish:
 ldi r24,5
 mul r24,r23
 movw r24,r0
 clr r1
 adiw r24,2
 sub r28,r24
 sbc r29,r25
 movw r30,r10
 adiw r30,6
 ld r20,Z+
 ld r21,Z
 st Y+,r20
 st Y,r21
 rjmp .Lfield_fg_return
.Lfield_fg_bad:
 ldi r24,255
 ldi r25,255
.Lfield_fg_return:
 .irp reg,29,28,17,16,15,14,13,12,11,10
 pop r\reg
 .endr
 ret
.size PO_NativeFieldForeground,.-PO_NativeFieldForeground
