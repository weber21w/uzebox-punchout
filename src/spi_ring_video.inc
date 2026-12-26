/* SRAM palette triplets: all 240 pixels have a six-clock period. */
.Ltop:
 call hsync_pulse
 ldi r18,255
 WAIT r19,76
 ldi r17,80
 rjmp .Lring_spi_first
.Lring_spi_third:
 out VIDEO_PORT,r20
.Lring_spi_first:
 mov ZH,r2
 in ZL,_SFR_IO_ADDR(SPDR)
 out _SFR_IO_ADDR(SPDR),r18
 ld r20,Z
 out VIDEO_PORT,r20
 inc ZH
 ld r20,Z
 dec ZH
 subi ZL,-144
 out VIDEO_PORT,r20
 ld r20,Z
 dec r17
 brne .Lring_spi_third
 nop
 out VIDEO_PORT,r20
 nop
 clr r20
 out VIDEO_PORT,r20
.global po_top_pixels_done
po_top_pixels_done:
 WAIT r19,89
 inc r10
 mov r20,r10
 cpi r20,80
 breq .Ltopdone
 nop
 nop
 nop
 nop
 nop
 rjmp .Ltop
.Ltopdone:
 lds r16,po_mac_color
 lds r17,po_mac_fade
 sbi _SFR_IO_ADDR(PORTA),4
