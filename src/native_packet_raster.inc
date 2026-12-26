/* Experimental framebuffer scanlines; not selected by the playable target.
 *
 * One sequential SPI stream, 85 bytes per 240-pixel row:
 * phase/count byte, two little-endian 12-bit local-color triplets, 80 codes.
 * All rows reserve both patch slots, even when neither is used. Phase is 0..2;
 * bits 2..7 are ignored. The producer must validate every packet before publish.
 *
 * RGB lookup pages are SRAM 0x100/0x200/0x300. Slots 240 and 241 are replaced
 * each line using the normal/tired local palette at PO_PACKET_COLORS/+16.
 * r12 is 0/16. Keeping this address configurable lets the raster share the
 * exact local-color bytes already present in the main thread's PH48 table.
 * This is a video-engine entry, not a C ABI function. Interrupts stay disabled.
 * The caller owns the published stream and palettes for the whole call.
 */
#ifndef PO_PACKET_COLORS
#define PO_PACKET_COLORS 0x400
#endif
.if ((PO_PACKET_COLORS & 255) > 224)
 .error "Packet local palette crosses a SRAM page"
.endif
.global po_packet_colors
.set po_packet_colors,PO_PACKET_COLORS
.macro PACKET_PATCH lo,hi,slot
 mov ZL,\lo
 andi ZL,15
 or ZL,r12
 subi ZL,lo8(-(PO_PACKET_COLORS))
 ld r20,Z
 sts 0x100+\slot,r20
 mov ZL,\lo
 swap ZL
 andi ZL,15
 or ZL,r12
 subi ZL,lo8(-(PO_PACKET_COLORS))
 ld r20,Z
 sts 0x200+\slot,r20
 mov ZL,\hi
 andi ZL,15
 or ZL,r12
 subi ZL,lo8(-(PO_PACKET_COLORS))
 ld r20,Z
 sts 0x300+\slot,r20
.endm

.macro PACKET_HEADER
 out _SFR_IO_ADDR(SPDR),r18
 WAIT r19,16
 in r8,_SFR_IO_ADDR(SPDR)
 out _SFR_IO_ADDR(SPDR),r18
 WAIT r19,16
 in r4,_SFR_IO_ADDR(SPDR)
 out _SFR_IO_ADDR(SPDR),r18
 WAIT r19,16
 in r5,_SFR_IO_ADDR(SPDR)
 out _SFR_IO_ADDR(SPDR),r18
 WAIT r19,16
 in r6,_SFR_IO_ADDR(SPDR)
 out _SFR_IO_ADDR(SPDR),r18
 WAIT r19,16
 in r7,_SFR_IO_ADDR(SPDR)
 out _SFR_IO_ADDR(SPDR),r18
.endm

.macro PACKET_PIXELS phase
 .if \phase
  mov r20,r11
  WAIT r19,6
  .if \phase == 2
   out VIDEO_PORT,r20
   WAIT r19,5
  .endif
 .else
  rjmp .Lpacket_first\@
 .endif
.Lpacket_third\@:
 out VIDEO_PORT,r20
.Lpacket_first\@:
 in ZL,_SFR_IO_ADDR(SPDR)
 out _SFR_IO_ADDR(SPDR),r18
 ldi ZH,1
 ld r20,Z
 out VIDEO_PORT,r20
 ldi ZH,2
 ld r20,Z
 dec r17
 nop
 out VIDEO_PORT,r20
 ldi ZH,3
 ld r20,Z
 brne .Lpacket_third\@
 nop
 out VIDEO_PORT,r20
 /* Byte 80 must not launch an unwanted read past this row's pixel payload. */
 in ZL,_SFR_IO_ADDR(SPDR)
 nop
 ldi ZH,1
 ld r20,Z
 out VIDEO_PORT,r20
 .if \phase != 2
  ldi ZH,2
  ld r20,Z
  nop
  nop
  out VIDEO_PORT,r20
 .endif
 .if \phase == 0
  ldi ZH,3
  ld r20,Z
  nop
  nop
  out VIDEO_PORT,r20
 .endif
 nop
 clr r20
 out VIDEO_PORT,r20
 rjmp .Lpacket_after_pixels
.endm

.section .text.po_packet_raster,"ax",@progbits
.global po_packet_raster
po_packet_raster:
 lds r10,po_packet_rows
 lds r11,po_blue
 lds r12,po_packet_mode
 ldi r18,255
 sbi _SFR_IO_ADDR(PORTA),4
 cbi _SFR_IO_ADDR(PORTA),4
 ldi r20,3
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,15
 lds r20,po_packet_bank
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,16
 lds r20,po_packet_front+1
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,16
 lds r20,po_packet_front
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,16
 PACKET_HEADER
.Lpacket_row:
 call hsync_pulse
 ldi r18,255
 ldi ZH,hi8(PO_PACKET_COLORS)
 PACKET_PATCH r4,r5,240
 PACKET_PATCH r6,r7,241
 WAIT r19,18
 ldi r17,79
 mov r21,r8
 andi r21,3
 cpi r21,1
 brcs .Lpacket_phase0
 breq .Lpacket_phase1
 rjmp .Lpacket_phase2
.Lpacket_phase0:
 nop
 nop
 PACKET_PIXELS 0
.Lpacket_phase1:
 nop
 PACKET_PIXELS 1
.Lpacket_phase2:
 PACKET_PIXELS 2
.Lpacket_after_pixels:
 dec r10
 breq .Lpacket_last
 PACKET_HEADER
 WAIT r19,3
 rjmp .Lpacket_row
.Lpacket_last:
 WAIT r19,93
 sbi _SFR_IO_ADDR(PORTA),4
 call hsync_pulse
 lds ZL,po_epoch
 inc ZL
 sts po_epoch,ZL
 clr r1
 ret
.global po_packet_raster_end
po_packet_raster_end:
