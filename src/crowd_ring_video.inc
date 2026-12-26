/* Full-color crowd triplets without a third permanent SRAM page.
 * Input codes 64..255 reserve the low SRAM addresses for other state.
 * The host encoder applies the bias, preserving the SPI deadline. Each output pixel
 * retains six clocks; SPI still consumes one byte per three pixels.
 */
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
 dec ZH
 ld r20,Z
 ldi ZH,1
 nop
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
 inc r10
 mov r20,r10
 cpi r20,80
 breq .Ltopdone
 cpi r20,48
 breq .Lcrowd_switch
 WAIT r19,92
 rjmp .Ltop
.Lcrowd_switch:
 sbi _SFR_IO_ADDR(PORTA),4
 cbi _SFR_IO_ADDR(PORTA),4
 ldi r20,3
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,15
 ldi r20,3
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,15
 lds r20,po_crowd_front+1
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,15
 lds r20,po_crowd_front
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,15
 out _SFR_IO_ADDR(SPDR),r18
 WAIT r19,16
 rjmp .Ltop
.Ltopdone:
 CROWD_BODY_PALETTE
 WAIT r19,2
 lds r16,po_mac_color
 lds r17,po_mac_fade
 sbi _SFR_IO_ADDR(PORTA),4
