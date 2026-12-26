/* Publish Mac's three descriptor planes. top=r25:r24, height=r22,
 * x=r20, hide rows >=190=r18. Only fields 3..5 are modified.
 * The caller retries after an IRQ because scanout clears po_lines. */
.section .text.PO_PublishMac,"ax",@progbits
.global PO_PublishMac
.type PO_PublishMac,@function
PO_PublishMac:
 push r16
 push r17
 push r28
 push r29
 ldi r30,lo8(po_mac_rows)
 ldi r31,hi8(po_mac_rows)
 lpm r19,Z+
 lpm r21,Z
 ldi r26,232
 clr r27
 sub r26,r24
 sbc r27,r25
 movw r24,r26
 ldi r30,lo8(po_lines)
 ldi r31,hi8(po_lines)
 add r30,r24
 adc r31,r25
 movw r28,r30
 add r28,r22
 adc r29,r1
 ldi r26,lo8(po_commands+151*6+3)
 ldi r27,hi8(po_commands+151*6+3)
 ldi r23,152
.Lmac_publish_row:
 tst r25
 brne .Lmac_publish_blank
 cp r24,r22
 brsh .Lmac_publish_blank
 tst r18
 breq .Lmac_publish_visible
 cpi r23,110
 brsh .Lmac_publish_blank
.Lmac_publish_visible:
 ld r16,Z
 ld r17,Y
 in r0,0x3f
 cli
 st X+,r16
 st X+,r17
 out 0x3f,r0
 add r28,r22
 adc r29,r1
 ld r17,Y
 sub r28,r22
 sbc r29,r1
 add r17,r20
 subi r17,-16
 st X,r17
 rjmp .Lmac_publish_next
.Lmac_publish_blank:
 in r0,0x3f
 cli
 st X+,r19
 st X+,r21
 out 0x3f,r0
 ldi r17,88
 st X,r17
.Lmac_publish_next:
 sbiw r24,1
 sbiw r30,1
 sbiw r28,1
 sbiw r26,8
 dec r23
 brne .Lmac_publish_row
 pop r29
 pop r28
 pop r17
 pop r16
 ret
.size PO_PublishMac,.-PO_PublishMac
