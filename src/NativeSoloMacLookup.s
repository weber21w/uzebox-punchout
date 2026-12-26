/* glyph24,fine22,result20. Immutable flash; no saved regs/static SRAM/SPI. */
.section .text.PO_NativeSoloMac_Select,"ax",@progbits
.global PO_NativeSoloMac_Select
.type PO_NativeSoloMac_Select,@function
PO_NativeSoloMac_Select:
 tst r25
 brne .Lsolo_bad
 tst r24
 breq .Lsolo_bad
 cpi r24,lo8(po_native_solo_classes+1)
 brsh .Lsolo_bad
 cpi r22,8
 brsh .Lsolo_bad
 mov r0,r20
 or r0,r21
 breq .Lsolo_bad
 movw r26,r20
 lsl r24
 rol r25
 ldi r30,lo8(po_native_solo_roots)
 ldi r31,hi8(po_native_solo_roots)
 add r30,r24
 adc r31,r25
 lpm r18,Z+
 lpm r19,Z
 mov r0,r18
 or r0,r19
 breq .Lsolo_bad
 movw r30,r18
 lpm r18,Z+
 mov r24,r22
 lsl r24
 add r24,r22
 add r30,r24
 adc r31,r1
 lpm r19,Z+
 lpm r23,Z+
 lpm r0,Z
 st X+,r19
 st X+,r23
 st X+,r0
 st X+,r18
 ldi r24,0
 sbrc r23,6
 ldi r24,1
 st X,r24
 ldi r24,1
 ret
.Lsolo_bad:
 clr r24
 ret
.size PO_NativeSoloMac_Select,.-PO_NativeSoloMac_Select

.section .text.PO_NativeSoloMac_BridgePC,"ax",@progbits
.global PO_NativeSoloMac_BridgePC
.type PO_NativeSoloMac_BridgePC,@function
PO_NativeSoloMac_BridgePC:
 ldi r24,lo8(pm(PO_NativeSoloMac_Entry))
 ldi r25,hi8(pm(PO_NativeSoloMac_Entry))
 ret
.size PO_NativeSoloMac_BridgePC,.-PO_NativeSoloMac_BridgePC

/* Both drawing coordinates are equal. Y already addresses the new B row,
 * so no coordinate/reset instructions or Y save/restore are required here.
 */
.section .native_solo_bridge,"ax",@progbits
.global PO_NativeSoloMac_Entry
.type PO_NativeSoloMac_Entry,@function
PO_NativeSoloMac_Entry:
 movw r30,r24
 ijmp
.size PO_NativeSoloMac_Entry,.-PO_NativeSoloMac_Entry
