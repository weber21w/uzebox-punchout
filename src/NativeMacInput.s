/* Exact stable-sample input semantics of ROM $AFC4 and human $8121.
 * Poll: RAM24, size22, buttons20. SelectFight: RAM24, size22.
 * Leaf routines: only caller-clobbered registers, no stack/static/SPI.
 * X retains the original RAM pointer. Z is the addressed RAM byte.
 */
.macro input_address offset
 movw r30,r26
 subi r30,lo8(-\offset)
 sbci r31,hi8(-\offset)
.endm

/* Z points at status, then advances to the next status/history pair.
 * Changed samples clear pending, zero releases the consumed latch, and a
 * second equal nonzero sample arms once until release. */
.macro input_group mask
 mov r18,r20
 andi r18,\mask
 ld r19,Z
 ldd r21,Z+1
 cp r18,r19
 breq 1f
 st Z,r18
 andi r21,127
 rjmp 3f
1:
 tst r18
 brne 2f
 andi r21,126
 rjmp 3f
2:
 sbrc r21,0
 rjmp 4f
 ori r21,129
3:
 std Z+1,r21
4:
 adiw r30,2
.endm

.section .text.PO_NativeMacInput_Poll,"ax",@progbits
.global PO_NativeMacInput_Poll
.type PO_NativeMacInput_Poll,@function
PO_NativeMacInput_Poll:
 cpi r22,220
 cpc r23,r1
 brsh 1f
 ret
1:
 movw r26,r24
 input_address 0xd0
 st Z,r20
 adiw r30,2
 input_group 15
 input_group 128
 input_group 64
 input_group 16
 input_group 32
 input_address 0x50
 ld r18,Z
 andi r18,127
 cpi r18,7
 breq 1f
 ret
1:
 input_address 0xd5
 .rept 4
 ld r18,Z
 andi r18,127
 st Z,r18
 adiw r30,2
 .endr
 ret
.size PO_NativeMacInput_Poll,.-PO_NativeMacInput_Poll

/* Consume just the first available pending event, including in tired mode. */
.macro input_consume offset,target
 input_address \offset
 ld r18,Z
 sbrs r18,7
 rjmp 1f
 andi r18,127
 st Z,r18
 rjmp \target
1:
.endm

.section .text.PO_NativeMacInput_SelectFight,"ax",@progbits
.global PO_NativeMacInput_SelectFight
.type PO_NativeMacInput_SelectFight,@function
PO_NativeMacInput_SelectFight:
 cpi r22,lo8(0x349)
 ldi r18,hi8(0x349)
 cpc r23,r18
 brsh 1f
 ret
1:
 movw r26,r24
 input_address 0x50
 ld r18,Z
 tst r18
 brne 1f
 ret
1:
 cpi r18,64
 brlo 1f
 ret
1:
 ldd r18,Z+1
 sbrc r18,7
 rjmp .Linput_return
 input_address 0xbc
 ld r18,Z
 tst r18
 breq .Linput_tired
 ldi r21,0x89
 input_consume 0xd5,.Linput_punch
 ldi r21,0x8a
 input_consume 0xd7,.Linput_punch
 input_address 0x342
 ld r18,Z
 tst r18
 breq .Linput_direction
 input_consume 0xd9,.Linput_star
 rjmp .Linput_direction
.Linput_tired:
 input_consume 0xd5,.Linput_rejected
 input_consume 0xd7,.Linput_rejected
 input_consume 0xd9,.Linput_rejected
.Linput_direction:
 input_address 0xd3
 ld r20,Z
 sbrs r20,7
 rjmp .Linput_held
 andi r20,127
 sbiw r30,1
 ld r23,Z
 rjmp .Linput_choose_direction
.Linput_held:
 input_address 0x6b
 ld r18,Z
 tst r18
 breq .Linput_return
 input_address 0xd0
 ld r23,Z
.Linput_choose_direction:
 ldi r21,0x83
 sbrc r23,0
 rjmp .Linput_store_direction
 ldi r21,0x85
 sbrc r23,1
 rjmp .Linput_store_direction
 ldi r21,0x87
 sbrs r23,2
 rjmp .Linput_clear_held
.Linput_store_direction:
 input_address 0x50
 st Z,r21
 input_address 0xd3
 st Z,r20
.Linput_clear_held:
 input_address 0x6b
 st Z,r1
.Linput_return:
 ret
.Linput_rejected:
 input_address 0x53
 ldi r18,10
 st Z,r18
 rjmp .Linput_clear_held
.Linput_punch:
 input_address 0xd2
 ld r18,Z
 clr r19
 sbrs r18,3
 rjmp 1f
 ldi r19,1
 subi r21,-2
1:
 input_address 0x6b
 st Z,r19
 input_address 0x50
 st Z,r21
 ret
.Linput_star:
 input_address 0x341
 ldi r18,255
 st Z,r18
 adiw r30,7
 ld r18,Z
 tst r18
 breq 1f
 dec r18
 st Z,r18
1:
 input_address 0x50
 ldi r18,0x8d
 st Z,r18
 rjmp .Linput_clear_held
.size PO_NativeMacInput_SelectFight,.-PO_NativeMacInput_SelectFight
