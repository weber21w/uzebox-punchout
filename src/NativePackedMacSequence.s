/* Complete packed Mac sequence. Y=RAM+64 makes the hot $50..$7f state
 * directly addressable. r2:size,r4:y,r5:x,r6:a,r7:sticky error,r8:budget,
 * r10:private word. All survive the actual sparse SPI callback ABI.
 * Literal discarded writes have no retained effect. Dynamic F8/FA writes
 * are always zero-page. READ preserves the original size-before-ROM test.
 */
#ifndef PO_MAC_SEQUENCE_TRACE
#define PO_MAC_SEQUENCE_TRACE 0
#endif

.macro seq_ptr offset
 movw r30,r28
 .if \offset==0x410
 subi r30,2
 sbci r31,0
 .elseif \offset<0x100
 subi r30,lo8(64-\offset)
 sbci r31,hi8(64-\offset)
 .elseif \offset>=0x300 && \offset<0x400
 subi r30,lo8(0x240-\offset)
 sbci r31,hi8(0x240-\offset)
 .else
 subi r30,lo8(0x310-\offset)
 sbci r31,hi8(0x310-\offset)
 .endif
.endm
.macro seq_load reg,offset
 .if \offset>=64 && \offset<128
 ldd \reg,Y+(\offset-64)
 .elseif \offset<0x100 || (\offset>=0x300 && \offset<0x400) || (\offset>=0x4d0 && \offset<0x600) || \offset==0x410
 seq_ptr \offset
 ld \reg,Z
 .else
 clr \reg
 .endif
.endm
.macro seq_store reg,offset
 .if \offset>=64 && \offset<128
 std Y+(\offset-64),\reg
 .elseif \offset<0x100 || (\offset>=0x300 && \offset<0x400) || (\offset>=0x4d0 && \offset<0x600) || \offset==0x410
 seq_ptr \offset
 st Z,\reg
 .endif
.endm
.macro seq_branch condition,target
 \condition 1f
 rjmp 2f
1: rjmp \target
2:
.endm
.macro seq_trace table,index
#if PO_MAC_SEQUENCE_TRACE
 mov r18,\index
 lsl r18
 ldi r30,lo8(\table)
 ldi r31,hi8(\table)
 add r30,r18
 adc r31,r1
 lpm r24,Z+
 lpm r25,Z
 seq_store r24,0xee
 seq_store r25,0xef
#endif
.endm

.section .text.PO_NativePackedMacSequence_Frame,"ax",@progbits
.global PO_NativePackedMacSequence_Frame
.type PO_NativePackedMacSequence_Frame,@function
PO_NativePackedMacSequence_Frame:
 cpi r22,lo8(0x4ca)
 ldi r18,hi8(0x4ca)
 cpc r23,r18
 brsh 1f
 ldi r24,1
 ret
1:
 movw r30,r24
 subi r30,lo8(-0x50)
 sbci r31,hi8(-0x50)
 ld r18,Z
 tst r18
 brne 1f
 clr r24
 ret
1:
 .irp reg,2,3,4,5,6,7,8,9,10,11,28,29
 push r\reg
 .endr
 movw r2,r22
 movw r28,r24
 subi r28,lo8(-64)
 sbci r29,hi8(-64)
 clr r7
 mov r6,r18
 sbrs r18,7
 rjmp .Lseq_countdown
 andi r18,127
 mov r6,r18
 cpi r18,1
 seq_branch brlo,.Lseq_bad_command
 cpi r18,22
 brsh .Lseq_round_status
 cpi r18,15
 seq_branch breq,.Lseq_bad_command
 rjmp .Lseq_initialize
.Lseq_round_status:
 subi r18,64
 cpi r18,3
 seq_branch brsh,.Lseq_bad_command
.Lseq_initialize:
 seq_store r6,0x50
 seq_load r18,0x51
 ori r18,128
 seq_store r18,0x51
 ldi r18,1
 seq_store r18,0x52
 seq_store r1,0x53
 seq_store r1,0x56
 seq_store r1,0x58
 seq_store r1,0x59
 seq_load r18,0x4a
 seq_load r19,0x4b
 clr r24
 tst r18
 breq 1f
 tst r19
 breq 1f
 ldi r24,1
1:
 seq_store r24,0x5b
 seq_store r1,0x74
 seq_store r1,0x75
 seq_store r1,0x76
 seq_store r1,0x77
 mov r20,r6
 clr r21
 lsl r20
 rol r21
 mov r18,r6
 cpi r18,64
 brsh 1f
 subi r20,lo8(-0x9800)
 sbci r21,hi8(-0x9800)
 rjmp 2f
1:
 subi r20,lo8(-0x97ac)
 sbci r21,hi8(-0x97ac)
2:
 movw r10,r20
 rcall .Lseq_read
 seq_store r24,0x54
 inc r10
 brne 1f
 inc r11
1:
 movw r20,r10
 rcall .Lseq_read
 seq_store r24,0x55
.Lseq_countdown:
 seq_load r18,0x52
 dec r18
 seq_store r18,0x52
 seq_branch brne,.Lseq_done
 inc r18
 seq_store r18,0x52
 clr r8
 ldi r18,1
 mov r9,r18
.Lseq_command:
 tst r7
 seq_branch brne,.Lseq_done
 mov r18,r8
 or r18,r9
 brne 1f
 ldi r24,3
 rjmp .Lseq_return
1:
 ldi r18,1
 sub r8,r18
 sbc r9,r1
 seq_load r4,0x53
 rcall .Lseq_next
 mov r6,r24
 seq_load r18,0x53
 inc r18
 seq_store r18,0x53
 inc r4
 tst r7
 seq_branch brne,.Lseq_done
 mov r18,r6
 andi r18,15
 mov r5,r18
 mov r18,r6
 swap r18
 andi r18,15
 seq_trace .Lseq_primary_trace,r18
 mov r18,r6
 swap r18
 andi r18,15
 ldi r30,lo8(pm(.Lseq_primary))
 ldi r31,hi8(pm(.Lseq_primary))
 add r30,r18
 adc r31,r1
 ijmp
.Lseq_primary:
 rjmp .Lseq_pose
 rjmp .Lseq_pose_position
 rjmp .Lseq_move
 rjmp .Lseq_random
 rjmp .Lseq_pose_move
 rjmp .Lseq_wait
 rjmp .Lseq_wait
 rjmp .Lseq_wait
 rjmp .Lseq_wait
 rjmp .Lseq_extended
 rjmp .Lseq_extended
 rjmp .Lseq_extended
 rjmp .Lseq_extended
 rjmp .Lseq_extended
 rjmp .Lseq_extended
 rjmp .Lseq_special

.Lseq_bad_command:
 ldi r24,2
 rjmp .Lseq_return
.Lseq_done:
 mov r24,r7
.Lseq_return:
 .irp reg,29,28,11,10,9,8,7,6,5,4,3,2
 pop r\reg
 .endr
 ret

.Lseq_pose:
 seq_store r5,0x52
 rcall .Lseq_next
 seq_store r24,0x61
 inc r4
.Lseq_dirty:
 ldi r18,128
 seq_store r18,0x60
.Lseq_store_y:
 seq_store r4,0x53
 rjmp .Lseq_done
.Lseq_wait:
 rcall .Lseq_next
 seq_store r24,0x52
 seq_load r18,0x53
 inc r18
 seq_store r18,0x53
 rjmp .Lseq_done
.Lseq_pose_position:
 seq_store r5,0x52
 rcall .Lseq_next
 seq_store r24,0x61
 inc r4
 rcall .Lseq_next
 seq_store r24,0x15
 inc r4
 seq_branch brne,.Lseq_dirty
 rjmp .Lseq_move
.Lseq_pose_move:
 rcall .Lseq_next
 mov r6,r24
 inc r4
 seq_store r6,0x61
 ldi r18,128
 seq_store r18,0x60
.Lseq_move:
 seq_store r5,0x52
 rcall .Lseq_next
 mov r6,r24
 inc r4
 seq_load r18,0x15
 add r18,r6
 seq_store r18,0x15
 tst r18
 seq_branch brne,.Lseq_store_y
.Lseq_random:
 seq_store r5,0xef
 ldi r18,15
 seq_store r18,0xee
 mov r18,r5
 cpi r18,15
 breq .Lseq_random_compare
 seq_load r6,0x18
 mov r18,r6
 cp r1,r1
 .rept 3
 ror r18
 .endr
 seq_store r18,0x18
 mov r18,r6
 andi r18,15
 inc r18
 seq_store r18,0xee
.Lseq_random_compare:
 seq_load r18,0xee
 cp r5,r18
 brlo 1f
 rcall .Lseq_next
 mov r4,r24
 rjmp 2f
1:
 inc r4
 seq_branch breq,.Lseq_pose_move
2:
 seq_store r4,0x53
 rjmp .Lseq_command

.Lseq_extended:
 mov r18,r5
 cpi r18,14
 seq_branch brsh,.Lseq_bad_command
 seq_trace .Lseq_secondary_trace,r5
 ldi r30,lo8(pm(.Lseq_secondary))
 ldi r31,hi8(pm(.Lseq_secondary))
 add r30,r5
 adc r31,r1
 ijmp
.Lseq_secondary:
 rjmp .Lseq_direction
 rjmp .Lseq_direction
 rjmp .Lseq_direction
 rjmp .Lseq_compare_zp
 rjmp .Lseq_block
 rjmp .Lseq_attack
 rjmp .Lseq_clock
 rjmp .Lseq_pose_add
 rjmp .Lseq_pose_add
 rjmp .Lseq_call
 rjmp .Lseq_ret
 rjmp .Lseq_refill
 rjmp .Lseq_sound
 rjmp .Lseq_compare_word
.Lseq_direction:
 ldi r18,9
 tst r5
 breq 1f
 ldi r18,10
 mov r19,r5
 cpi r19,1
 breq 1f
 ldi r18,4
1:
 seq_store r18,0xe0
 seq_load r19,0xd3
 sbrs r19,7
 rjmp .Lseq_direction_skip
 seq_load r24,0xd2
 and r24,r18
 breq .Lseq_direction_skip
 andi r19,127
 seq_store r19,0xd3
 rcall .Lseq_next
 mov r4,r24
 rjmp .Lseq_direction_store
.Lseq_direction_skip:
 inc r4
 seq_branch breq,.Lseq_compare_zp
.Lseq_direction_store:
 seq_store r4,0x53
 rjmp .Lseq_command
.Lseq_compare_zp:
 rcall .Lseq_next
 seq_store r24,0xe0
 inc r4
 clr r6
 rjmp .Lseq_compare
.Lseq_compare_word:
 rcall .Lseq_next
 seq_store r24,0xe0
 inc r4
 rcall .Lseq_next
 mov r6,r24
 inc r4
.Lseq_compare:
 seq_store r6,0xe1
 rcall .Lseq_next
 mov r6,r24
 inc r4
 seq_store r4,0x53
 seq_load r20,0xe0
 seq_load r21,0xe1
 rcall .Lseq_read
 cp r6,r24
 brne 1f
 rcall .Lseq_next
 mov r4,r24
 rjmp 2f
1:
 inc r4
 seq_branch breq,.Lseq_block
2:
 seq_store r4,0x53
 rjmp .Lseq_command
.Lseq_block:
 seq_load r18,0x6a
 tst r18
 brne .Lseq_block_active
 seq_load r18,0xd3
 andi r18,129
 brne .Lseq_block_end
 ldi r18,1
 seq_store r18,0x6a
 rjmp .Lseq_block_end
.Lseq_block_active:
 sbrs r18,7
 rjmp .Lseq_block_duck
 seq_load r18,0xd3
 andi r18,129
 brne .Lseq_block_end
 seq_load r18,0xbc
 ldi r24,0x82
 tst r18
 breq 1f
 ldi r24,0x81
1:
 seq_store r24,0x50
 rjmp .Lseq_block_end
.Lseq_block_duck:
 seq_load r18,0xd3
 sbrs r18,7
 rjmp .Lseq_block_end
 seq_load r19,0xd2
 sbrs r19,2
 rjmp .Lseq_block_end
 andi r18,127
 seq_store r18,0xd3
 ldi r18,14
 seq_store r18,0x50
 rcall .Lseq_next
 mov r4,r24
 seq_store r4,0x53
 rjmp .Lseq_command
.Lseq_block_end:
 inc r4
 rjmp .Lseq_store_y
.Lseq_attack:
 ldi r18,1
 seq_store r18,0x99
 rcall .Lseq_next
 seq_store r24,0x74
 inc r4
 rjmp .Lseq_store_y
.Lseq_clock:
 rcall .Lseq_next
 mov r6,r24
 tst r6
 breq 1f
 seq_load r18,0x300
 tst r18
 brne 1f
 seq_store r6,0x300
1:
 ldi r18,1
 eor r18,r6
 seq_store r18,0xe7
 seq_load r19,0x301
 andi r19,254
 or r19,r18
 seq_store r19,0x301
 seq_load r18,0x53
 inc r18
 seq_store r18,0x53
 rjmp .Lseq_done
.Lseq_pose_add:
 mov r18,r5
 subi r18,7
 mov r5,r18
 movw r30,r28
 adiw r30,48
 add r30,r5
 adc r31,r1
 ld r10,Z
 rcall .Lseq_next
 add r24,r10
 mov r6,r24
 inc r4
 movw r30,r28
 adiw r30,48
 add r30,r5
 adc r31,r1
 st Z,r6
 seq_store r6,0x61
 rjmp .Lseq_dirty
.Lseq_call:
 seq_load r18,0x54
 seq_store r18,0x7e
 seq_load r18,0x55
 seq_store r18,0x7f
 rcall .Lseq_next
 mov r5,r24
 inc r4
 rcall .Lseq_next
 mov r6,r24
 inc r4
 seq_store r4,0x7d
 seq_store r5,0x54
 seq_store r6,0x55
 seq_store r1,0x53
 rjmp .Lseq_command
.Lseq_ret:
 seq_load r18,0x7e
 seq_store r18,0x54
 seq_load r18,0x7f
 seq_store r18,0x55
 seq_load r18,0x7d
 seq_store r18,0x53
 rjmp .Lseq_command
.Lseq_refill:
 seq_load r18,0x397
 seq_store r18,0x391
 seq_load r18,0x39e
 seq_store r18,0x398
 rjmp .Lseq_command
.Lseq_sound:
 rcall .Lseq_next
 mov r6,r24
 seq_load r18,0x53
 inc r18
 seq_store r18,0x53
 mov r18,r6
 andi r18,3
 mov r5,r18
 mov r18,r6
 andi r18,252
 sbrc r18,7
 rjmp 1f
 lsr r18
 lsr r18
1:
 movw r30,r28
 subi r30,lo8(-(0xf0-64))
 sbci r31,hi8(-(0xf0-64))
 add r30,r5
 adc r31,r1
 st Z,r18
 rjmp .Lseq_command

.Lseq_special:
 mov r18,r5
 cpi r18,9
 seq_branch breq,.Lseq_bad_command
 cpi r18,14
 seq_branch breq,.Lseq_bad_command
 seq_trace .Lseq_special_trace,r5
 ldi r30,lo8(pm(.Lseq_special_table))
 ldi r31,hi8(pm(.Lseq_special_table))
 add r30,r5
 adc r31,r1
 ijmp
.Lseq_special_table:
 rjmp .Lseq_contact
 rjmp .Lseq_jump
 rjmp .Lseq_unlock
 rjmp .Lseq_loop
 rjmp .Lseq_neutral
 rjmp .Lseq_loop_init
 rjmp .Lseq_outgoing
 rjmp .Lseq_defense
 rjmp .Lseq_increment
 rjmp .Lseq_bad_command
 rjmp .Lseq_write
 rjmp .Lseq_cue_fixed
 rjmp .Lseq_cue_state
 rjmp .Lseq_reaction
 rjmp .Lseq_bad_command
 rjmp .Lseq_finish
.Lseq_contact:
 seq_load r5,0x58
 tst r5
 breq .Lseq_contact_initialize
 sbrs r5,7
 rjmp .Lseq_contact_resolved
 rjmp .Lseq_contact_wait
.Lseq_contact_initialize:
 seq_load r18,0x5b
 ldi r24,0x80
 tst r18
 breq 1f
 inc r24
1:
 seq_store r24,0x58
.Lseq_contact_wait:
 seq_load r18,0x53
 dec r18
 seq_store r18,0x53
 rjmp .Lseq_done
.Lseq_contact_resolved:
 mov r18,r5
 cpi r18,1
 breq .Lseq_contact_branch
 cpi r18,2
 brne 1f
 inc r4
.Lseq_contact_branch:
 rcall .Lseq_next
 mov r4,r24
 rjmp .Lseq_resume
1:
 inc r4
 inc r4
 seq_branch breq,.Lseq_jump
 rjmp .Lseq_resume
.Lseq_jump:
 rcall .Lseq_next
 mov r5,r24
 inc r4
 rcall .Lseq_next
 seq_store r24,0xe0
 inc r4
 rcall .Lseq_next
 mov r6,r24
 seq_store r5,0x54
 seq_load r18,0xe0
 seq_store r18,0x55
 mov r4,r6
 tst r18
 seq_branch brne,.Lseq_resume
.Lseq_unlock:
 seq_load r18,0x51
 andi r18,127
 seq_store r18,0x51
 rjmp .Lseq_command
.Lseq_loop:
 seq_load r18,0x56
 dec r18
 seq_store r18,0x56
 breq 1f
 rcall .Lseq_next
 mov r4,r24
 rjmp 2f
1:
 inc r4
 seq_branch breq,.Lseq_neutral
2:
 seq_store r4,0x53
 rjmp .Lseq_command
.Lseq_neutral:
 seq_load r18,0xbc
 ldi r24,0x82
 sub r24,r18
 seq_store r24,0x50
 rjmp .Lseq_done
.Lseq_loop_init:
 rcall .Lseq_next
 seq_store r24,0x56
 seq_load r18,0x53
 inc r18
 seq_store r18,0x53
 rjmp .Lseq_done
.Lseq_outgoing:
 rcall .Lseq_next
 seq_store r24,0x75
 inc r4
 rjmp .Lseq_separator
.Lseq_defense:
 rcall .Lseq_next
 seq_store r24,0x76
 inc r4
 rcall .Lseq_next
 seq_store r24,0x77
 inc r4
 rjmp .Lseq_separator
.Lseq_increment:
 rcall .Lseq_next
 mov r5,r24
 seq_load r18,0x53
 inc r18
 seq_store r18,0x53
 movw r30,r28
 subi r30,64
 sbci r31,0
 add r30,r5
 adc r31,r1
 ld r18,Z
 inc r18
 st Z,r18
 rjmp .Lseq_command
.Lseq_write:
 rcall .Lseq_next
 mov r5,r24
 inc r4
 rcall .Lseq_next
 mov r6,r24
 inc r4
 seq_store r4,0x53
 movw r30,r28
 subi r30,64
 sbci r31,0
 add r30,r5
 adc r31,r1
 st Z,r6
 rjmp .Lseq_check_separator
.Lseq_cue_fixed:
 ldi r18,0x30
 mov r6,r18
 ldi r18,0x8f
 mov r5,r18
 rjmp .Lseq_cue
.Lseq_cue_state:
 seq_load r6,0x4a1
 seq_load r18,0xbc
 ldi r24,0x14
 tst r18
 breq 1f
 ldi r24,0x8f
1:
 mov r5,r24
.Lseq_cue:
 /* 48d/48e/4a0 are the existing packed discarded-write sink. */
 rjmp .Lseq_command
.Lseq_reaction:
 rcall .Lseq_next
 seq_store r24,0x59
 seq_load r18,0x53
 inc r18
 seq_store r18,0x53
 rjmp .Lseq_command
.Lseq_finish:
 seq_load r18,0x53
 dec r18
 seq_store r18,0x53
 ldi r18,0x83
 seq_store r18,0x51
 rjmp .Lseq_done
.Lseq_resume:
 seq_store r4,0x53
 seq_store r1,0x58
 rjmp .Lseq_command
.Lseq_separator:
 seq_store r4,0x53
.Lseq_check_separator:
 seq_load r4,0x53
 rcall .Lseq_next
 mov r6,r24
 tst r6
 seq_branch brne,.Lseq_done
 seq_load r18,0x53
 inc r18
 seq_store r18,0x53
 seq_branch brne,.Lseq_command
 rjmp .Lseq_done

/* NEXT is READ(pointer+y), retaining the original16-bit address wrap. */
.Lseq_next:
 seq_load r20,0x54
 seq_load r21,0x55
 add r20,r4
 adc r21,r1
.Lseq_read:
 cp r20,r2
 cpc r21,r3
 brsh .Lseq_read_rom
 tst r21
 breq .Lseq_read_ram
 cpi r21,3
 breq .Lseq_read_gamepage
 cpi r21,5
 breq .Lseq_read_workspace
 cpi r21,4
 brne .Lseq_read_zero
 cpi r20,16
 breq .Lseq_read_alias
 cpi r20,208
 brlo .Lseq_read_zero
.Lseq_read_workspace:
 subi r20,208
 sbci r21,2
 rjmp .Lseq_read_ram
.Lseq_read_alias:
 ldi r20,0x62
 clr r21
 rjmp .Lseq_read_ram
.Lseq_read_gamepage:
 subi r21,2
.Lseq_read_ram:
 movw r30,r28
 subi r30,64
 sbci r31,0
 add r30,r20
 adc r31,r21
 ld r24,Z
 ret
.Lseq_read_rom:
 cpi r21,0x98
 brlo .Lseq_read_bad
 cpi r21,0xa0
 brsh .Lseq_read_bad
 ldi r22,11
 clr r24
 clr r25
 jmp PO_MacMotionRead
.Lseq_read_bad:
 ldi r18,1
 mov r7,r18
.Lseq_read_zero:
 clr r24
 ret
.size PO_NativePackedMacSequence_Frame,.-PO_NativePackedMacSequence_Frame

#if PO_MAC_SEQUENCE_TRACE
.section .progmem.mac_sequence_trace,"a",@progbits
.Lseq_primary_trace:
 .word 0x8363,0x8371,0x837f,0x838b,0x839c,0x83a7,0x83a7,0x83a7
 .word 0x83a7,0x83ae,0x83ae,0x83ae,0x83ae,0x83ae,0x83ae,0x84ec
.Lseq_secondary_trace:
 .word 0x83ce,0x83d2,0x83d6,0x83f4,0x8417,0x8459,0x8465
 .word 0x8482,0x848f,0x8493,0x84af,0x84be,0x84cd,0x84e1
.Lseq_special_trace:
 .word 0x8510,0x8539,0x854d,0x8556,0x8565,0x856d,0x8574,0x857e
 .word 0x858c,0,0x8596,0x85a4,0x85a8,0x85c1,0,0x85ca
#endif
