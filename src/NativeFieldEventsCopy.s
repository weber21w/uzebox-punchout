/* Private paired0xE0 mapper consumer: source24/work22 -> bool24.
 * A successful Begin has just computed events in dead scratch120..137.
 * Validate cache version/height/OAM/epoch/window before copying to0..17.
 * The caller owns immutable OAM and checks final admission/publication.
 */
.section .text.PO_NativeFieldEvents_Copy,"ax",@progbits
.global PO_NativeFieldEvents_Copy
.hidden PO_NativeFieldEvents_Copy
.type PO_NativeFieldEvents_Copy,@function
.macro fec_need condition
 \condition 1f
 rjmp .Lfec_bad
1:
.endm
PO_NativeFieldEvents_Copy:
 mov r0,r24
 or r0,r25
 fec_need brne
 mov r0,r22
 or r0,r23
 fec_need brne
 movw r26,r22
 subi r26,lo8(-432)
 sbci r27,hi8(-432)
 fec_need brcs
 movw r30,r24
 ld r18,Z+
 ld r19,Z+
 mov r0,r18
 or r0,r19
 fec_need brne
 adiw r30,1
 ld r20,Z
 cpi r20,8
 breq 1f
 cpi r20,16
 fec_need breq
1:
 ori r20,224
 movw r30,r22
 subi r30,lo8(-428)
 sbci r31,hi8(-428)
 ld r21,Z+
 cp r21,r20
 fec_need breq
 ld r21,Z+
 lds r0,po_epoch
 cp r21,r0
 fec_need breq
 ld r21,Z+
 cp r21,r18
 fec_need breq
 ld r21,Z
 cp r21,r19
 fec_need breq
 lds r0,po_native_prepare_open
 tst r0
 fec_need brne
 movw r26,r22
 movw r30,r22
 subi r30,lo8(-120)
 sbci r31,hi8(-120)
 ldi r20,18
.Lfec_copy:
 ld r18,Z+
 st X+,r18
 dec r20
 brne .Lfec_copy
 ldi r24,1
 ret
.Lfec_bad:
 clr r24
 ret
.size PO_NativeFieldEvents_Copy,.-PO_NativeFieldEvents_Copy
