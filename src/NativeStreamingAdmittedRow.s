/* Internal continuation of a validated, exclusively owned immutable field.
 * Same stream24/Y22/row20 ABI as checked Row. Only generated full/partial
 * callbacks may call this entry: Validate + Init must have established all
 * disjoint nonnull arenas, immutable job/stream/index/source links, and the
 * callback must supply a live private row and Y80..223. No public API changes.
 * Field traversal checks epoch/window around the callback. This entry checks
 * frame readiness and group placement, ID/X bounds, then epoch/window/owner
 * after private writes. Late interruption may change PRIVATE row staging;
 * outer traversal/command/final publication checks must reject the field.
 * Group misses enter the unchanged group body after dynamic admission;
 * malformed records use the unchanged fully checked entry.
 * Six saved registers deliberately match its RowReady observation ABI.
 */
.macro sa_need condition,target
 \condition .Lsa_ok_\@
 rjmp \target
.Lsa_ok_\@:
.endm
.section .text.PO_NativeStreamingForeground_RowAdmitted,"ax",@progbits
.global PO_NativeStreamingForeground_RowAdmitted
.hidden PO_NativeStreamingForeground_RowAdmitted
.type PO_NativeStreamingForeground_RowAdmitted,@function
PO_NativeStreamingForeground_RowAdmitted:
 .irp reg,12,13,14,15,16,17
 push r\reg
 .endr
 mov r14,r22
 movw r16,r20
 movw r30,r24
 ldd r26,Z+2
 ldd r27,Z+3
 movw r30,r26
 ldd r18,Z+3
 cpi r18,214
 sa_need breq,.Lsa_checked_arguments
 ld r12,Z
 ldd r13,Z+1
 movw r30,r12
 subi r30,lo8(-331)
 sbci r31,hi8(-331)
 ldd r18,Z+8
 cpi r18,214
 sa_need breq,.Lsa_group
 ldd r18,Z+4
 cp r14,r18
 sa_need brsh,.Lsa_group
 ldd r18,Z+5
 cp r14,r18
 sa_need brlo,.Lsa_group
 /* Original arguments are no longer needed on a successful cached row. */
 ldd r15,Z+6
 ldd r25,Z+7
 ldd r20,Z+9
 mov r21,r14
 andi r21,7
 ldi r30,lo8(.Lsa_bits)
 ldi r31,hi8(.Lsa_bits)
 add r30,r21
 adc r31,r1
 lpm r18,Z
 and r20,r18
 sa_need brne,.Lsa_zero
 mov r18,r21
 lsl r21
 add r21,r18
 movw r30,r12
 subi r30,lo8(-307)
 sbci r31,hi8(-307)
 add r30,r21
 adc r31,r1
 ld r18,Z+
 ld r19,Z+
 ld r20,Z
 movw r30,r12
 subi r30,lo8(-333)
 sbci r31,hi8(-333)
 ld r26,Z+
 ld r27,Z
 movw r30,r26
 ldd r26,Z+4
 ldd r27,Z+5
 movw r30,r26
 ldd r22,Z+12
 ldd r23,Z+13
 cp r18,r22
 cpc r19,r23
 brsh .Lsa_checked_arena
 cpi r20,16
 brlo .Lsa_checked_arena
 cpi r20,144
 brsh .Lsa_checked_arena
 movw r30,r16
 st Z+,r18
 st Z+,r19
 st Z+,r1
 st Z+,r1
 adiw r30,4
 st Z,r20
 lds r24,po_native_prepare_open
 tst r24
 sa_need brne,.Lsa_zero
 lds r24,po_epoch
 cp r24,r15
 sa_need breq,.Lsa_zero
 lds r24,po_native_source_front
 cp r24,r25
 sa_need breq,.Lsa_zero
 ldi r24,1
 jmp PO_NativeStreamingForeground_RowReady
.Lsa_zero:
 clr r24
 jmp PO_NativeStreamingForeground_RowReady
.Lsa_group:
 /* Reuse the checked coordinator's group body with its six-register
  * frame already installed. All pointer identities belong to Validate;
  * mutable window/epoch/owner admission is repeated before group work. */
 ldd r22,Z+2
 ldd r23,Z+3
 ldd r15,Z+6
 lds r24,po_native_prepare_open
 tst r24
 sa_need brne,.Lsa_zero
 lds r24,po_epoch
 cp r24,r15
 sa_need breq,.Lsa_zero
 lds r24,po_native_source_front
 ldd r18,Z+7
 cp r24,r18
 sa_need breq,.Lsa_zero
 jmp PO_NativeStreamingForeground_GroupAdmitted
.Lsa_checked_arena:
 /* Invalid selected records must execute the exact checked fail() path. */
 movw r30,r12
 subi r30,lo8(-333)
 sbci r31,hi8(-333)
 ld r26,Z+
 ld r27,Z
 movw r30,r26
 ld r24,Z
 ldd r25,Z+1
 mov r22,r14
 movw r20,r16
.Lsa_checked_arguments:
 .irp reg,17,16,15,14,13,12
 pop r\reg
 .endr
 jmp PO_NativeStreamingForeground_Row
.size PO_NativeStreamingForeground_RowAdmitted,.-PO_NativeStreamingForeground_RowAdmitted
.section .progmem.data.NativeStreamingAdmittedMasks,"a",@progbits
.Lsa_bits:
 .byte 1,2,4,8,16,32,64,128
