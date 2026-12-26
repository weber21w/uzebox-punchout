/* Flat160-byte private-index variant; same20/42-byte state and448 work.
 * Select INSTEAD OF NativeSourceProbe.s; caller-saved plus one saved byte.
 * Format/phase/bounds/admission/pin/output semantics match the C reference.
 * Tombstones254 continue search, empty255 ends it, all scans bounded160.
 */
.section .text.PO_NativeSourceCache_ProbeAsm,"ax",@progbits
.global PO_NativeSourceCache_ProbeAsm
.type PO_NativeSourceCache_ProbeAsm,@function
PO_NativeSourceCache_ProbeAsm:
 push r16
 mov r0,r24
 or r0,r25
 brne 1f
 rjmp .Lprobe_return_zero
1:
 movw r30,r24
 ldd r0,Z+17
 tst r0
 breq 1f
 rjmp .Lprobe_return_zero
1:
 ldd r0,Z+18
 mov r26,r0
 cpi r26,1
 breq .Lprobe_phase_ok
 cpi r26,5
 breq .Lprobe_phase_ok
 ldi r20,5
 rjmp .Lprobe_error
.Lprobe_phase_ok:
 mov r0,r22
 or r0,r23
 breq 1f
 rjmp .Lprobe_format
1:
 ld r26,Z
 ldd r27,Z+1
 adiw r26,10
 ld r0,X+
 cp r20,r0
 ld r0,X
 cpc r21,r0
 brlo 1f
 rjmp .Lprobe_format
1:
 lds r0,po_native_prepare_open
 tst r0
 brne 1f
 rjmp .Lprobe_window
1:
 lds r26,po_epoch
 ldd r0,Z+16
 cp r26,r0
 breq 1f
 rjmp .Lprobe_window
1:
 ldd r26,Z+2
 ldd r27,Z+3
 /*Fold the full16-bit ID to160 initial positions. Linear probes compare
  * the full tag, not just this hash. r22=position,r23=remaining,r16=slot. */
 mov r22,r20
 eor r22,r21
 ldi r23,73
 mul r22,r23
 mov r22,r0
 clr r1
 cpi r22,160
 brlo 1f
 subi r22,160
1:
 ldi r23,160
.Lprobe_loop:
 movw r30,r26
 subi r30,lo8(-(288))
 sbci r31,hi8(-(288))
 add r30,r22
 adc r31,r1
 ld r16,Z
 cpi r16,255
 brne 1f
 rjmp .Lprobe_miss
1:
 cpi r16,254
 breq .Lprobe_next
 cpi r16,144
 brlo 1f
 rjmp .Lprobe_format
1:
 mov r30,r16
 clr r31
 lsl r30
 rol r31
 add r30,r26
 adc r31,r27
 ld r0,Z
 cp r0,r20
 brne .Lprobe_next
 ldd r0,Z+1
 eor r0,r21
 lsl r0
 breq .Lprobe_found
.Lprobe_next:
 inc r22
 cpi r22,160
 brlo 1f
 clr r22
1:
 dec r23
 brne .Lprobe_loop
 rjmp .Lprobe_miss
.Lprobe_found:
 ldd r20,Z+1
 ori r20,128
 std Z+1,r20
 movw r30,r24
 lds r0,po_native_prepare_open
 tst r0
 breq .Lprobe_window
 lds r20,po_epoch
 ldd r0,Z+16
 cp r20,r0
 brne .Lprobe_window
 mov r0,r18
 or r0,r19
 breq .Lprobe_return_hit
 ldi r20,22
 mul r16,r20
 ldd r20,Z+4
 ldd r21,Z+5
 ldd r22,Z+6
 ldd r23,Z+7
 add r20,r0
 adc r21,r1
 clr r1
 adc r22,r1
 adc r23,r1
 movw r26,r18
 st X+,r20
 st X+,r21
 st X+,r22
 st X,r23
.Lprobe_return_hit:
 ldi r24,2
 pop r16
 ret
.Lprobe_miss:
 movw r30,r24
 lds r0,po_native_prepare_open
 tst r0
 breq .Lprobe_window
 lds r20,po_epoch
 ldd r0,Z+16
 cp r20,r0
 brne .Lprobe_window
 ldi r24,1
 pop r16
 ret
.Lprobe_format:
 ldi r20,1
 rjmp .Lprobe_error
.Lprobe_window:
 ldi r20,3
.Lprobe_error:
 movw r30,r24
 std Z+17,r20
 std Z+18,r1
.Lprobe_return_zero:
 clr r24
 pop r16
 ret
.size PO_NativeSourceCache_ProbeAsm,.-PO_NativeSourceCache_ProbeAsm
