/* RGB triplets share the two ring pages and the opponent's decode page.
 * The latter is borrowed only for the upper band: restore the 36 byte codes
 * used by every resident indexed4 atlas before the body raster begins.
 * The foreground window also uses the body palette, so restore its saved
 * upper-band cells before the top raster. Both transfers have fixed cost.
 */
.macro CROWD_TOP_PALETTE
 ldi XL,lo8(po_storage+552)
 ldi XH,hi8(po_storage+552)
 ldi ZL,lo8(po_palette)
 ldi ZH,hi8(po_palette)
 ldi r21,6
.Lcrowd_top_copy:
 .rept 6
  ld r20,X+
  st Z+,r20
 .endr
 adiw ZL,10
 dec r21
 brne .Lcrowd_top_copy
.endm
.macro CROWD_BODY_PALETTE
 ldi ZL,lo8(po_palette)
 ldi ZH,hi8(po_palette)
 .irp high,0,1,2,3,4,5
  .if \high == 4
   subi ZL,-64
  .endif
  lds r20,po_storage+588+\high
  .irp low,0,1,2,3,4,5
   std Z+((16*\high+\low)%64),r20
  .endr
 .endr
.endm
