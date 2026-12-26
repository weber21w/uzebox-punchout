/* Original first-eight sprite evaluation, batched over all240 scanlines.
 * Begin ABI: work25:24,capacity23:22,OAM21:20,height18,top16,bottom14.
 * Saved registers are a bounded18B frame; background calls preserve them.
 */
.section .text.PO_NativeMapperBatch_Begin,"ax",@progbits
.global PO_NativeMapperBatch_Begin
.type PO_NativeMapperBatch_Begin,@function
PO_NativeMapperBatch_Begin:
 mov r0,r24
 or r0,r25
 breq .Lbatch_bad_early
 mov r0,r20
 or r0,r21
 breq .Lbatch_bad_early
 cpi r22,lo8(432)
 ldi r19,hi8(432)
 cpc r23,r19
 brlo .Lbatch_bad_early
 cpi r18,8
 breq 1f
 cpi r18,16
 brne .Lbatch_bad_early
1:
 /* Reject wrapping spans and any overlap of work432/OAM256. */
 movw r26,r24
 subi r26,lo8(-432)
 sbci r27,hi8(-432)
 brcc .Lbatch_bad_early
 movw r30,r20
 subi r30,lo8(-256)
 sbci r31,hi8(-256)
 brcc .Lbatch_bad_early
 cp r24,r20
 cpc r25,r21
 brsh .Lbatch_work_after
 cp r26,r20
 cpc r27,r21
 breq .Lbatch_arguments_ok
 brlo .Lbatch_arguments_ok
 rjmp .Lbatch_bad_early
.Lbatch_work_after:
 cp r30,r24
 cpc r31,r25
 breq .Lbatch_arguments_ok
 brlo .Lbatch_arguments_ok
.Lbatch_bad_early:
 clr r24
 ret
.Lbatch_arguments_ok:
 push r2
 push r3
 push r4
 push r5
 push r6
 push r7
 push r8
 push r9
 push r10
 push r11
 push r12
 push r13
 push r14
 push r15
 push r16
 push r17
 push r28
 push r29
 movw r2,r24
 movw r4,r20
 mov r6,r18
 mov r7,r16
 mov r8,r14
 lds r9,po_epoch
 movw r30,r2
 subi r30,lo8(-428)
 sbci r31,hi8(-428)
 st Z,r1
 lds r18,po_native_prepare_open
 tst r18
 brne 1f
 rjmp .Lbatch_failure
1:
 lds r18,po_error
 tst r18
 breq 1f
 rjmp .Lbatch_failure
1:
 /* Scratch counts and two30-byte transfer bitmaps. */
 movw r30,r2
 ldi r18,240
1:
 st Z+,r1
 dec r18
 brne 1b
 movw r30,r2
 subi r30,lo8(-348)
 sbci r31,hi8(-348)
 st Z,r1
 std Z+10,r1
 adiw r30,20
 ldi r18,60
1:
 st Z+,r1
 dec r18
 brne 1b
 mov r18,r6
 cpi r18,8
 brne 1f
 rjmp .Lbatch_background
1:
 movw r12,r4
 ldi r18,64
 mov r14,r18
.Lbatch_sprite:
 movw r30,r12
 ld r10,Z+
 ld r16,Z+
 ld r17,Z+
 adiw r30,1
 movw r12,r30
 mov r18,r10
 cpi r18,240
 brlo 1f
 rjmp .Lbatch_next_sprite
1:
 /* Trigger code: bit1=active half, bit0=value;4 means none. */
 ldi r18,4
 cpi r16,253
 brne 1f
 ldi r18,2
 rjmp 2f
1:
 cpi r16,255
 brne 3f
 ldi r18,1
2:
 sbrs r17,7
 rjmp 3f
 ldi r19,2
 eor r18,r19
3:
 mov r11,r18
 clr r15
.Lbatch_sprite_row:
 movw r26,r2
 add r26,r10
 adc r27,r1
 ld r18,X
 cpi r18,8
 brsh .Lbatch_next_sprite_row
 inc r18
 st X,r18
 mov r18,r11
 cpi r18,4
 breq .Lbatch_next_sprite_row
 mov r18,r15
 andi r18,8
 sbrc r11,1
 rjmp .Lbatch_trigger_second
 tst r18
 brne .Lbatch_next_sprite_row
 rjmp .Lbatch_trigger
.Lbatch_trigger_second:
 tst r18
 breq .Lbatch_next_sprite_row
.Lbatch_trigger:
 mov r18,r10
 andi r18,7
 ldi r30,lo8(po_native_mapper_batch_bits)
 ldi r31,hi8(po_native_mapper_batch_bits)
 add r30,r18
 adc r31,r1
 lpm r21,Z
 mov r20,r10
 lsr r20
 lsr r20
 lsr r20
 movw r30,r2
 subi r30,lo8(-368)
 sbci r31,hi8(-368)
 add r30,r20
 adc r31,r1
 ld r18,Z
 or r18,r21
 st Z,r18
 adiw r30,30
 ld r18,Z
 sbrs r11,0
 rjmp .Lbatch_clear_trigger
 or r18,r21
 rjmp .Lbatch_store_trigger
.Lbatch_clear_trigger:
 com r21
 and r18,r21
.Lbatch_store_trigger:
 st Z,r18
.Lbatch_next_sprite_row:
 inc r10
 inc r15
 mov r18,r15
 cpi r18,16
 breq .Lbatch_next_sprite
 mov r18,r10
 cpi r18,240
 brlo .Lbatch_sprite_row
.Lbatch_next_sprite:
 dec r14
 breq 1f
 rjmp .Lbatch_sprite
1:
 /* An unevaluated8x16 slot fetches FE, overriding the inherited latch. */
 movw r26,r2
 clr r10
.Lbatch_dummy:
 ld r18,X+
 cpi r18,8
 brsh .Lbatch_dummy_next
 mov r18,r10
 andi r18,7
 ldi r30,lo8(po_native_mapper_batch_bits)
 ldi r31,hi8(po_native_mapper_batch_bits)
 add r30,r18
 adc r31,r1
 lpm r21,Z
 mov r20,r10
 lsr r20
 lsr r20
 lsr r20
 movw r30,r2
 subi r30,lo8(-368)
 sbci r31,hi8(-368)
 add r30,r20
 adc r31,r1
 ld r18,Z
 or r18,r21
 st Z,r18
 adiw r30,30
 ld r18,Z
 or r18,r21
 st Z,r18
.Lbatch_dummy_next:
 inc r10
 mov r18,r10
 cpi r18,240
 brlo .Lbatch_dummy
.Lbatch_background:
 /* Finalize high bits, caching each background band/coarse pair. The
 * sprite-zero split changes coarse only once, so <=31 background calls.
 */
 clr r13
 clr r14
.Lbatch_line:
 mov r18,r14
 andi r18,7
 ldi r30,lo8(po_native_mapper_batch_bits)
 ldi r31,hi8(po_native_mapper_batch_bits)
 add r30,r18
 adc r31,r1
 lpm r15,Z
 mov r16,r14
 lsr r16
 lsr r16
 lsr r16
 movw r30,r2
 subi r30,lo8(-368)
 sbci r31,hi8(-368)
 add r30,r16
 adc r31,r1
 ld r18,Z
 and r18,r15
 breq 1f
 rjmp .Lbatch_line_next
1:
 movw r30,r4
 ld r18,Z
 cpi r18,254
 brsh .Lbatch_top
 subi r18,-2
 cp r14,r18
 brlo .Lbatch_top
 breq .Lbatch_mix
 mov r22,r8
 rjmp .Lbatch_scroll_ready
.Lbatch_mix:
 mov r22,r7
 andi r22,248
 mov r18,r8
 andi r18,7
 or r22,r18
 rjmp .Lbatch_scroll_ready
.Lbatch_top:
 mov r22,r7
.Lbatch_scroll_ready:
 mov r17,r22
 lsr r17
 lsr r17
 lsr r17
 tst r13
 breq .Lbatch_fetch_background
 cp r10,r16
 brne .Lbatch_fetch_background
 cp r11,r17
 breq .Lbatch_apply_background
.Lbatch_fetch_background:
 mov r10,r16
 mov r11,r17
 mov r24,r16
 call PO_NativeMapper_BackgroundHigh
 cpi r24,2
 brlo 1f
 rjmp .Lbatch_failure
1:
 mov r12,r24
 ldi r18,1
 mov r13,r18
 lds r18,po_epoch
 cp r18,r9
 breq 1f
 rjmp .Lbatch_failure
1:
 lds r18,po_native_prepare_open
 tst r18
 brne 1f
 rjmp .Lbatch_failure
1:
 lds r18,po_error
 tst r18
 breq .Lbatch_apply_background
 rjmp .Lbatch_failure
.Lbatch_apply_background:
 movw r30,r2
 subi r30,lo8(-398)
 sbci r31,hi8(-398)
 add r30,r16
 adc r31,r1
 ld r18,Z
 tst r12
 breq 1f
 or r18,r15
 rjmp 2f
1:
 mov r19,r15
 com r19
 and r18,r19
2:
 st Z,r18
.Lbatch_line_next:
 inc r14
 mov r18,r14
 cpi r18,240
 brsh .Lbatch_publish
 rjmp .Lbatch_line
.Lbatch_publish:
 lds r18,po_epoch
 cp r18,r9
 brne .Lbatch_failure
 lds r18,po_native_prepare_open
 tst r18
 breq .Lbatch_failure
 lds r18,po_error
 tst r18
 brne .Lbatch_failure
 movw r30,r2
 subi r30,lo8(-368)
 sbci r31,hi8(-368)
 st Z,r7
 std Z+1,r8
 adiw r30,60
 std Z+1,r9
 std Z+2,r4
 std Z+3,r5
 mov r18,r6
 ori r18,128
 st Z,r18
 ldi r24,1
 rjmp .Lbatch_return
.Lbatch_failure:
 clr r24
.Lbatch_return:
 pop r29
 pop r28
 pop r17
 pop r16
 pop r15
 pop r14
 pop r13
 pop r12
 pop r11
 pop r10
 pop r9
 pop r8
 pop r7
 pop r6
 pop r5
 pop r4
 pop r3
 pop r2
 ret
.size PO_NativeMapperBatch_Begin,.-PO_NativeMapperBatch_Begin

/* work25:24,OAM23:22,Y20,height18,top16,bottom14 -> high24/FF.
 * Leaf, no saved registers. Final bits are independent of background IO.
 */
.section .text.PO_NativeMapperBatch_LineHigh,"ax",@progbits
.global PO_NativeMapperBatch_LineHigh
.type PO_NativeMapperBatch_LineHigh,@function
PO_NativeMapperBatch_LineHigh:
 mov r0,r24
 or r0,r25
 breq .Lbatch_query_early_bad
 tst r20
 breq .Lbatch_query_early_bad
 cpi r20,241
 brsh .Lbatch_query_early_bad
 cpi r18,8
 breq .Lbatch_query_arguments
 cpi r18,16
 breq .Lbatch_query_arguments
.Lbatch_query_early_bad:
 ldi r24,255
 ret
.Lbatch_query_arguments:
 movw r26,r24
 movw r30,r24
 subi r30,lo8(-428)
 sbci r31,hi8(-428)
 ld r19,Z+
 ori r18,128
 cp r19,r18
 brne .Lbatch_query_bad
 ld r18,Z+
 lds r0,po_epoch
 cp r18,r0
 brne .Lbatch_query_bad
 ld r19,Z+
 cp r19,r22
 brne .Lbatch_query_bad
 ld r19,Z
 cp r19,r23
 brne .Lbatch_query_bad
 mov r23,r18
 movw r30,r26
 subi r30,lo8(-368)
 sbci r31,hi8(-368)
 ld r19,Z+
 cp r19,r16
 brne .Lbatch_query_bad
 ld r19,Z
 cp r19,r14
 brne .Lbatch_query_bad
 dec r20
 mov r24,r20
 lsr r24
 lsr r24
 lsr r24
 andi r20,7
 ldi r30,lo8(po_native_mapper_batch_bits)
 ldi r31,hi8(po_native_mapper_batch_bits)
 add r30,r20
 adc r31,r1
 lpm r21,Z
 movw r30,r26
 subi r30,lo8(-398)
 sbci r31,hi8(-398)
 add r30,r24
 adc r31,r1
 ld r24,Z
 and r24,r21
 breq 1f
 ldi r24,1
1:
 lds r0,po_epoch
 cp r0,r23
 brne .Lbatch_query_bad
 lds r0,po_native_prepare_open
 tst r0
 breq .Lbatch_query_bad
 ret
.Lbatch_query_bad:
 ldi r24,255
 ret
.size PO_NativeMapperBatch_LineHigh,.-PO_NativeMapperBatch_LineHigh

.section .progmem.data.po_native_mapper_batch_bits,"a",@progbits
po_native_mapper_batch_bits:
 .byte 1,2,4,8,16,32,64,128
