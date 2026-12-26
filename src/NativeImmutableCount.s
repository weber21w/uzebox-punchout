/* Exact18-byte row-mask popcount. Pointer24 -> count24 (0..144).
 * The immutable256-byte table has a checked256-byte alignment. */
.section .text.PO_NativeImmutableReuse_Count,"ax",@progbits
.global PO_NativeImmutableReuse_Count
.type PO_NativeImmutableReuse_Count,@function
PO_NativeImmutableReuse_Count:
 movw r26,r24
 adiw r26,16
 clr r24
 ldi r25,18
 ldi r31,hi8(po_native_immutable_popcounts)
1:
 ld r30,X+
 lpm r18,Z
 add r24,r18
 dec r25
 brne 1b
 ret
.size PO_NativeImmutableReuse_Count,.-PO_NativeImmutableReuse_Count

.section .progmem.data.po_native_immutable_popcounts,"a",@progbits
.balign 256
.global po_native_immutable_popcounts
.type po_native_immutable_popcounts,@object
po_native_immutable_popcounts:
.set pc_value,0
.rept 256
 .byte ((pc_value>>0)&1)+((pc_value>>1)&1)+((pc_value>>2)&1)+((pc_value>>3)&1)+((pc_value>>4)&1)+((pc_value>>5)&1)+((pc_value>>6)&1)+((pc_value>>7)&1)
 .set pc_value,pc_value+1
.endr
.size po_native_immutable_popcounts,256
