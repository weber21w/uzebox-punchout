/* Convert 21 triplets plus the caller's last native index to 32 packed bytes.
 * ABI: src=r25:r24, dst=r23:r22, LUT=r21:r20, last index=r18 (0..15).
 * LUT[0..255] holds the first two native nibbles for each triplet code;
 * LUT[256..383] holds third indices, even code low / odd code high.
 * Scratch is foreground-only and must be retried if the video epoch changes.
 */
.macro TRIPLET_NATIVE code,pair,third
 movw r30,r20
 add r30,\code
 adc r31,r1
 ld \pair,Z
 mov r30,\code
 lsr r30
 clr r31
 add r30,r20
 adc r31,r21
 inc r31
 ld \third,Z
 sbrc \code,0
 swap \third
 andi \third,15
.endm

.section .text.PO_TripletCrowdRow,"ax",@progbits
.global PO_TripletCrowdRow
.type PO_TripletCrowdRow,@function
PO_TripletCrowdRow:
 push r16
 push r17
 push r28
 push r29
 movw r26,r24
 movw r28,r22
 mov r17,r18
 ldi r16,10
.Ltriplet_pair:
 ld r18,X+
 ld r19,X+
 TRIPLET_NATIVE r18,r22,r23
 TRIPLET_NATIVE r19,r24,r25
 st Y+,r22
 swap r23
 mov r22,r24
 swap r22
 andi r22,15
 or r23,r22
 st Y+,r23
 swap r24
 andi r24,240
 or r24,r25
 st Y+,r24
 dec r16
 brne .Ltriplet_pair
 ld r18,X+
 TRIPLET_NATIVE r18,r22,r23
 st Y+,r22
 swap r23
 or r23,r17
 st Y+,r23
 pop r29
 pop r28
 pop r17
 pop r16
 ret
.size PO_TripletCrowdRow,.-PO_TripletCrowdRow
