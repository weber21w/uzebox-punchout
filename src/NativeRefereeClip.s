/* C ABI: row25:24,limit22 -> skipped24 (FF invalid). No saved regs.
 * Descending std Y+q instructions are consecutive words. A clipped prefix
 * selects a suffix; its A dispatcher supplies exactly the omitted clocks.
 */
.section .text.PO_NativeReferee_Clip,"ax",@progbits
.global PO_NativeReferee_Clip
.type PO_NativeReferee_Clip,@function
PO_NativeReferee_Clip:
 mov r0,r24
 or r0,r25
 breq .Lclip_bad_early
 cpi r22,65
 brsh .Lclip_bad_early
 movw r26,r24
 movw r30,r24
 ldd r20,Z+4
 tst r20
 brne .Lclip_bad_early
 ldd r20,Z+3
 cpi r20,65
 brsh .Lclip_bad_early
 ld r18,Z
 ldd r19,Z+1
 cpi r18,lo8(pm(po_native_referee_font_start))
 ldi r24,hi8(pm(po_native_referee_font_start))
 cpc r19,r24
 brlo .Lclip_bad_early
 cpi r18,lo8(pm(po_native_referee_font_end))
 ldi r24,hi8(pm(po_native_referee_font_end))
 cpc r19,r24
 brsh .Lclip_bad_early
 cp r22,r20
 brsh .Lclip_unchanged
 movw r30,r18
 lsl r30
 rol r31
 clr r23
 rjmp .Lclip_loop
.Lclip_bad_early:
 ldi r24,255
 ret
.Lclip_unchanged:
 clr r24
 ret
.Lclip_loop:
 cpi r30,lo8(po_native_referee_font_end-1)
 ldi r24,hi8(po_native_referee_font_end-1)
 cpc r31,r24
 brsh .Lclip_bad_early
 lpm r18,Z+
 lpm r19,Z
 sbiw r30,1
 /* STD Y+q mask D208/8208; all other instructions end the store suffix. */
 mov r20,r18
 andi r20,8
 cpi r20,8
 brne .Lclip_commit
 mov r20,r19
 andi r20,0xd2
 cpi r20,0x82
 brne .Lclip_commit
 andi r18,7
 mov r20,r19
 andi r20,12
 lsl r20
 or r18,r20
 andi r19,32
 or r18,r19
 cp r18,r22
 brlo .Lclip_commit
 cpi r23,35
 brsh .Lclip_bad_early
 inc r23
 adiw r30,2
 rjmp .Lclip_loop
.Lclip_commit:
 movw r24,r30
 lsr r25
 ror r24
 st X+,r24
 st X+,r25
 adiw r26,1
 st X,r22
 mov r24,r23
 ret
.size PO_NativeReferee_Clip,.-PO_NativeReferee_Clip

.section .text.PO_NativeReferee_BridgePC,"ax",@progbits
.global PO_NativeReferee_BridgePC
.type PO_NativeReferee_BridgePC,@function
PO_NativeReferee_BridgePC:
 cpi r24,36
 brsh .Lclip_pc_bad
 cpi r24,3
 brsh .Lclip_pc_generic
 lsl r24
 ldi r30,lo8(pm(po_native_referee_a_0))
 ldi r31,hi8(pm(po_native_referee_a_0))
 sub r30,r24
 sbc r31,r1
 movw r24,r30
 ret
.Lclip_pc_generic:
 ldi r24,lo8(pm(po_native_referee_a_generic))
 ldi r25,hi8(pm(po_native_referee_a_generic))
 ret
.Lclip_pc_bad:
 clr r24
 clr r25
 ret
.size PO_NativeReferee_BridgePC,.-PO_NativeReferee_BridgePC

/* A slot cost3+2*skipped. B starts after skipped descending stores, retaining
 * its original tail delay. Y is already set by AX. Generic BX/r23 carries
 * the even NOP count2*(skipped-3), not a second drawing coordinate.
 */
.section .native_referee_bridge,"ax",@progbits
.global po_native_referee_a_2
.global po_native_referee_a_1
.global po_native_referee_a_0
.global po_native_referee_a_generic
po_native_referee_a_2:
 nop
 nop
po_native_referee_a_1:
 nop
 nop
po_native_referee_a_0:
 movw r30,r24
 ijmp
po_native_referee_a_generic:
 ldi r30,lo8(pm(.Lclip_delay_end))
 ldi r31,hi8(pm(.Lclip_delay_end))
 sub r30,r23
 sbc r31,r3
 ijmp
 .rept 64
 nop
 .endr
.Lclip_delay_end:
 movw r30,r24
 ijmp
