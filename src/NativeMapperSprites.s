/* Original first-eight sprite transfers, including empty 8x16 FE fetches.
 * OAM24,Y22,height20,latches18 -> byte24. Leaf; no saved regs/static RAM.
 * Select instead of PunchOutNativeMapper.c. The reference has a test name.
 */
.section .text.PO_NativeMapper_Sprites,"ax",@progbits
.global PO_NativeMapper_Sprites
.type PO_NativeMapper_Sprites,@function
PO_NativeMapper_Sprites:
 mov r0,r24
 or r0,r25
 brne 1f
 rjmp .Lsprites_bad
1:
 tst r22
 brne 1f
 rjmp .Lsprites_bad
1:
 cpi r22,241
 brlo 1f
 rjmp .Lsprites_bad
1:
 cpi r20,8
 breq 1f
 cpi r20,16
 breq 1f
 rjmp .Lsprites_bad
1:
 cpi r18,4
 brlo 1f
 rjmp .Lsprites_bad
1:
 movw r26,r24
 clr r19
 ldi r21,64
.Lsprites_loop:
 ld r23,X+
 cp r23,r22
 brsh .Lsprites_skip
 mov r24,r22
 sub r24,r23
 dec r24
 cp r24,r20
 brsh .Lsprites_skip
 ld r25,X+
 ld r0,X+
 adiw r26,1
 sbrs r0,7
 rjmp .Lsprites_unflipped
 mov r23,r20
 dec r23
 sub r23,r24
 mov r24,r23
.Lsprites_unflipped:
 cpi r20,16
 brne .Lsprites_low
 mov r23,r25
 andi r23,1
 andi r25,254
 sbrc r24,3
 ori r25,1
 tst r23
 breq .Lsprites_low
 cpi r25,253
 brne 1f
 andi r18,1
 rjmp .Lsprites_count
1:
 cpi r25,254
 brne .Lsprites_count
 ori r18,2
 rjmp .Lsprites_count
.Lsprites_low:
 andi r24,7
 brne .Lsprites_count
 cpi r25,253
 brne 1f
 andi r18,2
 rjmp .Lsprites_count
1:
 cpi r25,254
 brne .Lsprites_count
 ori r18,1
.Lsprites_count:
 inc r19
 cpi r19,8
 breq .Lsprites_return
 rjmp .Lsprites_next
.Lsprites_skip:
 adiw r26,3
.Lsprites_next:
 dec r21
 brne .Lsprites_loop
 cpi r20,16
 brne .Lsprites_return
 ori r18,2
.Lsprites_return:
 mov r24,r18
 ret
.Lsprites_bad:
 ldi r24,255
 ret
.size PO_NativeMapper_Sprites,.-PO_NativeMapper_Sprites
