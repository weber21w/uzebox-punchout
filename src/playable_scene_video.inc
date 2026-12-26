/* Six-clock pixels, one sequential SPI read for the entire scene.
 * The mixer does not access SPI on scene lines. Keep the next byte pending
 * across HSYNC; this avoids restarting the read on every row. */
.Lscene:
 WAIT r19,1240
 lds r2,po_scene_palette
 lds r12,po_scene_offset
 lds r13,po_scene_offset+1
 ldi r20,232
 mov r14,r20
 ldi r18,255
 sbi _SFR_IO_ADDR(PORTA),4
 cbi _SFR_IO_ADDR(PORTA),4
 ldi r20,3
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,15
 lds r20,po_scene_bank
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,16
 out _SFR_IO_ADDR(SPDR),r13
 WAIT r19,16
 out _SFR_IO_ADDR(SPDR),r12
 WAIT r19,16
 out _SFR_IO_ADDR(SPDR),r18
 WAIT r19,16
.Lscene_row:
 call hsync_pulse
 ldi r18,255
 WAIT r19,76
 ldi r17,80
 rjmp .Lscene_first
.Lscene_third:
 out VIDEO_PORT,r20
.Lscene_first:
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
 brne .Lscene_third
 nop
 out VIDEO_PORT,r20
 nop
 clr r20
 out VIDEO_PORT,r20
 WAIT r19,93
 dec r14
 brne .Lscene_next
 sbi _SFR_IO_ADDR(PORTA),4
 jmp .Lend_sync
.Lscene_next:
 nop
 nop
 rjmp .Lscene_row
