/* CF01 exact transaction backend. State12/config32/work448 and original IO
 * ordering. Owned disjoint spans; same lifetime/writer contract as reference.
 * Common frame63, saved2..17/Y; Init uses a private12B state until commit.
 */
#include <avr/io.h>
.macro cf_require condition,target
 \condition .Lcf_required_\@
 rjmp \target
.Lcf_required_\@:
.endm
.macro cf_local low,high,offset
 movw \low,r28
 subi \low,lo8(-(\offset))
 sbci \high,hi8(-(\offset))
.endm
.macro cf_at offset
 ldi r18,lo8(\offset)
 ldi r19,hi8(\offset)
 rcall .Lcf_address
.endm
.macro cf_cfg_at offset
 movw r30,r4
 ldd r22,Z+\offset
 ldd r23,Z+(\offset+1)
 ldd r24,Z+(\offset+2)
 clr r25
.endm
.section .text.PO_NativeFieldReuse,"ax",@progbits
.global PO_NativeFieldReuseReference_Init
.global PO_NativeFieldReuseReference_Probe
.global PO_NativeFieldReuseReference_Prepare
.global PO_NativeFieldReuseReference_Commit
.type PO_NativeFieldReuseReference_Init,@function
.type PO_NativeFieldReuseReference_Probe,@function
.type PO_NativeFieldReuseReference_Prepare,@function
.type PO_NativeFieldReuseReference_Commit,@function
PO_NativeFieldReuseReference_Init:
 ldi r26,0
 rjmp .Lcf_enter
PO_NativeFieldReuseReference_Probe:
 ldi r26,1
 rjmp .Lcf_enter
PO_NativeFieldReuseReference_Prepare:
 ldi r26,2
 rjmp .Lcf_enter
PO_NativeFieldReuseReference_Commit:
 ldi r26,3
.Lcf_enter:
 mov r0,r24
 or r0,r25
 brne 1f
 clr r24
 ret
1:
 .irp reg,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,28,29
 push r\reg
 .endr
 in r28,_SFR_IO_ADDR(SPL)
 in r29,_SFR_IO_ADDR(SPH)
 sbiw r28,63
 in r0,_SFR_IO_ADDR(SREG)
 cli
 out _SFR_IO_ADDR(SPH),r29
 out _SFR_IO_ADDR(SREG),r0
 out _SFR_IO_ADDR(SPL),r28
 std Y+46,r26
 movw r2,r24
 movw r4,r22
 movw r6,r20
 movw r8,r18
 movw r10,r16
 tst r26
 brne 1f
 movw r10,r2
 rjmp .Lcf_init
1:
 cpi r26,3
 brne 1f
 movw r10,r6
1:
 mov r0,r4
 or r0,r5
 cf_require brne,.Lcf_zero
 mov r0,r6
 or r0,r7
 cf_require brne,.Lcf_zero
 mov r0,r8
 or r0,r9
 cf_require brne,.Lcf_zero
 cpi r26,2
 breq 1f
 mov r0,r10
 or r0,r11
 cf_require brne,.Lcf_zero
1:
 cpi r26,3
 cf_require brne,.Lcf_commit_enter
 /* start(): prior error forces MISS only on Probe, never skips validation. */
 movw r30,r2
 ldd r18,Z+8
 std Y+47,r18
 std Z+8,r1
 std Z+9,r1
 lds r18,po_epoch
 std Z+7,r18
 movw r26,r4
 adiw r26,9
 ld r18,X
 std Z+11,r18
 ldi r19,1
 eor r18,r19
 std Z+10,r18
 rcall .Lcf_valid
 tst r24
 cf_require brne,.Lcf_format
 rcall .Lcf_active
 tst r0
 cf_require brne,.Lcf_window
 rcall .Lcf_slot
 ldd r18,Y+46
 cpi r18,2
 cf_require brne,.Lcf_prepare
 ldd r18,Y+47
 tst r18
 cf_require breq,.Lcf_miss
 rjmp .Lcf_probe
.Lcf_commit_enter:
 movw r30,r2
 ldd r18,Z+9
 cpi r18,2
 cf_require breq,.Lcf_phase
 ldd r18,Z+11
 movw r26,r4
 adiw r26,9
 ld r19,X
 cp r18,r19
 cf_require breq,.Lcf_phase
 rcall .Lcf_valid
 tst r24
 cf_require brne,.Lcf_format
 movw r24,r10
 rcall .Lcf_field_valid
 tst r24
 cf_require brne,.Lcf_format
 rcall .Lcf_slot
 cf_at 5
 movw r20,r8
 ldi r18,32
 rcall .Lcf_read
 movw r24,r8
 movw r22,r4
 ldi r20,32
 clr r21
 rcall .Lcf_equal
 tst r24
 cf_require brne,.Lcf_format
 rjmp .Lcf_dirty

.Lcf_probe:
 cf_at 0
 cf_local r20,r21,1
 ldi r18,37
 rcall .Lcf_read
 rcall .Lcf_magic_valid
 tst r24
 cf_require brne,.Lcf_format
 ldd r18,Y+5
 cpi r18,2
 cf_require brlo,.Lcf_format
 tst r18
 cf_require brne,.Lcf_miss
 cf_local r24,r25,6
 movw r22,r4
 ldi r20,32
 clr r21
 rcall .Lcf_equal
 tst r24
 cf_require brne,.Lcf_miss
 cf_local r24,r25,6
 ldi r22,32
 clr r23
 rcall .Lcf_sum
 movw r16,r24
 cf_at 37
 movw r20,r8
 ldi r18,128
 rcall .Lcf_read
 cf_at 165
 movw r20,r8
 subi r20,lo8(-128)
 sbci r21,hi8(-128)
 ldi r18,128
 rcall .Lcf_read
 movw r24,r8
 movw r22,r6
 clr r20
 ldi r21,1
 rcall .Lcf_equal
 tst r24
 cf_require brne,.Lcf_miss
 movw r24,r8
 clr r22
 ldi r23,1
 rcall .Lcf_sum
 add r16,r24
 adc r17,r25
 cf_at 293
 movw r20,r8
 ldi r18,211
 rcall .Lcf_read
 rcall .Lcf_shadow_address
 movw r20,r8
 subi r20,lo8(-211)
 sbci r21,hi8(-211)
 ldi r18,211
 rcall .Lcf_read
 movw r24,r8
 movw r22,r8
 subi r22,lo8(-211)
 sbci r23,hi8(-211)
 ldi r20,211
 clr r21
 rcall .Lcf_equal
 tst r24
 cf_require brne,.Lcf_miss
 movw r24,r8
 ldi r22,211
 clr r23
 rcall .Lcf_sum
 add r16,r24
 adc r17,r25
 cf_at 504
 cf_local r20,r21,38
 ldi r18,8
 rcall .Lcf_read
 ldd r18,Y+38
 ldd r19,Y+39
 cp r16,r18
 cpc r17,r19
 cf_require breq,.Lcf_format
 cf_local r24,r25,40
 rcall .Lcf_field_valid
 tst r24
 cf_require brne,.Lcf_format
 cf_local r24,r25,40
 rcall .Lcf_field_sum
 ldd r18,Y+44
 ldd r19,Y+45
 cp r24,r18
 cpc r25,r19
 cf_require breq,.Lcf_format
.Lcf_dirty:
 cf_cfg_at 20
 cf_local r20,r21,1
 ldi r18,1
 rcall .Lcf_read
 ldd r18,Y+1
 ldd r19,Y+46
 cpi r19,3
 breq 1f
 cpi r18,2
 cf_require brlo,.Lcf_format
 tst r18
 cf_require breq,.Lcf_miss
 rjmp .Lcf_tags_read
1:
 tst r18
 cf_require breq,.Lcf_format
.Lcf_tags_read:
 clr r6
 clr r7
 ldi r18,3
 std Y+48,r18
.Lcf_tags_read_loop:
 cf_cfg_at 17
 add r22,r6
 adc r23,r7
 adc r24,r1
 adc r25,r1
 movw r20,r8
 add r20,r6
 adc r21,r7
 rcall .Lcf_chunk_size
 rcall .Lcf_read
 rcall .Lcf_chunk_next
 brne .Lcf_tags_read_loop
 rcall .Lcf_tags_valid
 tst r24
 cf_require brne,.Lcf_format
 ldd r18,Y+46
 cpi r18,3
 cf_require brne,.Lcf_commit_tags
 clr r6
 clr r7
 ldi r18,3
 std Y+48,r18
.Lcf_tags_compare:
 cf_at 512
 add r22,r6
 adc r23,r7
 adc r24,r1
 adc r25,r1
 movw r20,r8
 subi r20,lo8(-288)
 sbci r21,hi8(-288)
 rcall .Lcf_chunk_size
 rcall .Lcf_read
 movw r24,r8
 add r24,r6
 adc r25,r7
 movw r22,r8
 subi r22,lo8(-288)
 sbci r23,hi8(-288)
 rcall .Lcf_chunk_size
 mov r20,r18
 clr r21
 rcall .Lcf_equal
 tst r24
 cf_require brne,.Lcf_miss
 rcall .Lcf_chunk_next
 brne .Lcf_tags_compare
 cf_at 800
 cf_local r20,r21,1
 ldi r18,2
 rcall .Lcf_read
 movw r24,r8
 ldi r22,32
 ldi r23,1
 rcall .Lcf_sum
 ldd r18,Y+1
 ldd r19,Y+2
 cp r24,r18
 cpc r25,r19
 cf_require breq,.Lcf_format
 rcall .Lcf_active
 tst r0
 cf_require brne,.Lcf_window
 cf_local r30,r31,40
 movw r26,r10
 .rept 4
 ld r18,Z+
 st X+,r18
 .endr
 movw r30,r2
 ldi r18,1
 std Z+9,r18
 ldi r24,2
 rjmp .Lcf_return

.Lcf_prepare:
 rcall .Lcf_magic
 cf_at 0
 cf_local r20,r21,1
 ldi r18,5
 rcall .Lcf_write
 cf_at 5
 movw r20,r4
 ldi r18,32
 rcall .Lcf_write
 cf_at 37
 movw r20,r6
 ldi r18,128
 rcall .Lcf_write
 cf_at 165
 movw r20,r6
 subi r20,lo8(-128)
 sbci r21,hi8(-128)
 ldi r18,128
 rcall .Lcf_write
 rcall .Lcf_shadow_address
 movw r20,r8
 ldi r18,211
 rcall .Lcf_read
 cf_at 293
 movw r20,r8
 ldi r18,211
 rcall .Lcf_write
 movw r24,r4
 ldi r22,32
 clr r23
 rcall .Lcf_sum
 movw r16,r24
 movw r24,r6
 clr r22
 ldi r23,1
 rcall .Lcf_sum
 add r16,r24
 adc r17,r25
 movw r24,r8
 ldi r22,211
 clr r23
 rcall .Lcf_sum
 add r16,r24
 adc r17,r25
 std Y+1,r16
 std Y+2,r17
 cf_at 504
 cf_local r20,r21,1
 ldi r18,2
 rcall .Lcf_write
 ldi r18,2
 rjmp .Lcf_success_phase

.Lcf_commit_tags:
 movw r24,r8
 ldi r22,32
 ldi r23,1
 rcall .Lcf_sum
 std Y+1,r24
 std Y+2,r25
 clr r6
 clr r7
 ldi r18,3
 std Y+48,r18
.Lcf_tags_write_loop:
 cf_at 512
 add r22,r6
 adc r23,r7
 adc r24,r1
 adc r25,r1
 movw r20,r8
 add r20,r6
 adc r21,r7
 rcall .Lcf_chunk_size
 rcall .Lcf_write
 rcall .Lcf_chunk_next
 brne .Lcf_tags_write_loop
 cf_at 800
 cf_local r20,r21,1
 ldi r18,2
 rcall .Lcf_write
 cf_at 506
 movw r20,r10
 ldi r18,4
 rcall .Lcf_write
 movw r24,r10
 rcall .Lcf_field_sum
 std Y+1,r24
 std Y+2,r25
 cf_at 510
 cf_local r20,r21,1
 ldi r18,2
 rcall .Lcf_write
 ldi r18,1
 std Y+1,r18
 cf_at 4
 cf_local r20,r21,1
 ldi r18,1
 rcall .Lcf_write
 ldi r18,3
.Lcf_success_phase:
 movw r30,r2
 std Z+9,r18
 ldi r24,1
 rjmp .Lcf_return

.Lcf_init:
 mov r18,r4
 cpi r18,14
 cf_require brlo,.Lcf_zero
 /* Local state48..59; output pointer10 is untouched until all IO passes. */
 cf_local r26,r27,48
 ldi r18,12
1:
 st X+,r1
 dec r18
 brne 1b
 std Y+52,r6
 std Y+53,r7
 std Y+54,r4
 lds r18,po_epoch
 std Y+55,r18
 lds r18,po_native_source_front
 std Y+58,r18
 movw r2,r28
 ldi r18,48
 add r2,r18
 adc r3,r1
 ldi r22,lo8(130464)
 ldi r23,hi8(130464)
 ldi r24,1
 clr r25
 cf_local r20,r21,1
 ldi r18,24
 rcall .Lcf_read
 rcall .Lcf_magic_valid
 tst r24
 cf_require brne,.Lcf_zero
 ldd r18,Y+5
 cp r18,r4
 cf_require breq,.Lcf_zero
 ldd r18,Y+6
 cpi r18,2
 cf_require breq,.Lcf_zero
 ldd r18,Y+7
 cpi r18,1
 cf_require breq,.Lcf_zero
 ldd r18,Y+8
 tst r18
 cf_require breq,.Lcf_zero
 ldd r18,Y+12
 cpi r18,128
 cf_require breq,.Lcf_zero
 ldd r18,Y+13
 cpi r18,6
 cf_require breq,.Lcf_zero
 ldd r18,Y+14
 cpi r18,64
 cf_require breq,.Lcf_zero
 ldd r18,Y+15
 cpi r18,3
 cf_require breq,.Lcf_zero
 ldd r18,Y+16
 cpi r18,1
 cf_require breq,.Lcf_zero
 ldd r18,Y+20
 cpi r18,127
 cf_require breq,.Lcf_zero
 ldd r18,Y+21
 cpi r18,249
 cf_require breq,.Lcf_zero
 ldd r18,Y+24
 tst r18
 cf_require breq,.Lcf_zero
 cf_local r26,r27,1
 ldi r22,21
 rcall .Lcf_crc
 ldd r18,Y+22
 ldd r19,Y+23
 cp r24,r18
 cpc r25,r19
 cf_require breq,.Lcf_zero
 cf_local r26,r27,9
 cf_local r30,r31,17
 ldi r20,3
1:
 ld r18,X+
 ld r19,Z+
 eor r18,r19
 cpi r18,255
 cf_require breq,.Lcf_zero
 dec r20
 brne 1b
 ldd r22,Y+9
 ldd r23,Y+10
 ldd r24,Y+11
 clr r25
 std Y+48,r22
 std Y+49,r23
 std Y+50,r24
 ldi r20,128
 ldi r21,6
 rcall .Lcf_range
 tst r0
 cf_require brne,.Lcf_zero
 /* With range/single-bank proved, directory overlap only occurs in bank1
  * when base>128800 (63264 within its bank). */
 tst r24
 breq 1f
 ldi r18,lo8(63265)
 ldi r19,hi8(63265)
 cp r22,r18
 cpc r23,r19
 cf_require brlo,.Lcf_zero
1:
 rcall .Lcf_slot
 rcall .Lcf_magic
 cf_at 0
 cf_local r20,r21,1
 ldi r18,5
 rcall .Lcf_write
 cf_at 832
 cf_local r20,r21,1
 ldi r18,5
 rcall .Lcf_write
 movw r26,r2
 movw r30,r10
 ldi r18,12
1:
 ld r19,X+
 st Z+,r19
 dec r18
 brne 1b
 ldi r24,1
 rjmp .Lcf_return

/* Full scalar/range/overlap validation, exactly the portable valid(). */
.Lcf_valid:
 movw r30,r4
 ld r18,Z
 movw r26,r2
 adiw r26,6
 ld r19,X
 cp r18,r19
 cf_require breq,.Lcf_invalid
 ldd r18,Z+7
 sbiw r26,2
 ld r19,X+
 cp r18,r19
 cf_require breq,.Lcf_invalid
 ldd r18,Z+8
 ld r19,X
 cp r18,r19
 cf_require breq,.Lcf_invalid
 ldd r18,Z+1
 cpi r18,8
 breq 1f
 cpi r18,16
 cf_require breq,.Lcf_invalid
1:
 ldd r18,Z+2
 cpi r18,32
 cf_require brlo,.Lcf_invalid
 ldd r18,Z+3
 cpi r18,4
 cf_require brlo,.Lcf_invalid
 ldd r18,Z+6
 cpi r18,2
 cf_require brlo,.Lcf_invalid
 ldd r18,Z+9
 cpi r18,2
 cf_require brlo,.Lcf_invalid
 ldd r18,Z+11
 cpi r18,2
 cf_require brlo,.Lcf_invalid
 ldi r19,49
 tst r18
 breq 1f
 ldi r19,65
1:
 ldd r18,Z+10
 cp r18,r19
 cf_require brlo,.Lcf_invalid
 ldd r18,Z+23
 ldd r19,Z+24
 mov r0,r18
 or r0,r19
 cf_require brne,.Lcf_invalid
 cpi r19,128
 cf_require brlo,.Lcf_invalid
 ldd r20,Z+25
 ldd r21,Z+26
 cp r20,r18
 cpc r21,r19
 cf_require brlo,.Lcf_invalid
 ldd r18,Z+27
 ldd r19,Z+28
 mov r0,r18
 or r0,r19
 cf_require brne,.Lcf_invalid
 cpi r19,64
 cf_require brlo,.Lcf_invalid
 std Y+49,r1
.Lcf_span_loop:
 ldd r18,Y+49
 rcall .Lcf_span
 rcall .Lcf_range
 tst r0
 cf_require brne,.Lcf_invalid
 movw r12,r22
 movw r14,r24
 std Y+51,r20
 std Y+52,r21
 movw r30,r2
 ld r22,Z
 ldd r23,Z+1
 ldd r24,Z+2
 ldd r25,Z+3
 ldi r20,128
 ldi r21,6
 rcall .Lcf_overlap
 tst r24
 cf_require breq,.Lcf_invalid
 ldi r22,lo8(130464)
 ldi r23,hi8(130464)
 ldi r24,1
 clr r25
 ldi r20,24
 clr r21
 rcall .Lcf_overlap
 tst r24
 cf_require breq,.Lcf_invalid
 std Y+50,r1
.Lcf_prior_loop:
 ldd r18,Y+50
 ldd r19,Y+49
 cp r18,r19
 breq .Lcf_span_next
 rcall .Lcf_span
 rcall .Lcf_overlap
 tst r24
 cf_require breq,.Lcf_invalid
 ldd r18,Y+50
 inc r18
 std Y+50,r18
 rjmp .Lcf_prior_loop
.Lcf_span_next:
 ldd r18,Y+49
 inc r18
 std Y+49,r18
 cpi r18,5
 cf_require brsh,.Lcf_span_loop
 ldi r24,1
 ret
.Lcf_invalid:
 clr r24
 ret
/* span index18 -> address22..25, length20:21; no change to current12..15. */
.Lcf_span:
 mov r19,r18
 ldi r30,lo8(.Lcf_offsets)
 ldi r31,hi8(.Lcf_offsets)
 add r30,r18
 adc r31,r1
 lpm r18,Z
 movw r30,r4
 add r30,r18
 adc r31,r1
 ld r22,Z+
 ld r23,Z+
 clr r25
 tst r19
 breq 1f
 ld r24,Z
 rjmp 2f
1:
 ldi r24,1
2:
 lsl r19
 ldi r30,lo8(.Lcf_sizes)
 ldi r31,hi8(.Lcf_sizes)
 add r30,r19
 adc r31,r1
 lpm r20,Z+
 lpm r21,Z
 ret
/* No wrapped addition within each validated source span. Return boolean r0,
 * preserving address/count; scratch18/19/X only. */
.Lcf_range:
 mov r0,r20
 or r0,r21
 breq .Lcf_range_bad
 tst r25
 brne .Lcf_range_bad
 cpi r24,2
 brsh .Lcf_range_bad
 movw r26,r22
 add r26,r20
 adc r27,r21
 brcc .Lcf_range_ok
 mov r0,r26
 or r0,r27
 brne .Lcf_range_bad
.Lcf_range_ok:
 ldi r18,1
 mov r0,r18
 ret
.Lcf_range_bad:
 clr r0
 ret
/* Exact unsigned32 wrapped interval predicate, preserving current12..15. */
.Lcf_overlap:
 std Y+53,r22
 std Y+54,r23
 std Y+55,r24
 std Y+56,r25
 add r22,r20
 adc r23,r21
 adc r24,r1
 adc r25,r1
 cp r12,r22
 cpc r13,r23
 cpc r14,r24
 cpc r15,r25
 brsh .Lcf_no_overlap
 movw r18,r12
 movw r26,r14
 ldd r20,Y+51
 ldd r21,Y+52
 add r18,r20
 adc r19,r21
 adc r26,r1
 adc r27,r1
 ldd r22,Y+53
 ldd r23,Y+54
 ldd r24,Y+55
 ldd r25,Y+56
 cp r22,r18
 cpc r23,r19
 cpc r24,r26
 cpc r25,r27
 brsh .Lcf_no_overlap
 ldi r24,1
 ret
.Lcf_no_overlap:
 clr r24
 ret
.Lcf_slot:
 movw r30,r2
 ld r12,Z
 ldd r13,Z+1
 ldd r14,Z+2
 ldd r15,Z+3
 ldd r18,Z+11
 tst r18
 breq 1f
 ldi r18,64
 add r12,r18
 ldi r18,3
 adc r13,r18
 adc r14,r1
 adc r15,r1
1:
 ret
.Lcf_address:
 movw r22,r12
 movw r24,r14
 add r22,r18
 adc r23,r19
 adc r24,r1
 adc r25,r1
 ret
.Lcf_shadow_address:
 ldi r22,lo8(7962)
 ldi r23,hi8(7962)
 clr r24
 clr r25
 ret
.Lcf_chunk_size:
 ldi r18,128
 tst r7
 breq 1f
 ldi r18,32
1:
 ret
.Lcf_chunk_next:
 ldi r18,128
 add r6,r18
 adc r7,r1
 ldd r18,Y+48
 dec r18
 std Y+48,r18
 ret
.Lcf_tags_valid:
 movw r26,r8
 movw r30,r4
 ldd r22,Z+23
 ldd r23,Z+24
 ldi r24,144
1:
 ld r18,X+
 ld r19,X+
 cpi r18,255
 brne 2f
 cpi r19,255
 breq 3f
2:
 cp r18,r22
 cpc r19,r23
 cf_require brlo,.Lcf_invalid
3:
 dec r24
 brne 1b
 ldi r24,1
 ret
.Lcf_field_valid:
 movw r26,r24
 movw r30,r4
 ld r18,X+
 ldd r19,Z+12
 cp r18,r19
 cf_require breq,.Lcf_invalid
 ld r18,X+
 ldd r19,Z+13
 cp r18,r19
 cf_require breq,.Lcf_invalid
 adiw r26,1
 ld r18,X
 clr r19
 ldd r20,Z+11
 tst r20
 breq 1f
 ldi r19,176
 ldd r20,Z+10
 sub r19,r20
1:
 cp r18,r19
 cf_require breq,.Lcf_invalid
 ldi r24,1
 ret
.Lcf_field_sum:
 ldi r22,4
 clr r23
 rcall .Lcf_sum
 ldi r18,81
 eor r24,r18
 ldi r18,167
 eor r25,r18
 ret
.Lcf_sum:
 movw r26,r24
 clr r24
 clr r25
1:
 ld r18,X+
 add r24,r18
 adc r25,r1
 subi r22,1
 sbci r23,0
 brne 1b
 ret
.Lcf_equal:
 movw r26,r24
 movw r30,r22
1:
 ld r18,X+
 ld r19,Z+
 cp r18,r19
 cf_require breq,.Lcf_invalid
 subi r20,1
 sbci r21,0
 brne 1b
 ldi r24,1
 ret
.Lcf_crc:
 ldi r24,255
 ldi r25,255
1:
 ld r18,X+
 eor r25,r18
 ldi r20,8
2:
 lsl r24
 rol r25
 brcc 3f
 ldi r18,33
 eor r24,r18
 ldi r18,16
 eor r25,r18
3:
 dec r20
 brne 2b
 dec r22
 brne 1b
 ret
.Lcf_magic:
 ldi r18,'C'
 std Y+1,r18
 ldi r18,'F'
 std Y+2,r18
 ldi r18,'0'
 std Y+3,r18
 ldi r18,'1'
 std Y+4,r18
 std Y+5,r1
 ret
.Lcf_magic_valid:
 ldd r18,Y+1
 cpi r18,'C'
 cf_require breq,.Lcf_invalid
 ldd r18,Y+2
 cpi r18,'F'
 cf_require breq,.Lcf_invalid
 ldd r18,Y+3
 cpi r18,'0'
 cf_require breq,.Lcf_invalid
 ldd r18,Y+4
 cpi r18,'1'
 cf_require breq,.Lcf_invalid
 ldi r24,1
 ret
/* Standard native SPI window. Return r0 only, leave provider args/result. */
.Lcf_active:
 lds r26,po_native_prepare_open
 tst r26
 breq 1f
 movw r30,r2
 lds r26,po_epoch
 ldd r27,Z+7
 cp r26,r27
 brne 1f
 ldd r26,Z+10
 cpi r26,2
 brsh 1f
 lds r27,po_native_source_front
 cp r26,r27
 brne 1f
 ldi r26,1
 mov r0,r26
 ret
1:
 clr r0
 ret
.Lcf_read:
 std Y+60,r1
 rjmp .Lcf_io
.Lcf_write:
 ldi r19,1
 std Y+60,r19
.Lcf_io:
 std Y+61,r20
 std Y+62,r21
 std Y+63,r18
 mov r20,r18
 clr r21
 rcall .Lcf_range
 ldd r20,Y+61
 ldd r21,Y+62
 ldd r18,Y+63
 tst r0
 breq .Lcf_io_format
 rcall .Lcf_active
 tst r0
 breq .Lcf_io_window
 ldd r19,Y+60
 tst r19
 breq 1f
 call PO_NativeSourceCache_Write
 rjmp 2f
1:
 call PO_NativeSourceCache_Read
2:
 rcall .Lcf_active
 tst r0
 breq .Lcf_io_window
 tst r24
 breq .Lcf_io_error
 ldi r24,1
 ret
.Lcf_io_format:
 ldi r24,1
 rjmp .Lcf_io_fail
.Lcf_io_error:
 ldi r24,2
 rjmp .Lcf_io_fail
.Lcf_io_window:
 ldi r24,3
.Lcf_io_fail:
 rcall .Lcf_fail
 pop r0
 pop r0
 rjmp .Lcf_return
.Lcf_phase:
 ldi r24,4
 rjmp .Lcf_user_fail
.Lcf_window:
 ldi r24,3
 rjmp .Lcf_user_fail
.Lcf_format:
 ldi r24,1
.Lcf_user_fail:
 rcall .Lcf_fail
 rjmp .Lcf_return
.Lcf_fail:
 movw r30,r2
 std Z+8,r24
 std Z+9,r1
 clr r24
 ret
.Lcf_miss:
 ldi r24,1
 rjmp .Lcf_return
.Lcf_zero:
 clr r24
.Lcf_return:
 adiw r28,63
 in r0,_SFR_IO_ADDR(SREG)
 cli
 out _SFR_IO_ADDR(SPH),r29
 out _SFR_IO_ADDR(SREG),r0
 out _SFR_IO_ADDR(SPL),r28
 .irp reg,29,28,17,16,15,14,13,12,11,10,9,8,7,6,5,4,3,2
 pop r\reg
 .endr
 ret
.size PO_NativeFieldReuseReference_Init,.-PO_NativeFieldReuseReference_Init
.section .progmem.data.PO_FieldReuseSpans,"a",@progbits
.Lcf_offsets:
 .byte 12,14,17,20,29
.Lcf_sizes:
 .word 1520,3168,288,1,22
