/* ABI program24/view22/fallbackID18..21/fallbackX16/to14 -> bool24.
 * Blank rows use only caller-clobbered registers. All nonblank results stay
 * in registers; two blank bytes and seven saved registers use stack.
 * Generic coordinates wrap before scroll; referee coordinates are signed
 * linear positions, retaining origin32=256. Validate before any public write.
 * No SPI/static allocation or helper calls. Output may alias program/view.
 */
.section .text.PO_NativeActor_Row,"ax",@progbits
.global PO_NativeActor_Row
.type PO_NativeActor_Row,@function
PO_NativeActor_Row:
 mov r0,r24
 or r0,r25
 breq .Lactor_row_early_bad
 mov r0,r22
 or r0,r23
 breq .Lactor_row_early_bad
 mov r0,r14
 or r0,r15
 brne .Lactor_row_dispatch
.Lactor_row_early_bad:
 clr r24
 ret
.Lactor_row_dispatch:
 movw r30,r24
 ldd r26,Z+15
 tst r26
 breq .Lactor_row_empty
 rjmp .Lactor_register_generic
.Lactor_row_empty:
 /* No selected actors: all eleven output bytes fit caller-clobbered
  * registers. Validate every used scalar before writing aliased output. */
 mov r24,r16
 subi r24,32
 cpi r24,128
 brlo 1f
 rjmp .Lactor_row_early_bad
1:
 subi r24,lo8(-16)
 mov r25,r24
 mov r0,r20
 or r0,r21
 breq 1f
 rjmp .Lactor_row_early_bad
1:
 cpi r19,128
 brlo 1f
 rjmp .Lactor_row_early_bad
1:
 movw r30,r22
 ld r22,Z
 ldd r23,Z+1
 mov r0,r22
 or r0,r23
 brne 1f
 rjmp .Lactor_row_early_bad
1:
 cpi r23,64
 brlo 1f
 rjmp .Lactor_row_early_bad
1:
 ldd r24,Z+2
 cpi r24,33
 brlo 1f
 rjmp .Lactor_row_early_bad
1:
 ldd r24,Z+4
 cpi r24,2
 brlo 1f
 rjmp .Lactor_row_early_bad
1:
 movw r26,r14
 st X+,r18
 st X+,r19
 st X+,r20
 st X+,r21
 st X+,r22
 st X+,r23
 st X+,r22
 st X+,r23
 st X+,r25
 ldi r24,88
 st X+,r24
 st X,r24
 ldi r24,1
 ret

/* Shared generic/referee conversion, complete result in registers. */
.macro generic_require condition
 \condition 1f
 rjmp .Lactor_generic_bad
1:
.endm
.Lactor_register_generic:
 .irp reg,10,11,12,13,17,28,29
 push r\reg
 .endr
 push r0
 push r0
 in r28,0x3d
 in r29,0x3e
 mov r17,r26
 movw r12,r24
 movw r30,r22
 ld r22,Z
 ldd r23,Z+1
 mov r24,r22
 or r24,r23
 generic_require brne
 cpi r23,64
 generic_require brlo
 std Y+1,r23
 std Y+2,r22
 ldd r24,Z+2
 cpi r24,33
 generic_require brlo
 mov r10,r24
 ldd r24,Z+4
 cpi r24,2
 generic_require brlo
 mov r0,r24
 ldd r11,Z+3
 ldi r27,88
 sbrc r17,5
 rjmp .Lactor_register_referee
 .rept 3
 lsl r10
 .endr
 mov r24,r17
 andi r24,224
 generic_require breq
 mov r24,r17
 andi r24,6
 cpi r24,4
 generic_require brne
 sbrs r17,3
 rjmp 1f
 mov r24,r17
 andi r24,3
 cpi r24,3
 generic_require breq
1:
 sbrs r17,4
 rjmp 1f
 sbrc r17,0
 rjmp 1f
 rjmp .Lactor_generic_bad
1:
 movw r30,r12
 sbrc r17,0
 rjmp .Lactor_register_spi
 mov r26,r16
 subi r26,32
 cpi r26,128
 generic_require brlo
 subi r26,lo8(-16)
 rjmp .Lactor_register_id
.Lactor_register_spi:
 ldd r24,Z+14
 add r24,r10
 clr r25
 sbrs r17,4
 rjmp 1f
 sub r24,r11
 sbc r25,r1
 subi r24,lo8(-176)
 sbci r25,hi8(-176)
1:
 tst r25
 generic_require breq
 cpi r24,24
 generic_require brsh
 cpi r24,152
 generic_require brlo
 subi r24,8
 mov r26,r24
 tst r0
 breq 1f
 adiw r30,4
1:
 ld r18,Z+
 ld r19,Z+
 ld r20,Z+
 ld r21,Z
.Lactor_register_id:
 mov r24,r20
 or r24,r21
 generic_require breq
 cpi r19,128
 generic_require brlo
 sbrs r17,1
 rjmp .Lactor_register_blank_b
 movw r30,r12
 ldd r22,Z+8
 ldd r23,Z+9
 mov r24,r22
 or r24,r23
 generic_require brne
 cpi r23,64
 generic_require brlo
 ldd r24,Z+12
 add r24,r10
 clr r25
 sub r24,r11
 sbc r25,r1
 subi r24,lo8(-176)
 sbci r25,hi8(-176)
 tst r25
 generic_require breq
 mov r27,r24
.Lactor_register_blank_b:
 ldd r24,Y+2
 ldd r25,Y+1
 ldi r30,88
 mov r0,r30
 sbrs r17,2
 rjmp .Lactor_register_commit
 movw r30,r12
 ldd r24,Z+13
 add r24,r10
 clr r25
 sub r24,r11
 sbc r25,r1
 subi r24,lo8(-176)
 sbci r25,hi8(-176)
 tst r25
 generic_require breq
 mov r0,r24
 ldd r24,Z+10
 ldd r25,Z+11
 mov r30,r24
 or r30,r25
 generic_require brne
 cpi r25,128
 generic_require brlo
.Lactor_register_commit:
 movw r28,r14
 .irp reg,18,19,20,21,22,23,24,25,26,27,0
 st Y+,r\reg
 .endr
 ldi r24,1
 rjmp .Lactor_generic_return
.Lactor_generic_bad:
 clr r24
.Lactor_generic_return:
 pop r0
 pop r0
 .irp reg,29,28,17,13,12,11,10
 pop r\reg
 .endr
 ret

.Lactor_register_referee:
 mov r24,r17
 andi r24,222
 generic_require breq
 /* Linear origin32 remains256. Build origin*8+184-scroll once. */
 mov r24,r10
 clr r25
 .rept 3
 lsl r24
 rol r25
 .endr
 sub r24,r11
 sbc r25,r1
 subi r24,lo8(-184)
 sbci r25,hi8(-184)
 movw r10,r24
 movw r30,r12
 sbrc r17,0
 rjmp .Lactor_register_heavy
 /* Light referee: keep ID/fallback, validate signed linear footprint. */
 ldd r24,Z+12
 clr r25
 sbrc r24,7
 ldi r25,255
 add r24,r10
 adc r25,r11
 tst r25
 generic_require breq
 cpi r24,225
 generic_require brlo
 mov r27,r24
 ldd r26,Z+13
 cpi r26,65
 generic_require brlo
 add r24,r26
 clr r25
 adc r25,r1
 cpi r24,225
 cpc r25,r1
 generic_require brlo
 mov r26,r16
 subi r26,32
 cpi r26,128
 generic_require brlo
 subi r26,lo8(-16)
 mov r24,r20
 or r24,r21
 generic_require breq
 cpi r19,128
 generic_require brlo
 ldd r24,Z+14
 cpi r24,36
 generic_require brlo
 cpi r24,3
 brsh .Lactor_register_generic_bridge
 /* Same calibrated A bridge as Referee_BridgePC, without a helper call.
  * skip0/1/2 select wordPC(A0)-2*skip; all larger skips use generic A. */
 lsl r24
 ldi r22,lo8(pm(po_native_referee_a_0))
 ldi r23,hi8(pm(po_native_referee_a_0))
 sub r22,r24
 sbc r23,r1
 mov r0,r27
 rjmp .Lactor_register_light_b
.Lactor_register_generic_bridge:
 subi r24,3
 lsl r24
 mov r0,r24
 ldi r22,lo8(pm(po_native_referee_a_generic))
 ldi r23,hi8(pm(po_native_referee_a_generic))
.Lactor_register_light_b:
 ldd r24,Z+10
 ldd r25,Z+11
 cpi r25,64
 generic_require brsh
 cpi r25,128
 generic_require brlo
 rjmp .Lactor_register_commit
.Lactor_register_heavy:
 ld r18,Z
 ldd r19,Z+1
 ldd r20,Z+2
 ldd r21,Z+3
 mov r24,r20
 or r24,r21
 generic_require breq
 cpi r19,128
 generic_require brlo
 ldd r24,Z+4
 ldd r25,Z+5
 cp r18,r24
 cpc r19,r25
 generic_require breq
 ldd r24,Z+6
 ldd r25,Z+7
 cp r20,r24
 cpc r21,r25
 generic_require breq
 ldd r24,Z+14
 clr r25
 sbrc r24,7
 ldi r25,255
 add r24,r10
 adc r25,r11
 tst r25
 generic_require breq
 cpi r24,16
 generic_require brsh
 cpi r24,144
 generic_require brlo
 mov r26,r24
 movw r24,r22
 ldi r27,88
 ldi r30,88
 mov r0,r30
 rjmp .Lactor_register_commit
.size PO_NativeActor_Row,.-PO_NativeActor_Row
