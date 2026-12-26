/* Selected native providers expose these three volatile bytes directly.
 * Exact C contracts: NativeImmutableCommands.c / NativeImmutableBatchPatch.c.
 * No phase/error/null checks are added to Admitted or Window. Their checked
 * callers own the disjoint arguments. Every failure store is retained.
 * No stack, SPI, allocation, saved registers or interrupt mask changes.
 */
.macro native_admission bad
 lds r18,po_native_prepare_open
 tst r18
 breq \bad
 ldd r18,Z+41
 lds r19,po_epoch
 cp r18,r19
 brne \bad
 ldd r18,Z+23
 cpi r18,2
 brsh \bad
 ldd r19,Z+24
 mov r20,r18
 ldi r21,1
 eor r20,r21
 cp r19,r20
 brne \bad
 lds r20,po_native_source_front
 cp r18,r20
 brne \bad
 ldd r20,Z+8
 ldd r21,Z+9
 tst r19
 breq .Ladmission_front_\@
 ldd r18,Z+6
 ldd r19,Z+7
 rjmp .Ladmission_compare_\@
.Ladmission_front_\@:
 ldd r18,Z+4
 ldd r19,Z+5
.Ladmission_compare_\@:
 cp r20,r18
 cpc r21,r19
 brne \bad
.endm

.section .text.PO_NativeImmutableCommands_Admitted,"ax",@progbits
.global PO_NativeImmutableCommands_Admitted
.type PO_NativeImmutableCommands_Admitted,@function
PO_NativeImmutableCommands_Admitted:
 movw r30,r24
 native_admission .Ladmission_bad
 ldi r24,1
 ret
.Ladmission_bad:
 ldi r18,3
 std Z+42,r18
 std Z+43,r1
 clr r24
 ret
.size PO_NativeImmutableCommands_Admitted,.-PO_NativeImmutableCommands_Admitted

.section .text.PO_NativeImmutableBatchPatch_Fail,"ax",@progbits
.global PO_NativeImmutableBatchPatch_Fail
.type PO_NativeImmutableBatchPatch_Fail,@function
PO_NativeImmutableBatchPatch_Fail:
 movw r30,r22
 std Z+42,r20
 movw r26,r24
 adiw r26,10
 st X+,r20
 std Z+43,r1
 st X,r1
 clr r24
 ret
.size PO_NativeImmutableBatchPatch_Fail,.-PO_NativeImmutableBatchPatch_Fail

.section .text.PO_NativeImmutableBatchPatch_Window,"ax",@progbits
.global PO_NativeImmutableBatchPatch_Window
.type PO_NativeImmutableBatchPatch_Window,@function
PO_NativeImmutableBatchPatch_Window:
 movw r30,r24
 ldd r18,Z+9
 movw r30,r22
 ldd r19,Z+41
 cp r19,r18
 brne .Lwindow_bad
 movw r30,r24
 ldd r18,Z+12
 movw r30,r22
 ldd r19,Z+23
 cp r19,r18
 brne .Lwindow_bad
 movw r30,r24
 ldd r18,Z+13
 movw r30,r22
 ldd r19,Z+24
 cp r19,r18
 breq .Lwindow_admit
.Lwindow_bad:
 ldi r20,3
 rjmp PO_NativeImmutableBatchPatch_Fail
.Lwindow_admit:
 native_admission .Lwindow_admit_bad
 ldi r24,1
 ret
.Lwindow_admit_bad:
 /* C first fails Admitted(c), then Fail(s,c,3). Keep both stores. */
 ldi r18,3
 std Z+42,r18
 std Z+43,r1
 rjmp .Lwindow_bad
.size PO_NativeImmutableBatchPatch_Window,.-PO_NativeImmutableBatchPatch_Window
