/* Full NES x=8..247 scene. Alternating 5/6-clock pixels, 1820-clock lines. */
.global sub_video_realtime
.section .text
sub_video_realtime:
 lds r20,po_enabled
 tst r20
 brne .Lactive
 WAIT r19,1347
 ldi r16,232
.Lblank:
 call hsync_pulse
 WAIT r19,1000
 WAIT r19,651
 dec r16
 brne .Lblank
 jmp .Lend
.Lactive:
 WAIT r19,1326
 clr r3
 lds r2,po_short
 ldi r16,lo8(po_discard)
 ldi r17,hi8(po_discard)
 clr r10
 lds r11,po_blue
 ldi r20,lo8(po_lines)
 mov r12,r20
 ldi r20,hi8(po_lines)
 mov r13,r20
 ldi r20,lo8(po_lines+224)
 mov r4,r20
 ldi r20,hi8(po_lines+224)
 mov r5,r20
 ldi r20,lo8(po_commands)
 mov r14,r20
 ldi r20,hi8(po_commands)
 mov r15,r20
 ldi r18,255
.Ltop:
 call hsync_pulse
 mov r20,r10
 lsr r20
 lsr r20
 lsr r20
 ldi r21,64
 mul r20,r21
 ldi XL,lo8(po_storage+2)
 ldi XH,hi8(po_storage+2)
 add XL,r0
 adc XH,r1
 mov r21,r10
 andi r21,7
 lsl r21
 lsl r21
 lsl r21
 ld ZL,X+
 ld ZH,X+
 add ZL,r21
 adc ZH,r3
 WAIT r19,197
 .rept 30
 lpm r20,Z+
 nop
 out VIDEO_PORT,r20
 lpm r20,Z+
 ld r24,X+
 out VIDEO_PORT,r20
 lpm r20,Z+
 add r24,r21
 out VIDEO_PORT,r20
 lpm r20,Z+
 ld r25,X+
 out VIDEO_PORT,r20
 lpm r20,Z+
 adc r25,r3
 out VIDEO_PORT,r20
 lpm r20,Z+
 rjmp .
 out VIDEO_PORT,r20
 lpm r20,Z+
 nop
 out VIDEO_PORT,r20
 lpm r20,Z+
 movw ZL,r24
 nop
 out VIDEO_PORT,r20
 .endr
 WAIT r19,3
 clr r20
 out VIDEO_PORT,r20
.global po_top_pixels_done
po_top_pixels_done:
 WAIT r19,104
 inc r10
 mov r20,r10
 cpi r20,80
 breq .Ltopdone
 rjmp .Ltop
.Ltopdone:
 nop
.Lbody:
 call hsync_pulse
 movw ZL,r14
 ld r24,Z+
 ld r25,Z+
 ld r23,Z+
 ld r9,Z+
 ld r6,Z+
 ld r7,Z+
 ld r8,Z+
 ld r22,Z+
 ld r0,Z+
 movw r14,ZL
 /* Keep the clear cursor ahead of even the rightmost SPI destination. */
 movw XL,r4
 add XL,r9
 adc XH,r3
 movw ZL,r4
 adiw ZL,48
 movw YL,r12
 ldi r18,255
 sbi _SFR_IO_ADDR(PORTA),4
 cbi _SFR_IO_ADDR(PORTA),4
 ldi r20,3
 out _SFR_IO_ADDR(SPDR),r20
 .rept 8
 st Z+,r11
 .endr
 out _SFR_IO_ADDR(SPDR),r23
 .rept 8
 st Z+,r11
 .endr
 out _SFR_IO_ADDR(SPDR),r25
 .rept 8
 st Z+,r11
 .endr
 out _SFR_IO_ADDR(SPDR),r24
 .rept 8
 st Z+,r11
 .endr
 out _SFR_IO_ADDR(SPDR),r18
 .rept 57
 st Z+,r11
 .endr
 movw r24,ZL
 mov r23,r0
 movw ZL,r22
 #include "RealtimeMode/wide_pixels.inc"
 WAIT r19,3
 clr r20
 out VIDEO_PORT,r20
.global po_body_pixels_done
po_body_pixels_done:
 sbi _SFR_IO_ADDR(PORTA),4
 movw YL,r4
 add YL,r8
 adc YH,r3
 movw ZL,r6
 icall
 movw r22,r12
 movw r12,r4
 movw r4,r22
 WAIT r19,12
 inc r10
 mov r20,r10
 cpi r20,232
 breq .Lend
 rjmp .Lbody
.Lend:
 nop
 call hsync_pulse
 lds ZL,sync_flags
 ldi r20,SYNC_FLAG_FIELD
 eor ZL,r20
 ori ZL,SYNC_FLAG_VSYNC
 sts sync_flags,ZL
 ldi ZL,(1<<OCF1A)
 sts _SFR_MEM_ADDR(TIFR1),ZL
 clr r1
 ret
 #include "RealtimeMode/mac_rows.inc"




