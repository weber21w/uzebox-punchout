/* Experimental cropped 240-pixel RGB-triplet scanout.
 * core is idle during the intro: 232 five-byte row records occupy 1160 bytes.
 * Every row stores at least one triplet; solid rows store their first triplet.
 * Row record: absolute SPI bank-zero address u16, left/count in triplets, RGB.
 */
.macro NATIVE_ROW_COMMAND
 ld r12,Y+
 ld r13,Y+
 ld r16,Y+
 ld r17,Y+
 ld r15,Y+
 ldi r21,80
 sub r21,r16
 sub r21,r17
.endm
.Lnative_scene:
 WAIT r19,1316
 lds r2,po_scene_palette
 ldi YL,lo8(core)
 ldi YH,hi8(core)
 ldi r20,232
 mov r14,r20
 NATIVE_ROW_COMMAND
.Lnative_row:
 call hsync_pulse
 ldi r18,255
 sbi _SFR_IO_ADDR(PORTA),4
 cbi _SFR_IO_ADDR(PORTA),4
 ldi r20,3
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,15
 clr r20
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,16
 out _SFR_IO_ADDR(SPDR),r13
 WAIT r19,16
 out _SFR_IO_ADDR(SPDR),r12
 WAIT r19,16
 out _SFR_IO_ADDR(SPDR),r18
 mov r20,r15
 WAIT r19,15
 tst r16
 breq .Lnative_middle
 WAIT r19,6
.Lnative_left:
 out VIDEO_PORT,r15
 dec r16
 WAIT r19,4
 out VIDEO_PORT,r15
 breq .Lnative_left_last
 WAIT r19,4
 out VIDEO_PORT,r15
 WAIT r19,3
 rjmp .Lnative_left
.Lnative_left_last:
 WAIT r19,3
.Lnative_third:
 out VIDEO_PORT,r20
.Lnative_middle:
 mov ZH,r2
 in ZL,_SFR_IO_ADDR(SPDR)
 out _SFR_IO_ADDR(SPDR),r18
 ld r20,Z
 out VIDEO_PORT,r20
 inc ZH
 ld r20,Z
 inc ZH
 nop
 out VIDEO_PORT,r20
 ld r20,Z
 dec r17
 brne .Lnative_third
 nop
 out VIDEO_PORT,r20
 tst r21
 breq .Lnative_no_right
 WAIT r19,3
.Lnative_right:
 out VIDEO_PORT,r15
 dec r21
 WAIT r19,4
 out VIDEO_PORT,r15
 breq .Lnative_right_last
 WAIT r19,4
 out VIDEO_PORT,r15
 WAIT r19,3
 rjmp .Lnative_right
.Lnative_right_last:
 WAIT r19,3
 out VIDEO_PORT,r15
 WAIT r19,3
.Lnative_no_right:
 clr r20
 nop
 out VIDEO_PORT,r20
 sbi _SFR_IO_ADDR(PORTA),4
 WAIT r19,62
 dec r14
 breq .Lnative_done
 nop
 nop
 NATIVE_ROW_COMMAND
 rjmp .Lnative_row
.Lnative_done:
 WAIT r19,12
 jmp .Lend
