/* OR old/new coverage of changed OAM entries into the144-row bitmap.
 * ABI: old24,new22,count20,height18,bitmap16. Inputs must be stable/disjoint
 * from the18-byte bitmap. Preserve all saved registers; only Y is saved.
 * No static SRAM or per-sprite local buffer. Every index is bounded.
 */
.macro COVERAGE y,x
 cpi \x,9
 brlo .Lmark_done\@
 cpi \x,240
 brsh .Lmark_done\@
 mov r18,\y
 inc r18
 breq .Lmark_done\@
 cpi r18,224
 brsh .Lmark_done\@
 mov r20,r18
 add r20,r19
 cpi r20,81
 brlo .Lmark_done\@
 cpi r20,225
 brlo 1f
 ldi r20,224
1:
 cpi r18,80
 brsh 1f
 ldi r18,80
1:
 subi r18,80
 subi r20,80
 mov r24,r18
 lsr r24
 lsr r24
 lsr r24
 movw r30,r16
 add r30,r24
 adc r31,r1
 mov r24,r18
 andi r24,7
 ldi r22,1
 tst r24
 breq .Lmark_bits\@
.Lmark_shift\@:
 lsl r22
 dec r24
 brne .Lmark_shift\@
.Lmark_bits\@:
 ld r0,Z
 or r0,r22
 st Z,r0
 inc r18
 cp r18,r20
 breq .Lmark_done\@
 lsl r22
 brne .Lmark_bits\@
 ldi r22,1
 adiw r30,1
 rjmp .Lmark_bits\@
.Lmark_done\@:
.endm
.section .text.PO_NativeForegroundDelta_Mark,"ax",@progbits
.global PO_NativeForegroundDelta_Mark
.type PO_NativeForegroundDelta_Mark,@function
PO_NativeForegroundDelta_Mark:
 mov r0,r24
 or r0,r25
 brne 9f
 rjmp .Lmark_bad
9:
 mov r0,r22
 or r0,r23
 brne 9f
 rjmp .Lmark_bad
9:
 mov r0,r16
 or r0,r17
 brne 9f
 rjmp .Lmark_bad
9:
 tst r20
 brne 9f
 rjmp .Lmark_bad
9:
 cpi r20,62
 brlo 9f
 rjmp .Lmark_bad
9:
 cpi r18,8
 breq 1f
 cpi r18,16
 breq 9f
 rjmp .Lmark_bad
9:
1:
 push r28
 push r29
 movw r28,r24
 movw r26,r22
 mov r21,r20
 mov r19,r18
.Lmark_sprite:
 ld r22,Y+
 ld r23,X+
 mov r18,r22
 eor r18,r23
 ld r24,Y+
 ld r25,X+
 eor r24,r25
 or r18,r24
 ld r24,Y+
 ld r25,X+
 eor r24,r25
 or r18,r24
 ld r24,Y+
 ld r25,X+
 mov r0,r24
 eor r0,r25
 or r18,r0
 tst r18
 brne 1f
 rjmp .Lmark_next
1:
 COVERAGE r22,r24
 COVERAGE r23,r25
.Lmark_next:
 dec r21
 breq 1f
 rjmp .Lmark_sprite
1:
 pop r29
 pop r28
 ldi r24,1
 ret
.Lmark_bad:
 clr r24
 ret
.size PO_NativeForegroundDelta_Mark,.-PO_NativeForegroundDelta_Mark

/* Add coverage of entries whose effective pattern bank changed.
 * ABI: OAM12 pointer24,height22,changed low/high bits20,bitmap18.
 * Height8 uses only LOW; height16 chooses by tile bit0. */
.section .text.PO_NativeForegroundDelta_Banks,"ax",@progbits
.global PO_NativeForegroundDelta_Banks
.type PO_NativeForegroundDelta_Banks,@function
PO_NativeForegroundDelta_Banks:
 mov r0,r24
 or r0,r25
 brne 1f
 rjmp .Lbanks_bad
1:
 mov r0,r18
 or r0,r19
 brne 1f
 rjmp .Lbanks_bad
1:
 cpi r20,4
 brlo 1f
 rjmp .Lbanks_bad
1:
 cpi r22,8
 breq 1f
 cpi r22,16
 breq 1f
 rjmp .Lbanks_bad
1:
 push r16
 push r17
 movw r16,r18
 mov r19,r22
 movw r26,r24
 mov r25,r20
 ldi r21,61
.Lbanks_entry:
 ld r23,X+
 ld r20,X+
 adiw r26,1
 ld r24,X+
 cpi r19,8
 breq .Lbanks_low
 sbrs r20,0
 rjmp .Lbanks_low
 sbrs r25,1
 rjmp .Lbanks_next
 rjmp .Lbanks_cover
.Lbanks_low:
 sbrs r25,0
 rjmp .Lbanks_next
.Lbanks_cover:
 COVERAGE r23,r24
.Lbanks_next:
 dec r21
 breq 1f
 rjmp .Lbanks_entry
1:
 pop r17
 pop r16
 ldi r24,1
 ret
.Lbanks_bad:
 clr r24
 ret
.size PO_NativeForegroundDelta_Banks,.-PO_NativeForegroundDelta_Banks

/* Exact popcount of the18-byte row bitmap, no saved registers. */
.section .text.PO_NativeForegroundDelta_Count,"ax",@progbits
.global PO_NativeForegroundDelta_Count
.type PO_NativeForegroundDelta_Count,@function
PO_NativeForegroundDelta_Count:
 movw r30,r24
 clr r24
 ldi r18,18
.Lcount_byte:
 ld r19,Z+
 .rept 8
 lsr r19
 adc r24,r1
 .endr
 dec r18
 brne .Lcount_byte
 ret
.size PO_NativeForegroundDelta_Count,.-PO_NativeForegroundDelta_Count
