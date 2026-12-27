
/* Three body RGB pages share the first page with the upper crowd. */
.macro CROWD_TOP_PALETTE
 ldi XL,lo8(po_storage+552)
 ldi XH,hi8(po_storage+552)
 lds ZL,po_triplet_mutable
 ldi ZH,1
 ldi r21,6
.Ltriplet_top_copy\@:
 .rept 6
  ld r20,X+
  st Z+,r20
 .endr
 nop
 nop
 dec r21
 brne .Ltriplet_top_copy\@
.endm
.macro CROWD_BODY_PALETTE
 lds ZL,po_triplet_mutable
 ldi ZH,1
 .irp high,0,1,2,3,4,5
  lds r20,po_storage+588+\high
  .rept 6
   st Z+,r20
  .endr
 .endr
.endm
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
 WAIT r19,620
 dec r16
 brne .Lblank
 jmp .Lend
.Lw17_top:
 ldi r19,3
1: dec r19
 brne 1b
 nop
 ret
.Lactive:
 lds r20,po_scene
 tst r20
 breq .Lfight_active
 lds r20,po_buffered
 cpi r20,3
 brne .Lordinary_scene
 jmp .Lmovie
.Lordinary_scene:
 jmp .Lscene
.Lfight_active:
 ldi ZL,lo8(po_lines)
 ldi ZH,hi8(po_lines)
 lds r20,po_blue
 ldi r19,32
.Lclear_lines:
 .rept 14
 st Z+,r20
 .endr
 dec r19
 brne .Lclear_lines
 .set .Lcrowd_shadow_index,0
 WAIT r19,227
 clr r3
 WAIT r19,3
 ldi r20,32
 mov r10,r20
 lds r11,po_blue
 ldi r20,lo8(po_lines)
 mov r12,r20
 ldi r20,hi8(po_lines)
 mov r13,r20
 ldi r20,lo8(po_lines+224)
 mov r4,r20
 ldi r20,hi8(po_lines+224)
 mov r5,r20
 lds r14,po_command_front
 lds r15,po_command_front+1
 ldi r18,255
/* SRAM palette triplets: all 240 pixels have a six-clock period. */
 lds r2,po_ring_palette
 sbi _SFR_IO_ADDR(PORTA),4
 cbi _SFR_IO_ADDR(PORTA),4
 ldi r20,3
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,16
 ldi r20,1
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,16
 lds r20,po_ring_base+1
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,16
 lds r20,po_ring_base
 out _SFR_IO_ADDR(SPDR),r20
 rcall .Lw17_top
 out _SFR_IO_ADDR(SPDR),r18
 WAIT r19,16
/* One hidden, fixed-duration scanline seeds the first body row before
 * the HUD starts. No additional SRAM or in-fight SD transfer is needed. */

 call hsync_pulse
 CROWD_BODY_PALETTE
 movw r24,r14
 subi r24,lo8(-453)
 sbci r25,hi8(-453)
 sbi _SFR_IO_ADDR(PORTA),4
 cbi _SFR_IO_ADDR(PORTA),4
 ldi r20,3
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,16
 ldi r20,1
 out _SFR_IO_ADDR(SPDR),r20
 rcall .Lw17_top
 out _SFR_IO_ADDR(SPDR),r25
 rcall .Lw17_top
 out _SFR_IO_ADDR(SPDR),r24
 rcall .Lw17_top
 out _SFR_IO_ADDR(SPDR),r18
 WAIT r19,16
 in r24,_SFR_IO_ADDR(SPDR)
 out _SFR_IO_ADDR(SPDR),r18
 WAIT r19,16
 in r25,_SFR_IO_ADDR(SPDR)
 out _SFR_IO_ADDR(SPDR),r18
 WAIT r19,16
 in r22,_SFR_IO_ADDR(SPDR)
 bst r22,7
 clr r23
 bld r23,0
 sbi _SFR_IO_ADDR(PORTA),4
 cbi _SFR_IO_ADDR(PORTA),4
 ldi r20,3
 out _SFR_IO_ADDR(SPDR),r20
 rcall .Lw17_top
 out _SFR_IO_ADDR(SPDR),r23
 andi r22,127
 subi r22,-16
 movw XL,r12
 add XL,r22
 adc XH,r3
 WAIT r19,12
 out _SFR_IO_ADDR(SPDR),r25
 rcall .Lw17_top
 out _SFR_IO_ADDR(SPDR),r24
 rcall .Lw17_top
 out _SFR_IO_ADDR(SPDR),r18
 WAIT r19,16
 ldi r17,21
.Ltriplet_bridge:
 in r20,_SFR_IO_ADDR(SPDR)
 out _SFR_IO_ADDR(SPDR),r18
 mov ZL,r20
 ldi ZH,1
 ld r21,Z
 st X+,r21
 inc ZH
 ld r21,Z
 st X+,r21
 inc ZH
 ld r21,Z
 st X+,r21
 dec r17
 brne .Ltriplet_bridge
 in r20,_SFR_IO_ADDR(SPDR)
 eor r20,r11
 st X+,r20
 CROWD_TOP_PALETTE
 sbi _SFR_IO_ADDR(PORTA),4
 cbi _SFR_IO_ADDR(PORTA),4
 ldi r20,3
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,16
 ldi r20,1
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,15
 mov r20,r15
 subi r20,lo8(-0)
 out _SFR_IO_ADDR(SPDR),r20
 rcall .Lw17_top
 out _SFR_IO_ADDR(SPDR),r14
 rcall .Lw17_top
 out _SFR_IO_ADDR(SPDR),r18
 WAIT r19,16
 in r20,_SFR_IO_ADDR(SPDR)
 out _SFR_IO_ADDR(GPIOR0),r20
 out _SFR_IO_ADDR(SPDR),r18
 WAIT r19,16
 in r20,_SFR_IO_ADDR(SPDR)
 out _SFR_IO_ADDR(GPIOR1),r20
 out _SFR_IO_ADDR(SPDR),r18
 WAIT r19,16
 in r20,_SFR_IO_ADDR(SPDR)
 sts po_triplet_meta,r20
 sbi _SFR_IO_ADDR(PORTA),4
 cbi _SFR_IO_ADDR(PORTA),4
 ldi r20,3
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,16
 ldi r20,1
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,15
 mov r20,r15
 subi r20,lo8(-2)
 out _SFR_IO_ADDR(SPDR),r20
 rcall .Lw17_top
 out _SFR_IO_ADDR(SPDR),r14
 rcall .Lw17_top
 out _SFR_IO_ADDR(SPDR),r18
 WAIT r19,16
 in r20,_SFR_IO_ADDR(SPDR)
 sts po_triplet_meta+1,r20
 out _SFR_IO_ADDR(SPDR),r18
 WAIT r19,16
 in r20,_SFR_IO_ADDR(SPDR)
 sts po_triplet_meta+2,r20
 out _SFR_IO_ADDR(SPDR),r18
 WAIT r19,16
 in r20,_SFR_IO_ADDR(SPDR)
 out _SFR_IO_ADDR(GPIOR2),r20
 /* Restart the sequential ring read consumed by the hidden prefetch. */
 sbi _SFR_IO_ADDR(PORTA),4
 cbi _SFR_IO_ADDR(PORTA),4
 ldi r20,3
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,16
 ldi r20,1
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,16
 lds r20,po_ring_base+1
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,16
 lds r20,po_ring_base
 out _SFR_IO_ADDR(SPDR),r20
 rcall .Lw17_top
 out _SFR_IO_ADDR(SPDR),r18
 WAIT r19,330
/* Full-color crowd triplets without a third permanent SRAM page.
 * Input codes 64..255 reserve the low SRAM addresses for other state.
 * The host encoder applies the bias, preserving the SPI deadline. Each output pixel
 * retains six clocks; SPI still consumes one byte per three pixels.
 */
.Ltop:
 call hsync_pulse
 ldi r18,255
 WAIT r19,99
.Ltop_pixels:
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
 WAIT r19,4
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
 WAIT r19,66
 rjmp .Ltop
.Lcrowd_switch:
 sbi _SFR_IO_ADDR(PORTA),4
 cbi _SFR_IO_ADDR(PORTA),4
 ldi r20,3
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,16
 ldi r20,1
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,15
 lds r20,po_crowd_front+1
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,15
 lds r20,po_crowd_front
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,7
 call hsync_pulse
 ldi r18,255
 out _SFR_IO_ADDR(SPDR),r18
 WAIT r19,96
 rjmp .Ltop_pixels
.Ltopdone:
 lds r16,po_mac_color
 lds r17,po_mac_fade
 sbi _SFR_IO_ADDR(PORTA),4
 WAIT r19,63

.Lbody_first:
 call po_body_hsync
 CROWD_BODY_PALETTE
 nop
 rjmp .Lbody_tail

.Lbody:
 call po_body_hsync
 movw YL,r12
 add YL,r8
 adc YH,r3
 movw ZL,r6
 lds r18,po_mac_fade+3
 lds r19,po_mac_fade+1
 lds r20,po_mac_fade+2
 icall
.Lbody_tail:
 lds r6,po_triplet_meta+1
 lds r7,po_triplet_meta+2
 in r8,_SFR_IO_ADDR(GPIOR2)
 ldi r18,255
 movw ZL,r4
 subi ZL,lo8(-88)
 sbci ZH,hi8(-88)
 movw YL,r12
 WAIT r19,7
.Lbody_pixels:
 #include "PlayableMode/packed_pixels.inc"
 movw r22,r12
 movw r12,r4
 movw r4,r22
 movw ZL,r4
 adiw ZL,48
 .rept 30
 st Z+,r11
 .endr
 inc r10
 mov r20,r10
 cpi r20,224
 breq .Lend
 rjmp .Lbody
.Lend:
 nop
.Lend_sync:
 call hsync_pulse
 lds ZL,po_epoch
 inc ZL
 sts po_epoch,ZL
 lds ZL,sync_flags
 ldi r20,SYNC_FLAG_FIELD
 eor ZL,r20
 ori ZL,SYNC_FLAG_VSYNC
 sts sync_flags,ZL
 ldi ZL,(1<<OCF1A)
 sts _SFR_MEM_ADDR(TIFR1),ZL
 clr r1
 ret
 #include "PlayableMode/mac_rows.inc"




/* Six-clock pixels, one sequential SPI read for the entire scene.
 * The mixer does not access SPI on scene lines. Keep the next byte pending
 * across HSYNC; this avoids restarting the read on every row. */
.Lscene:
 WAIT r19,1231
 lds r2,po_scene_palette
 lds r12,po_scene_offset
 lds r13,po_scene_offset+1
 lds r14,render_lines_count
 ldi r18,255
 lds r20,po_scene_bank
 rcall .Lscene_seek
 WAIT r19,8
.Lscene_row:
 call hsync_pulse
 ldi r18,255
 ldi r20,82
 cp r14,r20
 brne .Lsc_ns1
 lds r13,po_scene_split
 tst r13
 breq .Lsc_ns2
 ldi r20,1
 clr r12
 rcall .Lscene_seek
 WAIT r19,7
 rjmp .Lsc_go
.Lsc_ns1:
 WAIT r19,4
.Lsc_ns2:
 WAIT r19,95
.Lsc_go:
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
 WAIT r19,4
 clr r20
 out VIDEO_PORT,r20
 WAIT r19,63
 dec r14
 brne .Lscene_next
 sbi _SFR_IO_ADDR(PORTA),4
 jmp .Lend_sync
.Lscene_next:
 nop
 nop
 rjmp .Lscene_row
.Lscene_seek:
 sbi _SFR_IO_ADDR(PORTA),4
 cbi _SFR_IO_ADDR(PORTA),4
 ldi r17,3
 out _SFR_IO_ADDR(SPDR),r17
 WAIT r19,17
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,17
 out _SFR_IO_ADDR(SPDR),r13
 WAIT r19,17
 out _SFR_IO_ADDR(SPDR),r12
 WAIT r19,17
 out _SFR_IO_ADDR(SPDR),r18
 ret

.Lmovie:
 WAIT r19,1249
 ldi YL,lo8(po_lines+2)
 ldi YH,hi8(po_lines+2)
 lds r2,po_scene_palette
 lds r12,po_scene_offset
 lds r13,po_scene_offset+1
.global crop_raster_latch
crop_raster_latch:
 lds r14,render_lines_count
 ldi r18,255
 sbi _SFR_IO_ADDR(PORTA),4
 cbi _SFR_IO_ADDR(PORTA),4
 ldi r20,3
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,15
 lds r20,po_scene_bank
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,17
 out _SFR_IO_ADDR(SPDR),r13
 WAIT r19,17
 out _SFR_IO_ADDR(SPDR),r12
 WAIT r19,16

.Lcropped_row:
 call hsync_pulse
 ldi r18,255
 out _SFR_IO_ADDR(SPDR),r18
 WAIT r19,16
 in r16,_SFR_IO_ADDR(SPDR)
 out _SFR_IO_ADDR(SPDR),r18
 WAIT r19,16
 in r17,_SFR_IO_ADDR(SPDR)
 out _SFR_IO_ADDR(SPDR),r18
 WAIT r19,16
 mov ZH,r2
 in ZL,_SFR_IO_ADDR(SPDR)
 out _SFR_IO_ADDR(SPDR),r18
 ld r15,Z
 mov r20,r15
 clr r3
 ldi r21,80
 sub r21,r16
 sub r21,r17
 WAIT r19,36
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
 tst r21
 out VIDEO_PORT,r20
 breq .Lnative_no_right
 WAIT r19,4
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
 WAIT r19,2
.Lnative_no_right:
 WAIT r19,3
 out VIDEO_PORT,r3
 dec r14
 breq .Lscatter_done
 /* Aligned word pointers cover all 128 KiB in two SRAM bytes. */
 ld r12,Y+
 ld r13,Y+
 lsl r12
 rol r13
 clr r20
 rol r20
 sbi _SFR_IO_ADDR(PORTA),4
 cbi _SFR_IO_ADDR(PORTA),4
 ldi r18,3
 out _SFR_IO_ADDR(SPDR),r18
 WAIT r19,17
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,17
 out _SFR_IO_ADDR(SPDR),r13
 WAIT r19,17
 out _SFR_IO_ADDR(SPDR),r12
 WAIT r19,2
 rjmp .Lcropped_row
.Lscatter_done:
 WAIT r19,66
 sbi _SFR_IO_ADDR(PORTA),4
 jmp .Lend_sync

.section .bss
.global po_scene_offset
po_scene_offset: .skip 2
.global po_scene_split
po_scene_split: .skip 1
