/* Clip and publish opponent SPI scanline descriptors in place.
 * ABI: signed top=r25:r24, height=r22, signed X offset=r20,
 * dummy SPI address=r19:r16. Writes only fields 0..2; Mac fields 3..5
 * remain executable throughout. Height is the validated asset size 1..151.
 * Y is preserved and r16/r17 are read-only; no interrupt masking is needed.
 */
.section .text.PO_PublishOpponent,"ax",@progbits
.global PO_PublishOpponent
.type PO_PublishOpponent,@function
PO_PublishOpponent:
 push r28
 push r29
 /* Row 80 is the pipeline seed. Slot 151 was the unused row-232 fetch. */
 ldi r26,80
 clr r27
 sub r26,r24
 sbc r27,r25
 cp r26,r22
 cpc r27,r1
 brsh .Lbridge_blank
 ldi r23,6
 mul r26,r23
 ldi ZL,lo8(po_commands)
 ldi ZH,hi8(po_commands)
 add ZL,r0
 adc ZH,r1
 clr r1
 ld r19,Z+
 ld r21,Z+
 ld r23,Z
 mov r30,r23
 andi r30,128
 andi r23,127
 add r23,r20
 or r23,r30
 rjmp .Lbridge_store
.Lbridge_blank:
 mov r19,r16
 mov r21,r17
 ldi r23,64
 bst r18,0
 bld r23,7
.Lbridge_store:
 sts po_commands+151*6,r19
 sts po_commands+151*6+1,r21
 sts po_commands+151*6+2,r23
 cpi r24,81
 cpc r25,r1
 brge .Lpublish_setup
 /* Moving a clipped source upward first keeps backwards publication safe:
  * each source row must be at or below its final destination row. */
 ldi r26,81
 clr r27
 sub r26,r24
 sbc r27,r25
 cp r26,r22
 cpc r27,r1
 brcc .Lpublish_hidden
 sub r22,r26
 ldi r21,6
 mul r26,r21
 ldi r28,lo8(po_commands)
 ldi r29,hi8(po_commands)
 add r28,r0
 adc r29,r1
 clr r1
 ldi r30,lo8(po_commands)
 ldi r31,hi8(po_commands)
 mov r21,r22
.Lclip_rows:
 ld r0,Y+
 st Z+,r0
 ld r0,Y+
 st Z+,r0
 ld r0,Y+
 st Z+,r0
 adiw r28,3
 adiw r30,3
 dec r21
 brne .Lclip_rows
 rjmp .Lpublish_clipped
.Lpublish_hidden:
 clr r22
.Lpublish_clipped:
 ldi r24,81
 clr r25
.Lpublish_setup:
 /* Cache the blank row's packed X/bank byte. */
 bst r18,0
 ldi r18,64
 bld r18,7
 /* sy = 231 - top; Y = command base + sy*6 (modulo 16 bits).
  * Out-of-range sy values never dereference this pointer. */
 ldi r26,231
 clr r27
 sub r26,r24
 sbc r27,r25
 movw r24,r26
 ldi r21,6
 mul r24,r21
 movw r28,r0
 mul r25,r21
 add r29,r0
 clr r1
 ldi r26,lo8(po_commands)
 ldi r27,hi8(po_commands)
 add r28,r26
 adc r29,r27
 ldi r30,lo8(po_commands+150*6)
 ldi r31,hi8(po_commands+150*6)
 ldi r23,151
.Lpublish_row:
 tst r25
 brne .Lpublish_blank
 cp r24,r22
 brcc .Lpublish_blank
 ld r26,Y
 ldd r27,Y+1
 ldd r21,Y+2
 mov r19,r21
 andi r19,128
 andi r21,127
 add r21,r20
 or r21,r19
 st Z,r26
 std Z+1,r27
 std Z+2,r21
 rjmp .Lpublish_next
.Lpublish_blank:
 st Z,r16
 std Z+1,r17
 std Z+2,r18
.Lpublish_next:
 sbiw r24,1
 sbiw r28,6
 sbiw r30,6
 dec r23
 brne .Lpublish_row
 pop r29
 pop r28
 ret
.size PO_PublishOpponent,.-PO_PublishOpponent
