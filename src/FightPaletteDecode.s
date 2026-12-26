/* Lossless two-index palette copy. dst=r25:r24, flash input=r23:r22,
 * even output count=r20. The codebook is aligned to 16 bytes, so either
 * nibble can be added to its low address without carrying into the page.
 * Preserve Y and all AVR callee-saved registers; r1 stays zero. */
.section .text.copy_fight_colors,"ax",@progbits
.global copy_fight_colors
.type copy_fight_colors,@function
copy_fight_colors:
 tst r20
 breq .Lpalette_done
 push r28
 push r29
 movw r26,r24
 movw r28,r22
 ldi r22,lo8(fight_color_values)
 ldi r23,hi8(fight_color_values)
.Lpalette_pair:
 movw r30,r28
 lpm r18,Z
 adiw r28,1
 mov r19,r18
 swap r19
 andi r19,15
 movw r30,r22
 add r30,r19
 lpm r19,Z
 st X+,r19
 andi r18,15
 movw r30,r22
 add r30,r18
 lpm r19,Z
 st X+,r19
 subi r20,2
 brne .Lpalette_pair
 pop r29
 pop r28
.Lpalette_done:
 ret
.size copy_fight_colors,.-copy_fight_colors
