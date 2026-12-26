/* Two-page scene stream cache. Returns r24; only call-clobbered registers
 * change. po_anim is a 24-bit byte address. ahead==2 fills both pages once;
 * ahead==1 retains the prefetched page before refilling the second page.
 *
 * scene_read/CrowdRead preserve Z=count through epoch retries, according to
 * the local kernel's explicit SPI ABI. Reuse its high byte to advance by
 * 256/512 without an extra saved register. No interrupts are masked here.
 */
.section .text.anim_raw,"ax",@progbits
.global anim_raw
.type anim_raw,@function
anim_raw:
 lds r24,po_anim_index
 tst r24
 brne .Lanim_cached
 lds r24,po_anim_ahead
 cpi r24,2
 brne .Lanim_single
 ldi r24,1
 sts po_anim_ahead,r24
 ldi r20,lo8(po_storage)
 ldi r21,hi8(po_storage)
 ldi r19,2
 rjmp .Lanim_refill
.Lanim_single:
 tst r24
 breq .Lanim_single_target
 ldi r24,lo8(po_storage)
 ldi r25,hi8(po_storage)
 ldi r22,lo8(po_storage+256)
 ldi r23,hi8(po_storage+256)
 ldi r20,0
 ldi r21,1
 call memcpy
.Lanim_single_target:
 ldi r20,lo8(po_storage)
 ldi r21,hi8(po_storage)
 lds r24,po_anim_ahead
 add r21,r24
 ldi r19,1
.Lanim_refill:
 clr r18
 lds r22,po_anim
 lds r23,po_anim+1
 lds r24,po_anim+2
 clr r25
 call scene_read
 lds r24,po_anim+1
 add r24,r31
 sts po_anim+1,r24
 lds r24,po_anim+2
 adc r24,r1
 sts po_anim+2,r24
.Lanim_cached:
 lds r30,po_anim_index
 mov r24,r30
 inc r24
 sts po_anim_index,r24
 clr r31
 subi r30,lo8(-(po_storage))
 sbci r31,hi8(-(po_storage))
 ld r24,Z
 ret
.size anim_raw,.-anim_raw

/* source:r25:r24, history:r23:r22, window:r21:r20. No callee-saved
 * registers or interrupt masks. The upper source byte is known directly;
 * avoid a 24-bit add of scene_base and repeated tests of the window. */
.section .text.inflate_start,"ax",@progbits
.global inflate_start
.type inflate_start,@function
inflate_start:
 sts po_anim,r24
 sts po_anim+1,r25
 sts po_anim_start,r22
 sts po_anim_start+1,r23
 sts po_anim_index,r1
 ldi r30,lo8(po_lines+256)
 ldi r31,hi8(po_lines+256)
 std Z+1,r1
 std Z+3,r1
 std Z+4,r1
 std Z+7,r22
 std Z+8,r23
 std Z+9,r20
 std Z+10,r21
 std Z+11,r22
 std Z+12,r23
 std Z+18,r1
 std Z+19,r1
 clr r18
 ldi r19,1
 clr r24
 or r20,r21
 breq .Linflate_linear
 lds r19,po_scene_bank
 mov r24,r19
 inc r24
 rjmp .Linflate_initialized
.Linflate_linear:
 ldi r18,2
.Linflate_initialized:
 std Z+13,r24
 sts po_anim+2,r19
 sts po_anim_ahead,r18
 ret
.size inflate_start,.-inflate_start

/* Raw scene assets are in bank 0 for display banks 0/1, or bank 2 for
 * bank-2 coaching. Tail-call the existing epoch-safe reader without creating
 * 32-bit temporaries in the large scene dispatcher. */
.section .text.scene_payload,"ax",@progbits
.global scene_payload
.type scene_payload,@function
scene_payload:
 mov r18,r20
 clr r19
 movw r20,r22
 movw r22,r24
 lds r24,po_scene_bank
 andi r24,2
 clr r25
 jmp scene_read
.size scene_payload,.-scene_payload
