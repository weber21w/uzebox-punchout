/* Private bounded semantic-row invalidation. No SPI/static/caller allocation.
 * Mark helpers OR bits only; input and mask spans are checked by the runner.
 */
.section .text.PO_NativeRowMemo_ConfigChanged,"ax",@progbits
.global PO_NativeRowMemo_ConfigChanged
.hidden PO_NativeRowMemo_ConfigChanged
.type PO_NativeRowMemo_ConfigChanged,@function
PO_NativeRowMemo_ConfigChanged:
 movw r26,r24
 movw r30,r22
 .rept 4
 ld r18,X+
 ld r19,Z+
 cp r18,r19
 brne 1f
 .endr
 adiw r26,2
 adiw r30,2
 .rept 3
 ld r18,X+
 ld r19,Z+
 cp r18,r19
 brne 1f
 .endr
 clr r24
 ret
1:
 ldi r24,1
 ret
.size PO_NativeRowMemo_ConfigChanged,.-PO_NativeRowMemo_ConfigChanged

.section .text.PO_NativeRowMemo_MarkOAM,"ax",@progbits
.global PO_NativeRowMemo_MarkOAM
.hidden PO_NativeRowMemo_MarkOAM
.type PO_NativeRowMemo_MarkOAM,@function
PO_NativeRowMemo_MarkOAM:
 cpi r20,8
 breq .Lmemo_oam_enter
 cpi r20,16
 breq .Lmemo_oam_enter
 movw r26,r18
 ldi r24,255
 ldi r25,18
1:
 st X+,r24
 dec r25
 brne 1b
 ret
.Lmemo_oam_enter:
 .irp reg,2,3,4,5,6,7,8,9
 push r\reg
 .endr
 movw r2,r24
 movw r4,r22
 movw r6,r18
 mov r8,r20
 ldi r24,64
 mov r9,r24
.Lmemo_oam_slot:
 movw r26,r2
 movw r30,r4
 clr r0
 .rept 4
 ld r18,X+
 ld r19,Z+
 eor r18,r19
 or r0,r18
 .endr
 movw r2,r26
 movw r4,r30
 tst r0
 breq .Lmemo_oam_next
 movw r30,r2
 sbiw r30,4
 ld r20,Z
 mov r18,r8
 movw r24,r6
 rcall .Lmemo_span
 movw r30,r4
 sbiw r30,4
 ld r20,Z
 mov r18,r8
 movw r24,r6
 rcall .Lmemo_span
.Lmemo_oam_next:
 dec r9
 brne .Lmemo_oam_slot
 .irp reg,9,8,7,6,5,4,3,2
 pop r\reg
 .endr
 ret
.size PO_NativeRowMemo_MarkOAM,.-PO_NativeRowMemo_MarkOAM

/* SpriteY20,height18,mask24. Clamp [Y+1,Y+1+height) to [80,224).
 * At most three bytes for valid heights. Clobbers caller-saved regs only. */
.Lmemo_span:
 cpi r20,223
 brsh .Lmemo_span_return
 inc r20
 mov r22,r20
 add r22,r18
 cpi r22,81
 brlo .Lmemo_span_return
 cpi r20,80
 brsh 1f
 ldi r20,80
1:
 cpi r22,225
 brlo 1f
 ldi r22,224
1:
 subi r20,80
 subi r22,80
 mov r19,r20
 andi r19,7
 mov r21,r22
 andi r21,7
 .rept 3
 lsr r20
 lsr r22
 .endr
 ldi r30,lo8(.Lmemo_masks)
 ldi r31,hi8(.Lmemo_masks)
 add r30,r19
 adc r31,r1
 lpm r18,Z
 com r18
 ldi r30,lo8(.Lmemo_masks)
 ldi r31,hi8(.Lmemo_masks)
 add r30,r21
 adc r31,r1
 lpm r23,Z
 movw r26,r24
 add r26,r20
 adc r27,r1
 sub r22,r20
 brne .Lmemo_span_many
 and r18,r23
 ld r0,X
 or r0,r18
 st X,r0
 ret
.Lmemo_span_many:
 ld r0,X
 or r0,r18
 st X+,r0
 dec r22
 breq .Lmemo_span_last
 ldi r18,255
1:
 st X+,r18
 dec r22
 brne 1b
.Lmemo_span_last:
 tst r21
 breq .Lmemo_span_return
 ld r0,X
 or r0,r23
 st X,r0
.Lmemo_span_return:
 ret

.section .text.PO_NativeRowMemo_MarkShadow,"ax",@progbits
.global PO_NativeRowMemo_MarkShadow
.hidden PO_NativeRowMemo_MarkShadow
.type PO_NativeRowMemo_MarkShadow,@function
PO_NativeRowMemo_MarkShadow:
 .irp reg,2,3,4,5,6,7,8,9
 push r\reg
 .endr
 movw r2,r24
 movw r4,r22
 movw r6,r20
 ldi r24,1
 mov r8,r24
 ldi r24,16
 mov r9,r24
.Lmemo_mac_groups:
 ldi r18,5
 rcall .Lmemo_group
 tst r24
 breq 1f
 rcall .Lmemo_mark_index
1:
 inc r8
 dec r9
 brne .Lmemo_mac_groups
 /* index80..84 are the five middle victory-foot tiles, mask17. */
 ldi r18,5
 rcall .Lmemo_group
 tst r24
 breq 1f
 rcall .Lmemo_mark_index
1:
 movw r26,r2
 adiw r26,10
 movw r2,r26
 movw r26,r4
 adiw r26,10
 movw r4,r26
 ldi r24,7
 mov r8,r24
 ldi r24,6
 mov r9,r24
.Lmemo_ref_groups:
 ldi r18,17
 rcall .Lmemo_group
 tst r24
 breq 1f
 rcall .Lmemo_mark_index
1:
 inc r8
 dec r9
 brne .Lmemo_ref_groups
 /* Three fixed foot edges, three mutable attributes, bottom referee. */
 ldi r24,17
 mov r8,r24
 ldi r18,3
 rcall .Lmemo_group
 tst r24
 breq 1f
 rcall .Lmemo_mark_index
1:
 ldi r18,3
 rcall .Lmemo_group
 tst r24
 breq 1f
 ldi r24,7
 mov r8,r24
 rcall .Lmemo_mark_index
 inc r8
 rcall .Lmemo_mark_index
 inc r8
 rcall .Lmemo_mark_index
1:
 ldi r24,14
 mov r8,r24
 ldi r18,8
 rcall .Lmemo_group
 tst r24
 breq 1f
 rcall .Lmemo_mark_index
1:
 .irp reg,9,8,7,6,5,4,3,2
 pop r\reg
 .endr
 ret
.size PO_NativeRowMemo_MarkShadow,.-PO_NativeRowMemo_MarkShadow
.Lmemo_group:
 movw r26,r2
 movw r30,r4
 clr r21
1:
 ld r19,X+
 ld r20,Z+
 eor r19,r20
 or r21,r19
 dec r18
 brne 1b
 movw r2,r26
 movw r4,r30
 mov r24,r21
 ret
.Lmemo_mark_index:
 movw r30,r6
 add r30,r8
 adc r31,r1
 ldi r24,255
 st Z,r24
 ret

.section .text.PO_NativeRowMemo_MarkView,"ax",@progbits
.global PO_NativeRowMemo_MarkView
.hidden PO_NativeRowMemo_MarkView
.type PO_NativeRowMemo_MarkView,@function
PO_NativeRowMemo_MarkView:
 .irp reg,2,3,4,5,6,7,8,9,10,11
 push r\reg
 .endr
 mov r2,r22
 mov r3,r16
 mov r4,r20
 mov r5,r14
 mov r6,r24
 clr r7
 mov r8,r18
 clr r9
 movw r10,r12
 ldi r22,2
 add r6,r22
 adc r7,r1
 add r8,r22
 adc r9,r1
 ldi r18,80
 clr r19
 ldi r20,1
.Lmemo_view_row:
 mov r22,r4
 cp r18,r6
 cpc r1,r7
 brlo .Lmemo_old_top
 brne .Lmemo_old_done
 mov r22,r2
 andi r22,248
 mov r23,r4
 andi r23,7
 or r22,r23
 rjmp .Lmemo_old_done
.Lmemo_old_top:
 mov r22,r2
.Lmemo_old_done:
 mov r24,r5
 cp r18,r8
 cpc r1,r9
 brlo .Lmemo_new_top
 brne .Lmemo_new_done
 mov r24,r3
 andi r24,248
 mov r23,r5
 andi r23,7
 or r24,r23
 rjmp .Lmemo_new_done
.Lmemo_new_top:
 mov r24,r3
.Lmemo_new_done:
 cp r22,r24
 breq 1f
 movw r30,r10
 add r30,r19
 adc r31,r1
 ld r0,Z
 or r0,r20
 st Z,r0
1:
 lsl r20
 brne 1f
 ldi r20,1
 inc r19
1:
 inc r18
 cpi r18,224
 brne .Lmemo_view_row
 .irp reg,11,10,9,8,7,6,5,4,3,2
 pop r\reg
 .endr
 ret
.size PO_NativeRowMemo_MarkView,.-PO_NativeRowMemo_MarkView

.section .text.PO_NativeRowMemo_MarkLatch,"ax",@progbits
.global PO_NativeRowMemo_MarkLatch
.hidden PO_NativeRowMemo_MarkLatch
.type PO_NativeRowMemo_MarkLatch,@function
PO_NativeRowMemo_MarkLatch:
 movw r30,r22
 ldi r18,18
1:
 movw r26,r24
 ld r19,X+
 movw r24,r26
 ld r0,Z+
 eor r19,r0
 movw r26,r20
 ld r0,X
 or r0,r19
 st X+,r0
 movw r20,r26
 dec r18
 brne 1b
 ret
.size PO_NativeRowMemo_MarkLatch,.-PO_NativeRowMemo_MarkLatch

.section .progmem.data.PO_RowMemoMasks,"a",@progbits
.Lmemo_masks:
 .byte 0,1,3,7,15,31,63,127
