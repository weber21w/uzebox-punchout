/* Exact NR52 lookup and extended Mac-occlusion guard. Original C remains the
 * oracle. State28, key7, selection7; no static work. Shared private frame40.
 * Required read failures unwind to the public epilogue; dictionary equality
 * uses soft reads so its caller retains the C error/fallback distinction. */
#include <avr/io.h>
.macro rl_need condition,target
 \condition .Lrl_ok_\@
 rjmp \target
.Lrl_ok_\@:
.endm
.macro rl_local low,high,offset
 movw \low,r28
 subi \low,lo8(-(\offset))
 sbci \high,hi8(-(\offset))
.endm
.section .text.PO_NativeRowLookup,"ax",@progbits
.global PO_NativeRowLookup_Find
.global PO_NativeRowExtended_Find
.type PO_NativeRowLookup_Find,@function
.type PO_NativeRowExtended_Find,@function
PO_NativeRowLookup_Find:
 ldi r26,0
 rjmp .Lrl_enter
PO_NativeRowExtended_Find:
 ldi r26,1
.Lrl_enter:
 .irp reg,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,28,29
 push r\reg
 .endr
 in r28,_SFR_IO_ADDR(SPL)
 in r29,_SFR_IO_ADDR(SPH)
 sbiw r28,40
 in r0,_SFR_IO_ADDR(SREG)
 cli
 out _SFR_IO_ADDR(SPH),r29
 out _SFR_IO_ADDR(SREG),r0
 out _SFR_IO_ADDR(SPL),r28
 std Y+40,r26
 movw r2,r24
 movw r4,r22
 movw r6,r20
 movw r8,r18
 movw r10,r16
 mov r0,r2
 or r0,r3
 rl_need brne,.Lrl_zero
 mov r0,r4
 or r0,r5
 rl_need brne,.Lrl_zero
 mov r0,r10
 or r0,r11
 rl_need brne,.Lrl_zero
 mov r0,r8
 or r0,r9
 breq .Lrl_key
 mov r0,r6
 or r0,r7
 rl_need brne,.Lrl_zero
.Lrl_key:
 movw r30,r4
 rl_local r26,r27,3
 ldi r18,7
.Lrl_copy_key:
 ld r19,Z+
 st X+,r19
 dec r18
 brne .Lrl_copy_key
 ldd r18,Y+40
 tst r18
 breq .Lrl_base
 ldd r18,Y+5
 ldd r19,Y+6
 cpi r18,215
 cpc r19,r1
 rl_need brlo,.Lrl_zero
 ldd r18,Y+3
 ldd r19,Y+4
 cpi r18,215
 cpc r19,r1
 brlo .Lrl_base
 rcall .Lrl_class_valid
 ldd r18,Y+5
 ldd r19,Y+6
 or r18,r19
 rl_need breq,.Lrl_zero
 rcall .Lrl_mac_origin
 ldd r18,Y+9
 tst r18
 rl_need breq,.Lrl_zero
 ldd r18,Y+7
 cpi r18,8
 rl_need brlo,.Lrl_zero
 mov r0,r8
 or r0,r9
 breq .Lrl_base
 rcall .Lrl_fg_header
 rcall .Lrl_width_mac
 sbrs r18,6
 rjmp .Lrl_zero
 andi r18,63
 rl_need brne,.Lrl_zero
 /* left = u8(mo*8) + 176 - fg[1], right = left + width*8. */
 mov r20,r18
 clr r21
 ldi r18,3
.Lrl_width_scale:
 lsl r20
 rol r21
 dec r18
 brne .Lrl_width_scale
 ldd r18,Y+8
 lsl r18
 lsl r18
 lsl r18
 ldi r19,0
 subi r18,lo8(-176)
 sbci r19,hi8(-176)
 movw r30,r6
 ldd r22,Z+1
 sub r18,r22
 sbc r19,r1
 std Y+34,r18
 std Y+35,r19
 add r18,r20
 adc r19,r21
 std Y+36,r18
 std Y+37,r19
 ldi r20,1
 rcall .Lrl_fg_loop
.Lrl_base:
 rcall .Lrl_class_valid
 ldd r18,Y+7
 cpi r18,8
 rl_need brlo,.Lrl_zero
 ldi r19,1
.Lrl_fine_bit:
 tst r18
 breq .Lrl_fine_done
 lsl r19
 dec r18
 rjmp .Lrl_fine_bit
.Lrl_fine_done:
 std Y+32,r19
 mov r0,r8
 or r0,r9
 breq .Lrl_widths
 rcall .Lrl_fg_header
 clr r20
 rcall .Lrl_fg_loop
.Lrl_widths:
 rcall .Lrl_width_mac
 std Y+10,r18
 rcall .Lrl_width_at
 ldd r18,Y+5
 ldd r19,Y+6
 add r22,r18
 adc r23,r19
 rcall .Lrl_byte
 std Y+11,r18
 ldd r18,Y+3
 ldd r19,Y+4
 or r18,r19
 breq .Lrl_no_mac
 ldd r18,Y+10
 sbrs r18,6
 rjmp .Lrl_zero
 rcall .Lrl_mac_origin
 rjmp .Lrl_ref
.Lrl_no_mac:
 ldd r18,Y+8
 tst r18
 rl_need breq,.Lrl_zero
.Lrl_ref:
 ldd r18,Y+5
 ldd r19,Y+6
 or r18,r19
 breq .Lrl_no_ref
 ldd r18,Y+11
 sbrs r18,7
 rjmp .Lrl_zero
 ldd r18,Y+9
 cpi r18,8
 brlo .Lrl_geometry
 subi r18,16
 cpi r18,17
 rl_need brlo,.Lrl_zero
 rjmp .Lrl_geometry
.Lrl_no_ref:
 ldd r18,Y+9
 tst r18
 rl_need breq,.Lrl_zero
.Lrl_geometry:
 ldd r18,Y+3
 ldd r19,Y+4
 or r18,r19
 breq .Lrl_ref_anchor
 ldd r18,Y+8
 std Y+13,r18
 ldd r20,Y+10
 andi r20,63
 ldd r22,Y+5
 ldd r23,Y+6
 or r22,r23
 breq .Lrl_relative_zero
 ldd r22,Y+9
 sub r22,r18
 rjmp .Lrl_relative_done
.Lrl_ref_anchor:
 ldd r18,Y+9
 std Y+13,r18
 clr r20
.Lrl_relative_zero:
 clr r22
.Lrl_relative_done:
 std Y+12,r22
 clr r21
 clr r23
 sbrc r22,7
 dec r23
 ldd r18,Y+5
 ldd r19,Y+6
 or r18,r19
 breq .Lrl_extent
 ldd r18,Y+11
 andi r18,63
 add r22,r18
 adc r23,r1
 rjmp .Lrl_max_extent
.Lrl_extent:
 clr r22
 clr r23
.Lrl_max_extent:
 cp r20,r22
 cpc r21,r23
 brge .Lrl_clip
 movw r20,r22
.Lrl_clip:
 ldi r18,28
 ldd r19,Y+13
 sub r18,r19
 sbc r19,r19
 cp r18,r20
 cpc r19,r21
 brge .Lrl_unclipped
 lsl r18
 lsl r18
 lsl r18
 rjmp .Lrl_clip_done
.Lrl_unclipped:
 ldi r18,255
.Lrl_clip_done:
 std Y+14,r18
 clr r14
 clr r15
 clr r16
 clr r17
 ldd r22,Y+3
 ldd r23,Y+4
 mov r0,r22
 or r0,r23
 brne .Lrl_root
 ldd r22,Y+5
 ldd r23,Y+6
.Lrl_root:
 lsl r22
 rol r23
 rcall .Lrl_word
 sbrs r23,7
 rjmp .Lrl_table
 ldd r18,Y+3
 ldd r19,Y+4
 or r18,r19
 breq .Lrl_direct_clip
 ldd r18,Y+5
 ldd r19,Y+6
 or r18,r19
 rl_need breq,.Lrl_zero
.Lrl_direct_clip:
 ldd r18,Y+14
 cpi r18,255
 rl_need breq,.Lrl_zero
 andi r23,127
 movw r14,r22
 rjmp .Lrl_exceptions
.Lrl_table:
 movw r12,r22
 mov r0,r12
 or r0,r13
 rl_need brne,.Lrl_exceptions
 rcall .Lrl_get
 tst r18
 rl_need brne,.Lrl_format
 std Y+16,r18
 std Y+15,r1
.Lrl_entry:
 rcall .Lrl_get
 mov r22,r18
 clr r23
 cpi r18,255
 brne .Lrl_other
 rcall .Lrl_get_word
.Lrl_other:
 std Y+18,r22
 std Y+19,r23
 rcall .Lrl_get
 std Y+20,r18
 andi r18,240
 rl_need breq,.Lrl_format
 movw r30,r2
 ldd r18,Z+14
 ldd r19,Z+15
 ldd r22,Y+18
 ldd r23,Y+19
 cp r18,r22
 cpc r19,r23
 rl_need brsh,.Lrl_format
 or r22,r23
 ldd r18,Y+20
 andi r18,1
 breq .Lrl_other_zero
 tst r22
 rl_need brne,.Lrl_format
 rjmp .Lrl_optional
.Lrl_other_zero:
 tst r22
 rl_need breq,.Lrl_format
.Lrl_optional:
 std Y+21,r1
 ldi r18,255
 std Y+22,r18
 std Y+23,r18
 std Y+26,r1
 std Y+27,r1
 ldd r18,Y+20
 sbrs r18,0
 rjmp .Lrl_edge
 rcall .Lrl_get
 std Y+21,r18
.Lrl_edge:
 ldd r18,Y+20
 sbrs r18,1
 rjmp .Lrl_origin
 rcall .Lrl_get
 std Y+22,r18
.Lrl_origin:
 ldd r18,Y+20
 sbrs r18,2
 rjmp .Lrl_vector
 rcall .Lrl_get
 std Y+23,r18
.Lrl_vector:
 rcall .Lrl_get_word
 std Y+24,r22
 std Y+25,r23
 ldd r18,Y+20
 sbrs r18,3
 rjmp .Lrl_entry_match
 rcall .Lrl_get_word
 std Y+26,r22
 std Y+27,r23
.Lrl_entry_match:
 clr r22
 clr r23
 ldd r18,Y+3
 ldd r19,Y+4
 or r18,r19
 breq .Lrl_match_other
 ldd r22,Y+5
 ldd r23,Y+6
.Lrl_match_other:
 ldd r18,Y+18
 ldd r19,Y+19
 cp r18,r22
 cpc r19,r23
 brne .Lrl_entry_next
 ldd r18,Y+21
 ldd r19,Y+12
 cp r18,r19
 brne .Lrl_entry_next
 ldd r18,Y+22
 ldd r19,Y+14
 cp r18,r19
 brne .Lrl_entry_next
 ldd r18,Y+23
 cpi r18,255
 breq .Lrl_found
 ldd r19,Y+13
 cp r18,r19
 brne .Lrl_entry_next
.Lrl_found:
 ldd r18,Y+15
 tst r18
 rl_need breq,.Lrl_format
 ldi r18,1
 std Y+15,r18
 ldd r14,Y+24
 ldd r15,Y+25
 ldd r16,Y+26
 ldd r17,Y+27
.Lrl_entry_next:
 ldd r18,Y+16
 dec r18
 std Y+16,r18
 rl_need breq,.Lrl_entry
.Lrl_exceptions:
 mov r0,r16
 or r0,r17
 rl_need brne,.Lrl_vector_start
 mov r0,r8
 or r0,r9
 rl_need brne,.Lrl_vector_start
 movw r12,r16
 rcall .Lrl_get
 tst r18
 rl_need brne,.Lrl_format
 std Y+16,r18
.Lrl_exception:
 rcall .Lrl_get
 std Y+18,r18
 rcall .Lrl_get
 std Y+19,r18
 rcall .Lrl_get
 std Y+20,r18
 rcall .Lrl_get
 std Y+21,r18
 rcall .Lrl_payload_valid
 ldd r18,Y+19
 ldd r19,Y+13
 cp r18,r19
 brne .Lrl_exception_next
 ldd r18,Y+20
 ldd r19,Y+32
 and r18,r19
 breq .Lrl_exception_next
 rcall .Lrl_fg_equal
 tst r24
 rl_need breq,.Lrl_selected
 movw r30,r2
 ldd r18,Z+27
 tst r18
 rl_need breq,.Lrl_zero
.Lrl_exception_next:
 ldd r18,Y+21
 add r12,r18
 adc r13,r1
 ldd r18,Y+16
 dec r18
 std Y+16,r18
 rl_need breq,.Lrl_exception
.Lrl_vector_start:
 mov r0,r14
 or r0,r15
 rl_need brne,.Lrl_zero
 ldi r18,255
 ldi r19,127
 cp r14,r18
 cpc r15,r19
 brne .Lrl_tag
 std Y+22,r1
 std Y+23,r1
 std Y+24,r1
 ldi r18,8
 std Y+25,r18
 ldd r18,Y+7
 std Y+26,r18
 ldi r18,255
 std Y+27,r18
 ldi r18,1
 std Y+28,r18
 rjmp .Lrl_publish
.Lrl_tag:
 movw r12,r14
 rcall .Lrl_get
 mov r19,r18
 andi r18,63
 std Y+21,r18
 swap r19
 lsr r19
 lsr r19
 andi r19,3
 std Y+18,r19
 cpi r18,63
 brne .Lrl_masks
 rcall .Lrl_get
 std Y+21,r18
.Lrl_masks:
 ldi r18,255
 std Y+20,r18
 ldd r19,Y+18
 cpi r19,2
 brsh .Lrl_read_masks
 tst r19
 brne .Lrl_empty
 clr r18
 rjmp .Lrl_empty
.Lrl_read_masks:
 cpi r19,2
 breq .Lrl_read_empty
 rcall .Lrl_get
 std Y+20,r18
.Lrl_read_empty:
 rcall .Lrl_get
.Lrl_empty:
 std Y+19,r18
 ldd r19,Y+20
 tst r19
 rl_need brne,.Lrl_format
 com r19
 and r19,r18
 rl_need breq,.Lrl_format
 ldd r19,Y+32
 ldd r18,Y+20
 and r18,r19
 rl_need brne,.Lrl_zero
 mov r0,r8
 or r0,r9
 breq .Lrl_selected
 ldd r18,Y+19
 and r18,r19
 rl_need breq,.Lrl_zero
.Lrl_selected:
 rcall .Lrl_payload_valid
 ldd r18,Y+20
 ldd r19,Y+32
 and r18,r19
 rl_need brne,.Lrl_zero
 std Y+22,r12
 std Y+23,r13
 ldd r18,Y+21
 std Y+24,r18
 ldd r18,Y+20
 std Y+27,r18
 rcall .Lrl_bits
 std Y+25,r24
 ldd r18,Y+32
 dec r18
 ldd r19,Y+20
 and r18,r19
 rcall .Lrl_bits
 std Y+26,r24
 std Y+28,r1
.Lrl_publish:
 rl_local r30,r31,22
 movw r26,r10
 ldi r18,7
.Lrl_publish_loop:
 ld r19,Z+
 st X+,r19
 dec r18
 brne .Lrl_publish_loop
 ldi r24,1
 rjmp .Lrl_return

/* All lookup public failures leave the selection untouched. */
.Lrl_format:
 movw r30,r2
 ldi r18,1
 std Z+27,r18
.Lrl_zero:
 clr r24
.Lrl_return:
 /* Y fixes the original frame, intentionally discarding private helper
  * return addresses on a required-read/validation failure. */
 adiw r28,40
 in r0,_SFR_IO_ADDR(SREG)
 cli
 out _SFR_IO_ADDR(SPH),r29
 out _SFR_IO_ADDR(SREG),r0
 out _SFR_IO_ADDR(SPL),r28
 .irp reg,29,28,17,16,15,14,13,12,11,10,9,8,7,6,5,4,3,2
 pop r\reg
 .endr
 ret

.Lrl_class_valid:
 movw r30,r2
 ldd r18,Z+14
 ldd r19,Z+15
 ldd r22,Y+3
 ldd r23,Y+4
 cp r18,r22
 cpc r19,r23
 rl_need brsh,.Lrl_zero
 ldd r22,Y+5
 ldd r23,Y+6
 cp r18,r22
 cpc r19,r23
 rl_need brsh,.Lrl_zero
 ret
.Lrl_mac_origin:
 ldd r18,Y+8
 subi r18,9
 cpi r18,8
 rl_need brlo,.Lrl_zero
 ret
.Lrl_fg_header:
 ldi r18,7
 cp r8,r18
 cpc r9,r1
 rl_need brsh,.Lrl_zero
 ldi r18,lo8(308)
 ldi r19,hi8(308)
 cp r8,r18
 cpc r9,r19
 rl_need brlo,.Lrl_zero
 movw r18,r8
 subi r18,2
 sbci r19,0
.Lrl_fg_mod:
 subi r18,5
 sbci r19,0
 brcc .Lrl_fg_mod
 subi r18,lo8(-5)
 sbci r19,hi8(-5)
 or r18,r19
 rl_need breq,.Lrl_zero
 movw r30,r2
 ldd r18,Z+23
 movw r30,r6
 ld r19,Z
 cp r18,r19
 rl_need breq,.Lrl_zero
 ret
.Lrl_fg_loop:
 movw r26,r6
 adiw r26,2
 movw r24,r8
 sbiw r24,2
.Lrl_sprite:
 ld r18,X+
 cpi r18,32
 rl_need brlo,.Lrl_zero
 adiw r26,1
 ld r18,X+
 cpi r18,8
 rl_need brlo,.Lrl_zero
 ld r19,X+
 mov r18,r19
 andi r18,28
 rl_need breq,.Lrl_zero
 ld r18,X+
 cpi r18,9
 rl_need brsh,.Lrl_zero
 cpi r18,240
 rl_need brlo,.Lrl_zero
 tst r20
 breq .Lrl_sprite_next
 sbrc r19,5
 rjmp .Lrl_sprite_next
 mov r22,r18
 clr r23
 subi r22,16
 sbci r23,0
 ldd r18,Y+36
 ldd r19,Y+37
 cp r22,r18
 cpc r23,r19
 brge .Lrl_sprite_next
 subi r22,lo8(-8)
 sbci r23,hi8(-8)
 ldd r18,Y+34
 ldd r19,Y+35
 cp r18,r22
 cpc r19,r23
 rl_need brge,.Lrl_zero
.Lrl_sprite_next:
 sbiw r24,5
 rl_need breq,.Lrl_sprite
 ret
.Lrl_width_at:
 movw r30,r2
 ldd r22,Z+14
 ldd r23,Z+15
 subi r22,lo8(-1)
 sbci r23,hi8(-1)
 lsl r22
 rol r23
 ret
.Lrl_width_mac:
 rcall .Lrl_width_at
 ldd r18,Y+3
 ldd r19,Y+4
 add r22,r18
 adc r23,r19
 rjmp .Lrl_byte
.Lrl_payload_valid:
 ldd r18,Y+20
 tst r18
 rl_need brne,.Lrl_format
 ldd r18,Y+21
 tst r18
 rl_need brne,.Lrl_format
 movw r30,r2
 ldd r22,Z+12
 ldd r23,Z+13
 cp r12,r22
 cpc r13,r23
 rl_need brlo,.Lrl_format
 sub r22,r12
 sbc r23,r13
 cp r22,r18
 cpc r23,r1
 rl_need brsh,.Lrl_format
 ret
.Lrl_bits:
 clr r24
.Lrl_bits_loop:
 tst r18
 breq .Lrl_bits_end
 lsr r18
 adc r24,r1
 rjmp .Lrl_bits_loop
.Lrl_bits_end:
 ret
/* Preserves operand address22:23, caller-owned input/state and low registers.
 * r4:5 is private IO-address storage after the initial seven-byte key copy. */
.Lrl_byte_soft:
 movw r4,r22
 movw r24,r2
 rl_local r20,r21,1
 call PO_NativeRowStorage_Read
 movw r22,r4
 ldd r18,Y+1
 tst r24
 ret
.Lrl_byte:
 rcall .Lrl_byte_soft
 rl_need brne,.Lrl_zero
 ret
.Lrl_word_soft:
 rcall .Lrl_byte_soft
 breq .Lrl_word_end
 std Y+2,r18
 subi r22,lo8(-1)
 sbci r23,hi8(-1)
 rcall .Lrl_byte_soft
 breq .Lrl_word_end
 mov r23,r18
 ldd r22,Y+2
.Lrl_word_end:
 ret
.Lrl_word:
 rcall .Lrl_word_soft
 tst r24
 rl_need brne,.Lrl_zero
 ret
.Lrl_get:
 movw r22,r12
 rcall .Lrl_byte
 ldi r19,1
 add r12,r19
 adc r13,r1
 ret
.Lrl_get_word:
 movw r22,r12
 rcall .Lrl_word
 ldi r19,2
 add r12,r19
 adc r13,r1
 ret
.Lrl_fg_equal:
 ldd r22,Y+18
 tst r22
 rl_need brne,.Lrl_format
 movw r30,r2
 ldd r18,Z+24
 cp r18,r22
 rl_need brsh,.Lrl_format
 lsl r22
 clr r23
 rol r23
 ldd r18,Z+16
 ldd r19,Z+17
 add r22,r18
 adc r23,r19
 rcall .Lrl_word_soft
 tst r24
 breq .Lrl_fg_false
 rcall .Lrl_byte_soft
 breq .Lrl_fg_false
 cpi r18,6
 rl_need brsh,.Lrl_format
 mov r19,r18
 dec r19
.Lrl_dict_mod:
 subi r19,5
 brcc .Lrl_dict_mod
 subi r19,lo8(-5)
 tst r19
 rl_need breq,.Lrl_format
 movw r30,r2
 ldd r20,Z+12
 ldd r21,Z+13
 cp r22,r20
 cpc r23,r21
 rl_need brlo,.Lrl_format
 sub r20,r22
 sbc r21,r23
 mov r19,r18
 inc r19
 cp r20,r19
 cpc r21,r1
 rl_need brsh,.Lrl_format
 movw r20,r8
 subi r20,1
 sbci r21,0
 cp r18,r20
 cpc r1,r21
 brne .Lrl_fg_false
 std Y+34,r18
 std Y+35,r1
 subi r22,lo8(-1)
 sbci r23,hi8(-1)
.Lrl_fg_equal_loop:
 rcall .Lrl_byte_soft
 breq .Lrl_fg_false
 movw r30,r6
 ldd r19,Y+35
 inc r19
 add r30,r19
 adc r31,r1
 ld r19,Z
 cp r18,r19
 brne .Lrl_fg_false
 ldd r19,Y+35
 inc r19
 std Y+35,r19
 ldd r18,Y+34
 cp r19,r18
 breq .Lrl_fg_true
 subi r22,lo8(-1)
 sbci r23,hi8(-1)
 rjmp .Lrl_fg_equal_loop
.Lrl_fg_true:
 ldi r24,1
 ret
.Lrl_fg_false:
 clr r24
 ret
.size PO_NativeRowLookup_Find,.-PO_NativeRowLookup_Find
