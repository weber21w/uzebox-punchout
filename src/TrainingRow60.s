/* Fast locked-15Hz training row compositor for TRL3 scenes (SC8/SC9).
 *
 * 4-buffer Bank-1 pipeline: two buffers ping-pong display while the other two
 * receive staggered 34..39-row sky pre-draws (opcode 65530), keeping every
 * single job (normal or skyline-shift) under 3.55 VBlanks -> locked 4 VSyncs.
 *
 * State layout at Y (core.ram + 512):
 *   Y+4..5:   near_bg (bank-0 unpacked 4-bit near rows, auto-init 1360 at row 110)
 *   Y+6..7:   bgrows  (bank-0 320B table of 160 row offsets, loaded once at row 0)
 *   Y+8..9:   sprite  (bank-0 table of 46 x 4B entries for rows 110..155)
 *   Y+10..11: lookup  (bank-0 320B perfect lookup table, loaded at row 110)
 *   Y+12:     near    (0..79 foreground shift for rows 91..159)
 *   Y+13..14: back    (bank-1 destination = buf*12800 + row*80)
 *   Y+15:     row     (current row 0..159, incremented and returned)
 *   Y+16:     end     (stop row checked by Playable60.c)
 *   Y+17:     far     (0..79 sky shift for rows 0..77)
 *   Y+20..26: internal scratch
 *   Y+53..65: water_shifts[0..12] (rows 78..90)
 *
 * During scenes (po_scene != 0), fight-only RAM at po_triplet_crowd_hash
 * (0x0400..0x053F, 320B page-aligned) holds bgrows[0..159], and po_lines
 * holds lookup[0..319] (.Lscene never writes either).
 */
.section .text.scene_read,"ax",@progbits
.global scene_read
.type scene_read,@function
scene_read:
 mov r25,r18
 or r25,r19
 breq 1f
 rjmp CrowdRead
1: ret
.size scene_read,.-scene_read

.section .text.TrainingRow,"ax",@progbits
.global TrainingRow
.type TrainingRow,@function
.macro TR_ADDRESS offset
 ldd r22,Y+\offset
 ldd r23,Y+(\offset+1)
.endm
.macro TR_DEST offset
 ldi r20,lo8(po_storage+\offset)
 ldi r21,hi8(po_storage+\offset)
.endm
.macro TR_READ offset,count
 TR_DEST \offset
 ldi r18,\count
 rcall .Ltr_read
.endm
TrainingRow:
 push r28
 push r29
 movw r28,r24
 ldd r24,Y+15
 tst r24
 breq .Ltr_load_all
 cpi r24,5
 brne .Ltr_chk110
 ldi r18,156
 rjmp .Ltr_load_bg
.Ltr_load_all:
 ldi r18,lo8(320)
.Ltr_load_bg:
 TR_ADDRESS 6
 ldi r20,lo8(po_triplet_crowd_hash)
 ldi r21,hi8(po_triplet_crowd_hash)
 tst r24
 brne 1f
 rcall .Ltr_read320
 rjmp .Ltr_active
1:
 rcall .Ltr_read
 rjmp .Ltr_active
.Ltr_chk110:
 cpi r24,110
 brne .Ltr_active
 TR_ADDRESS 10
 ldi r20,lo8(po_lines)
 ldi r21,hi8(po_lines)
 rcall .Ltr_read320
 ldi r24,lo8(1360)
 std Y+4,r24
 ldi r24,hi8(1360)
 std Y+5,r24
.Ltr_active:
 ldd r24,Y+15
 mov r26,r24
 lsl r26
 ldi r27,hi8(po_triplet_crowd_hash)
 adc r27,r1
 ld r22,X+
 ld r23,X
 cpi r24,78
 brsh .Ltr_sh_wat
 ldd r18,Y+17
 rjmp .Ltr_sh_add
.Ltr_sh_wat:
 cpi r24,91
 brsh .Ltr_sh_near
 subi r24,78
 movw r26,r28
 subi r26,lo8(-53)
 sbci r27,hi8(-53)
 add r26,r24
 adc r27,r1
 ld r18,X
 rjmp .Ltr_sh_add
.Ltr_sh_near:
 ldd r18,Y+12
.Ltr_sh_add:
 std Y+20,r22
 std Y+21,r23
 std Y+22,r18
 add r22,r18
 adc r23,r1
 mov r24,r18
 ldi r18,80
 sub r18,r24
 std Y+23,r18
 TR_DEST 256
 rcall .Ltr_read
 ldd r18,Y+22
 tst r18
 breq .Ltr_bg_done
 TR_ADDRESS 20
 ldd r24,Y+23
 TR_DEST 256
 add r20,r24
 adc r21,r1
 rcall .Ltr_read
.Ltr_bg_done:
 ldd r24,Y+15
 subi r24,110
 cpi r24,46
 brlo .Ltr_actor
 rjmp .Ltr_write
.Ltr_actor:
 TR_ADDRESS 8
 movw r24,r22
 adiw r24,4
 std Y+8,r24
 std Y+9,r25
 TR_READ 384,4
 lds r24,po_storage+387
 std Y+21,r24
 tst r24
 brne 1f
 rjmp .Ltr_actor_done
1:
 lds r25,po_storage+386
 std Y+20,r25
 ldd r24,Y+12
 add r24,r25
 ldi r18,3
 mul r24,r18
 movw r22,r0
 clr r1
 tst r23
 brne 2f
 cpi r22,240
 brlo 3f
2: subi r22,240
3:
 mov r24,r22
 andi r24,1
 std Y+22,r24
 lsr r22
 std Y+24,r22
 ldd r18,Y+21
 ldi r25,3
 mul r18,r25
 mov r18,r0
 clr r1
 mov r25,r18
 inc r25
 lsr r25
 std Y+23,r25
 add r18,r24
 inc r18
 lsr r18
 std Y+25,r18
 lds r22,po_storage+384
 lds r23,po_storage+385
 mov r18,r25
 TR_DEST 128
 rcall .Ltr_read
 TR_ADDRESS 4
 ldd r24,Y+24
 add r22,r24
 adc r23,r1
 ldi r18,120
 sub r18,r24
 ldd r24,Y+25
 cp r18,r24
 brlo 1f
 mov r18,r24
1:
 std Y+26,r18
 TR_DEST 0
 rcall .Ltr_read
 ldd r18,Y+25
 ldd r24,Y+26
 sub r18,r24
 breq .Ltr_blend
 TR_ADDRESS 4
 TR_DEST 0
 add r20,r24
 adc r21,r1
 rcall .Ltr_read
.Ltr_blend:
 ldi r24,lo8(po_storage)
 ldi r25,hi8(po_storage)
 ldi r22,lo8(po_storage+128)
 ldi r23,hi8(po_storage+128)
 ldd r20,Y+23
 ldd r18,Y+22
 rcall CrowdBlend
 ldi r24,lo8(po_storage+256)
 ldi r25,hi8(po_storage+256)
 ldd r18,Y+20
 add r24,r18
 adc r25,r1
 ldi r22,lo8(po_storage)
 ldi r23,hi8(po_storage)
 ldd r20,Y+21
 ldd r18,Y+22
 rcall CrowdEncode
.Ltr_actor_done:
 ldd r24,Y+4
 ldd r25,Y+5
 subi r24,lo8(-120)
 sbci r25,hi8(-120)
 std Y+4,r24
 std Y+5,r25
.Ltr_write:
 TR_ADDRESS 13
 movw r24,r22
 subi r24,lo8(-80)
 sbci r25,hi8(-80)
 std Y+13,r24
 std Y+14,r25
 TR_DEST 256
 ldi r18,80
 ldi r24,1
 rcall CrowdWrite
 ldd r24,Y+15
 inc r24
 std Y+15,r24
 pop r29
 pop r28
 ret
.Ltr_read320:
 ldi r18,lo8(320)
 ldi r19,hi8(320)
 clr r24
 rjmp CrowdRead
.Ltr_read:
 clr r24
 clr r19
 rjmp CrowdRead
.size TrainingRow,.-TrainingRow
