/* All64 OAM slots, sorted starts and ends, exact first-eight priority. */
#include "NativeOamSchedule.h"
.macro oam_require condition,target
 \condition 1f
 rjmp \target
1:
.endm
.section .text.PO_NativeOamSchedule_Build,"ax",@progbits
.global PO_NativeOamSchedule_Build
.type PO_NativeOamSchedule_Build,@function
PO_NativeOamSchedule_Build:
 mov r0,r24
 or r0,r25
 oam_require brne,.Loam_build_bad
 mov r0,r22
 or r0,r23
 oam_require brne,.Loam_build_bad
 cpi r20,8
 breq .Loam_build_valid
 cpi r20,16
 oam_require breq,.Loam_build_bad
.Loam_build_valid:
 push r28
 push r29
 movw r28,r24
 movw r26,r22
 st Y,r1
 .irp offset,1,2,3,4,5,6,7,8,9,10,12,13
 std Y+\offset,r1
 .endr
 std Y+11,r20
 clr r18
.Loam_build_slot:
 ld r19,X
 adiw r26,4
 cpi r19,240
 brsh .Loam_build_next
 ldd r24,Y+8
 mov r21,r24
 movw r30,r28
 adiw r30,24
 lsl r24
 add r30,r24
 adc r31,r1
 tst r21
 breq .Loam_build_insert
.Loam_build_shift:
 sbiw r30,2
 ld r22,Z
 cp r19,r22
 brsh .Loam_build_after
 ldd r23,Z+1
 std Z+2,r22
 std Z+3,r23
 dec r21
 brne .Loam_build_shift
 rjmp .Loam_build_insert
.Loam_build_after:
 adiw r30,2
.Loam_build_insert:
 st Z+,r19
 st Z,r18
 ldd r24,Y+8
 inc r24
 std Y+8,r24
.Loam_build_next:
 inc r18
 cpi r18,64
 brlo .Loam_build_slot
 ldi r24,255
 .irp offset,14,15,16,17,18,19,20,21
 std Y+\offset,r24
 .endr
 std Y+22,r1
 ldd r24,Y+8
 tst r24
 breq .Loam_build_empty
 ldd r24,Y+24
 inc r24
 rjmp .Loam_build_next_event
.Loam_build_empty:
 ldi r24,241
.Loam_build_next_event:
 std Y+23,r24
 ldi r24,1
 std Y+13,r24
 pop r29
 pop r28
 ret
.Loam_build_bad:
 clr r24
 ret
.size PO_NativeOamSchedule_Build,.-PO_NativeOamSchedule_Build

/* r21 original index. Preserves pair cursorZ, query cutoff22 and event
 * cursors19/23. Uses only the eight active bytes at Y+0..7. */
.macro oam_active operation
 ldi r24,1
 mov r25,r21
 andi r25,7
 breq 2f
1:
 lsl r24
 dec r25
 brne 1b
2:
 mov r25,r21
 lsr r25
 lsr r25
 lsr r25
 movw r26,r28
 add r26,r25
 adc r27,r1
 ld r20,X
 .ifc \operation,and
 com r24
 .endif
 \operation r20,r24
 st X,r20
.endm
.section .text.PO_NativeOamSchedule_Line,"ax",@progbits
.global PO_NativeOamSchedule_Line
.type PO_NativeOamSchedule_Line,@function
PO_NativeOamSchedule_Line:
 mov r0,r24
 or r0,r25
 oam_require brne,.Loam_line_bad
 cpi r22,241
 oam_require brlo,.Loam_line_bad
 push r28
 push r29
 movw r28,r24
 ldd r24,Y+13
 cpi r24,1
 oam_require breq,.Loam_line_bad_saved
 ldd r18,Y+8
 cpi r18,65
 oam_require brlo,.Loam_line_bad_saved
 ldd r19,Y+9
 cp r18,r19
 oam_require brsh,.Loam_line_bad_saved
 ldd r23,Y+10
 cp r19,r23
 oam_require brsh,.Loam_line_bad_saved
 ldd r24,Y+12
 cp r22,r24
 oam_require brsh,.Loam_line_bad_saved
 ldd r25,Y+11
 cpi r25,8
 breq .Loam_line_valid
 cpi r25,16
 oam_require breq,.Loam_line_bad_saved
.Loam_line_valid:
 std Y+12,r22
 ldd r24,Y+23
 cp r22,r24
 brsh .Loam_line_events
 ldd r24,Y+22
 rjmp .Loam_line_exit
.Loam_line_events:
 movw r30,r28
 adiw r30,24
 mov r24,r19
 lsl r24
 add r30,r24
 adc r31,r1
.Loam_line_start:
 cp r19,r18
 brsh .Loam_line_ends
 ld r20,Z
 cp r20,r22
 brsh .Loam_line_ends
 ldd r21,Z+1
 oam_active or
 inc r19
 adiw r30,2
 rjmp .Loam_line_start
.Loam_line_ends:
 std Y+9,r19
 ldd r25,Y+11
 sub r22,r25
 brsh .Loam_line_cutoff
 clr r22
.Loam_line_cutoff:
 movw r30,r28
 adiw r30,24
 mov r24,r23
 lsl r24
 add r30,r24
 adc r31,r1
.Loam_line_end:
 cp r23,r18
 brsh .Loam_line_select
 ld r20,Z
 cp r20,r22
 brsh .Loam_line_select
 ldd r21,Z+1
 oam_active and
 inc r23
 adiw r30,2
 rjmp .Loam_line_end
.Loam_line_select:
 std Y+10,r23
 movw r26,r28
 movw r30,r28
 adiw r30,14
 clr r19
 clr r18
 clr r22
.Loam_line_group:
 ld r20,X+
 tst r20
 breq .Loam_line_next_group
.Loam_line_bit:
 lsr r20
 brcc .Loam_line_next_bit
 st Z+,r22
 inc r19
 cpi r19,8
 breq .Loam_line_return
.Loam_line_next_bit:
 inc r22
 tst r20
 brne .Loam_line_bit
.Loam_line_next_group:
 subi r18,-8
 mov r22,r18
 cpi r22,64
 brlo .Loam_line_group
 ldi r22,8
 sub r22,r19
 ldi r20,255
.Loam_line_fill:
 st Z+,r20
 dec r22
 brne .Loam_line_fill
.Loam_line_return:
 std Y+22,r19
 ldi r24,241
 ldd r18,Y+8
 ldd r19,Y+9
 cp r19,r18
 brsh .Loam_line_next_end
 movw r30,r28
 adiw r30,24
 mov r20,r19
 lsl r20
 add r30,r20
 adc r31,r1
 ld r24,Z
 inc r24
.Loam_line_next_end:
 ldd r19,Y+10
 cp r19,r18
 brsh .Loam_line_next_ready
 movw r30,r28
 adiw r30,24
 mov r20,r19
 lsl r20
 add r30,r20
 adc r31,r1
 ld r20,Z
 ldd r21,Y+11
 add r20,r21
 brcs .Loam_line_next_ready
 inc r20
 breq .Loam_line_next_ready
 cpi r20,241
 brsh .Loam_line_next_ready
 cp r20,r24
 brsh .Loam_line_next_ready
 mov r24,r20
.Loam_line_next_ready:
 std Y+23,r24
 ldd r24,Y+22
 rjmp .Loam_line_exit
.Loam_line_bad_saved:
 ldi r24,255
.Loam_line_exit:
 pop r29
 pop r28
 ret
.Loam_line_bad:
 ldi r24,255
 ret
.size PO_NativeOamSchedule_Line,.-PO_NativeOamSchedule_Line
