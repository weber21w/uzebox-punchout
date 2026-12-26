/* match24/y22/viewport20/incomingbank18 -> calibrated A word PC24.
 * Edge tables are immutable LPM data; no SPI, saved regs or static SRAM.
 */
.section .text.PO_NativeFightEdge_Select,"ax",@progbits
.global PO_NativeFightEdge_Select
.type PO_NativeFightEdge_Select,@function
PO_NativeFightEdge_Select:
 cpi r24,14
 brsh .Ledge_invalid
 cpi r22,80
 brlo .Ledge_invalid
 cpi r22,88
 brsh .Ledge_invalid
 cpi r18,4
 brsh .Ledge_invalid
 cpi r20,160
 brlo .Ledge_blank
 cpi r20,184
 brsh .Ledge_blank
 ldi r30,lo8(po_native_edge_contrast)
 ldi r31,hi8(po_native_edge_contrast)
 add r30,r24
 adc r31,r1
 lpm r19,Z
 subi r22,80
 clr r25
 cpi r20,176
 brsh .Ledge_right
 subi r20,160
 swap r19
 mov r24,r19
 add r24,r20
 lsl r24
 lsl r24
 lsl r24
 or r24,r22
 rjmp .Ledge_index
.Ledge_right:
 subi r20,176
 lsl r19
 lsl r19
 or r19,r18
 mov r24,r19
 lsl r24
 lsl r24
 lsl r24
 or r24,r20
 lsl r24
 rol r25
 lsl r24
 rol r25
 lsl r24
 rol r25
 or r24,r22
 inc r25
.Ledge_index:
 lsl r24
 rol r25
 ldi r30,lo8(po_native_edge_roots)
 ldi r31,hi8(po_native_edge_roots)
 add r30,r24
 adc r31,r25
 lpm r24,Z+
 lpm r25,Z
 ret
.Ledge_blank:
 ldi r24,lo8(pm(po_native_edge_blank))
 ldi r25,hi8(pm(po_native_edge_blank))
 ret
.Ledge_invalid:
 clr r24
 clr r25
 ret
.size PO_NativeFightEdge_Select,.-PO_NativeFightEdge_Select
