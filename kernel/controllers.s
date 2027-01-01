/* PunchOut's eight-bit serial controller reader.
 * Derived from the Uzebox ReadButtons/ReadControllers implementation,
 * under the same GNU GPL v3-or-later terms as uzeboxCore.c.
 *
 * First eight wire bits: B, Y, Select, Start, Up, Down, Left, Right.
 * Both ports remain supported. No device detection or mouse extension:
 * those depend on shifting the complete SNES word and are unused here.
 * The clock/latch delays retain the stock four-LPM (12-cycle) spacing.
 * Calls run from the normal reentrant VSync hook; no interrupt masking.
 * Clobbers only call-used r0, r18, r24, r25 and flags. r1 stays zero.
 */
#if SNES_MOUSE || JOYSTICK != TYPE_SNES
#error PunchOut local kernel requires the eight-bit SNES B/Y layout
#endif
.section .text.ReadControllers,"ax",@progbits
.global ReadControllers
.global ReadButtons
.type ReadControllers,@function
ReadControllers:
ReadButtons:
    clr r24
    clr r25
    ldi r18,1
    sbi _SFR_IO_ADDR(JOYPAD_OUT_PORT),JOYPAD_LATCH_PIN
    lpm
    lpm
    lpm
    lpm
    cbi _SFR_IO_ADDR(JOYPAD_OUT_PORT),JOYPAD_LATCH_PIN
.Lpad_bit:
    lpm
    lpm
    lpm
    lpm
    cbi _SFR_IO_ADDR(JOYPAD_OUT_PORT),JOYPAD_CLOCK_PIN
    sbis _SFR_IO_ADDR(JOYPAD_IN_PORT),JOYPAD_DATA1_PIN
    or r24,r18
    sbis _SFR_IO_ADDR(JOYPAD_IN_PORT),JOYPAD_DATA2_PIN
    or r25,r18
    sbi _SFR_IO_ADDR(JOYPAD_OUT_PORT),JOYPAD_CLOCK_PIN
    lpm
    lpm
    lpm
    lpm
    lsl r18
    brne .Lpad_bit
    sts joypad1_status_lo,r24
    sts joypad2_status_lo,r25
#if PO_SNES_12BIT
    cpi r24,15 /* B+Y+Select+Start, with no D-pad direction held. */
    breq .Lpad_reset
    cpi r25,15
    breq .Lpad_reset
    clr r24
    clr r25
    ldi r18,1
.Lpad_hi:
    lpm
    lpm
    lpm
    lpm
    cbi _SFR_IO_ADDR(JOYPAD_OUT_PORT),JOYPAD_CLOCK_PIN
    sbis _SFR_IO_ADDR(JOYPAD_IN_PORT),JOYPAD_DATA1_PIN
    or r24,r18
    sbis _SFR_IO_ADDR(JOYPAD_IN_PORT),JOYPAD_DATA2_PIN
    or r25,r18
    sbi _SFR_IO_ADDR(JOYPAD_OUT_PORT),JOYPAD_CLOCK_PIN
    lpm
    lpm
    lpm
    lpm
    lsl r18
    cpi r18,16
    brne .Lpad_hi
    sts joypad1_status_lo+1,r24
    sts joypad2_status_lo+1,r25
    ret
.Lpad_reset:
    jmp SoftReset
#else
    cpi r24,15 /* B+Y+Select+Start, with no D-pad direction held. */
    breq .Lpad_reset
    cpi r25,15
    brne .Lpad_return
.Lpad_reset:
    jmp SoftReset
.Lpad_return:
    ret
#endif
.size ReadControllers,.-ReadControllers
