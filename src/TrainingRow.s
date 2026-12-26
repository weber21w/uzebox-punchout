/* State offsets match the scene stream's 32-byte VM workspace record.
 * All long-lived state/buffers survive
 * the video IRQ. The disposable perfect lookup is retried on epoch changes. */
.section .text.scene_read,"ax",@progbits
.global scene_read
.type scene_read,@function
scene_read:
 mov r25,r18
 or r25,r19
 breq 1f
 rjmp CrowdRead
1: ret
.size scene_read,.-scene_read

.section .text.TrainingRow,"ax",@progbits
.global TrainingRow
.type TrainingRow,@function
.macro TR_ADDRESS offset
 ldd r22,Y+\offset
 ldd r23,Y+(\offset+1)
.endm
.macro TR_DEST offset
 ldi r20,lo8(po_storage+\offset)
 ldi r21,hi8(po_storage+\offset)
.endm
.macro TR_READ offset,count
 TR_DEST \offset
 ldi r18,\count
 rcall .Ltr_read
.endm
TrainingRow:
 push r28
 push r29
 movw r28,r24
 TR_ADDRESS 6
 movw r24,r22
 adiw r24,2
 std Y+6,r24
 std Y+7,r25
 /* SPI helpers and the two crowd kernels leave T unchanged. The IRQ saves
  * and restores SREG, so the reuse flag survives every call below. */
 ldd r24,Y+29
 bst r24,0
 lsr r24
 std Y+29,r24
 brtc .Ltr_active
 ldd r24,Y+18
 cpi r24,78
 brlo 1f
 TR_ADDRESS 8
 movw r24,r22
 adiw r24,4
 std Y+8,r24
 std Y+9,r25
1:
 rjmp .Ltr_finished
.Ltr_active:
 TR_READ 384,2
 lds r22,po_storage+384
 lds r23,po_storage+385
 /* Per-line offsets live in paused VM workspace, indexed even on reused
  * rows. This keeps their cursor independent of skipped SPI transfers. */
 /* Use the complete pointer: compact campaign links can leave no aligned
  * 160-byte span inside the paused VM workspace. */
.global training_shift_full_pointer
training_shift_full_pointer:
 ldd r26,Y+0
 ldd r27,Y+1
 ldd r18,Y+18
 add r26,r18
 adc r27,r1
 ld r18,X
 add r22,r18
 adc r23,r1
 TR_READ 256,80
 ldd r24,Y+18
 cpi r24,78
 brsh 1f
 rjmp .Ltr_finished
1:
 TR_ADDRESS 8
 movw r24,r22
 adiw r24,4
 std Y+8,r24
 std Y+9,r25
 TR_READ 384,4
 lds r24,po_storage+387
 std Y+21,r24
 tst r24
 brne 1f
 rjmp .Ltr_finished
1:
 lds r25,po_storage+386
 std Y+20,r25
 ldd r24,Y+13
 add r24,r25
 ldi r18,3
 mul r24,r18
 movw r22,r0
 clr r1
 tst r23
 brne 2f
 cpi r22,240
 brlo 3f
2: subi r22,240
3:
 mov r24,r22
 andi r24,1
 std Y+22,r24
 lsr r22
 std Y+24,r22
 ldd r18,Y+21
 ldi r25,3
 mul r18,r25
 mov r18,r0
 clr r1
 mov r25,r18
 inc r25
 lsr r25
 std Y+23,r25
 add r18,r24
 inc r18
 lsr r18
 std Y+25,r18
 lds r22,po_storage+384
 lds r23,po_storage+385
 mov r18,r25
 TR_DEST 128
 rcall .Ltr_read
 TR_ADDRESS 14
 ldd r24,Y+24
 add r22,r24
 adc r23,r1
 ldi r18,120
 sub r18,r24
 ldd r24,Y+25
 cp r18,r24
 brlo 1f
 mov r18,r24
1:
 std Y+26,r18
 TR_DEST 0
 rcall .Ltr_read
 ldd r18,Y+25
 ldd r24,Y+26
 sub r18,r24
 breq .Ltr_blend
 TR_ADDRESS 14
 TR_DEST 0
 add r20,r24
 adc r21,r1
 rcall .Ltr_read
.Ltr_blend:
 ldi r24,lo8(po_storage)
 ldi r25,hi8(po_storage)
 ldi r22,lo8(po_storage+128)
 ldi r23,hi8(po_storage+128)
 ldd r20,Y+23
 ldd r18,Y+22
 rcall CrowdBlend
.Ltr_retry:
 ldd r24,Y+19
 lds r25,po_epoch
 cp r24,r25
 breq .Ltr_encode
 std Y+19,r25
 TR_ADDRESS 10
 ldi r20,lo8(po_lines)
 ldi r21,hi8(po_lines)
 ldi r18,lo8(320)
 ldi r19,hi8(320)
 clr r24
 rcall CrowdRead
 rjmp .Ltr_retry
.Ltr_encode:
 ldi r24,lo8(po_storage+256)
 ldi r25,hi8(po_storage+256)
 ldd r18,Y+20
 add r24,r18
 adc r25,r1
 ldi r22,lo8(po_storage)
 ldi r23,hi8(po_storage)
 ldd r20,Y+21
 ldd r18,Y+22
 rcall CrowdEncode
 ldd r24,Y+19
 lds r25,po_epoch
 cp r24,r25
 brne .Ltr_retry
.Ltr_finished:
 ldd r24,Y+18
 cpi r24,78
 brlo 1f
 ldd r24,Y+14
 ldd r25,Y+15
 subi r24,lo8(-120)
 sbci r25,hi8(-120)
 std Y+14,r24
 std Y+15,r25
1:
 TR_ADDRESS 16
 movw r24,r22
 subi r24,lo8(-80)
 sbci r25,hi8(-80)
 std Y+16,r24
 std Y+17,r25
 brts .Ltr_skip_write
 TR_DEST 256
 ldi r18,80
 ldi r24,1
 rcall CrowdWrite
.Ltr_skip_write:
 ldd r24,Y+18
 inc r24
 std Y+18,r24
 mov r25,r24
 andi r25,7
 brne 1f
 ldd r26,Y+27
 ldd r27,Y+28
 ld r25,X+
 std Y+29,r25
 std Y+27,r26
 std Y+28,r27
1:
 pop r29
 pop r28
 ret
.Ltr_read:
 clr r24
 clr r19
 rjmp CrowdRead
.size TrainingRow,.-TrainingRow
