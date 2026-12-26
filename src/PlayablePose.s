/* Decode the three opponent SPI descriptor planes without touching Mac's
 * executable fields. ABI: height=r24 (1..151), captured po_epoch=r22.
 * Return r24=1 on success, 0 if video interrupted scratch preparation.
 * Tokens must be the validated asset format: literal 1..127, or an
 * overlapping back-reference of (token&127)+3 rows at byte distance*6.
 */
.section .text.PO_DecodePose,"ax",@progbits
.global PO_DecodePose
.type PO_DecodePose,@function
PO_DecodePose:
 push r28
 push r29
 ldi r26,lo8(po_lines)
 ldi r27,hi8(po_lines)
 clr r23
.Lplane:
 rcall .Lplane_start
.Ltoken:
 ld r20,X+
 sbrs r20,7
 rjmp .Lliteral
 andi r20,127
 subi r20,-3
 ld r25,X+
 ldi r21,6
 mul r25,r21
 movw r28,r30
 sub r28,r0
 sbc r29,r1
 clr r1
 /* Read token headers before checking epoch: an IRQ can clear po_lines. */
 lds r21,po_epoch
 cp r21,r22
 brne .Linterrupted
.Lmatch_copy:
 ld r0,Y
 st Z,r0
 adiw r28,6
 adiw r30,6
 dec r19
 dec r20
 brne .Lmatch_copy
 rjmp .Ltoken_done
.Lliteral:
 lds r21,po_epoch
 cp r21,r22
 brne .Linterrupted
.Lliteral_copy:
 ld r0,X+
 st Z,r0
 adiw r30,6
 dec r19
 dec r20
 brne .Lliteral_copy
.Ltoken_done:
 tst r19
 brne .Ltoken
 rcall .Lplane_start
 clr r25
.Ldelta:
 ld r0,Z
 add r25,r0
 st Z,r25
 adiw r30,6
 dec r19
 brne .Ldelta
 inc r23
 cpi r23,3
 brlo .Lplane
 lds r21,po_epoch
 cp r21,r22
 brne .Linterrupted
 ldi r24,1
 rjmp .Ldone
.Linterrupted:
 clr r24
.Ldone:
 pop r29
 pop r28
 ret
.Lplane_start:
 ldi r30,lo8(po_commands)
 ldi r31,hi8(po_commands)
 add r30,r23
 adc r31,r1
 mov r19,r24
 ret
.size PO_DecodePose,.-PO_DecodePose
