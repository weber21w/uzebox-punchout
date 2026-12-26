/* Pure owner/cohort check, Pair42 ABI. No saved registers or static SRAM. */
.section .text.PO_NativeSourcePair_IsCurrent,"ax",@progbits
.global PO_NativeSourcePair_IsCurrent
.type PO_NativeSourcePair_IsCurrent,@function
PO_NativeSourcePair_IsCurrent:
 movw r30,r24
 or r24,r25
 breq .Lpair_not_current
 ldd r18,Z+40
 cpi r18,2
 brsh .Lpair_not_current
 ldd r19,Z+41
 mov r20,r18
 ldi r21,1
 eor r20,r21
 cp r19,r20
 brne .Lpair_not_current
 lds r19,po_native_source_front
 cp r18,r19
 brne .Lpair_not_current
 ldi r24,1
 ret
.Lpair_not_current:
 clr r24
 ret
.size PO_NativeSourcePair_IsCurrent,.-PO_NativeSourcePair_IsCurrent
