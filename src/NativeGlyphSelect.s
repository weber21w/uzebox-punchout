/* Exact shared base/extension catalog selector. C ABI glyph25:24.
 * Only glyph.first is written, at the original normalization point. Reader
 * order, 16-bit offset wrap, byte rank wrap and permissive id+variant match
 * the original parser. 18 saved registers and8 local bytes; no static RAM.
 * Internal registers: g2,mode4,temp5,tiles6,palettes8,first10,count11,
 * high/index12,flags13,current14,id16. Locals: palette1,bytes/n2,index3,
 * lower-mask4,variant5,variants6,packed7,size8.
 */
#include <avr/io.h>
.section .text.PO_NativeGlyph_Select,"ax",@progbits
.global PO_NativeGlyph_Select
.type PO_NativeGlyph_Select,@function
PO_NativeGlyph_Select:
 clr r22
 rjmp .Lgs_enter
.global PO_NativeGlyph_SelectExtensionAsm
.hidden PO_NativeGlyph_SelectExtensionAsm
.type PO_NativeGlyph_SelectExtensionAsm,@function
PO_NativeGlyph_SelectExtensionAsm:
 ldi r22,1
.Lgs_enter:
 .irp reg,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,28,29
 push r\reg
 .endr
 in r28,_SFR_IO_ADDR(SPL)
 in r29,_SFR_IO_ADDR(SPH)
 sbiw r28,8
 in r0,_SFR_IO_ADDR(SREG)
 cli
 out _SFR_IO_ADDR(SPH),r29
 out _SFR_IO_ADDR(SREG),r0
 out _SFR_IO_ADDR(SPL),r28
 movw r2,r24
 mov r4,r22
 mov r0,r24
 or r0,r25
 brne 1f
 rjmp .Lgs_unknown
1:
 movw r30,r2
 ld r6,Z
 ldd r7,Z+1
 mov r0,r6
 or r0,r7
 brne 1f
 rjmp .Lgs_unknown
1:
 ldd r8,Z+2
 ldd r9,Z+3
 mov r0,r8
 or r0,r9
 brne 1f
 rjmp .Lgs_unknown
1:
 ldd r18,Z+4
 cpi r18,18
 brlo 1f
 rjmp .Lgs_unknown
1:
 mov r11,r18
 ldd r18,Z+5
 cpi r18,4
 brlo 1f
 rjmp .Lgs_unknown
1:
 ldd r18,Z+6
 cpi r18,2
 brlo 1f
 rjmp .Lgs_unknown
1:
 mov r12,r18
 ldd r18,Z+7
 cpi r18,2
 brlo 1f
 rjmp .Lgs_unknown
1:
 clr r10
.Lgs_leading:
 cp r10,r11
 brsh .Lgs_store_first
 movw r26,r6
 add r26,r10
 adc r27,r1
 ld r18,X
 cpi r18,253
 brlo .Lgs_store_first
 brne 1f
 clr r12
 rjmp 2f
1:
 cpi r18,254
 brne 2f
 ldi r18,1
 mov r12,r18
2:
 inc r10
 rjmp .Lgs_leading
.Lgs_store_first:
 movw r30,r2
 std Z+8,r10
.Lgs_trailing:
 cp r10,r11
 brsh .Lgs_blank
 movw r26,r6
 add r26,r11
 adc r27,r1
 ld r18,-X
 cpi r18,253
 brlo .Lgs_palette
 dec r11
 rjmp .Lgs_trailing
.Lgs_blank:
 clr r24
 clr r25
 rjmp .Lgs_return
.Lgs_palette:
 sub r11,r10
 movw r26,r8
 add r26,r10
 adc r27,r1
 ld r5,X
 mov r18,r5
 cpi r18,4
 brlo 1f
 rjmp .Lgs_unknown
1:
 lsl r18
 lsl r18
 ori r18,128
 mov r13,r18
 mov r20,r11
 adiw r26,1
 dec r20
 breq .Lgs_group
.Lgs_palette_loop:
 ld r18,X+
 cpi r18,4
 brlo 1f
 rjmp .Lgs_unknown
1:
 cp r18,r5
 breq 1f
 clr r13
1:
 dec r20
 brne .Lgs_palette_loop
.Lgs_group:
 movw r30,r2
 ldd r18,Z+7
 lsl r18
 lsl r18
 lsl r18
 ldd r19,Z+5
 lsl r19
 add r18,r19
 add r18,r12
 lsl r18
 subi r18,-2
 mov r14,r18
 clr r15
 rcall .Lgs_word
 movw r14,r24
 mov r0,r14
 or r0,r15
 brne 1f
 rjmp .Lgs_unknown
1:
 rcall .Lgs_limit
 brlo 1f
 rjmp .Lgs_unknown
1:
 rcall .Lgs_current
 mov r12,r24
 ldi r18,1
 add r14,r18
 adc r15,r1
 rcall .Lgs_current
 movw r26,r6
 add r26,r10
 adc r27,r1
 ld r18,X
 cp r18,r12
 brsh 1f
 rjmp .Lgs_unknown
1:
 cp r24,r18
 brsh 1f
 rjmp .Lgs_unknown
1:
 sub r24,r12
 lsr r24
 lsr r24
 lsr r24
 inc r24
 std Y+2,r24
 sub r18,r12
 std Y+3,r18
 lsr r18
 lsr r18
 lsr r18
 inc r18
 add r14,r18
 adc r15,r1
 rcall .Lgs_current
 mov r20,r24
 ldd r19,Y+3
 andi r19,7
 ldi r18,1
 tst r19
 breq 2f
1:
 lsl r18
 dec r19
 brne 1b
2:
 mov r19,r18
 and r19,r20
 brne 1f
 rjmp .Lgs_unknown
1:
 dec r18
 and r18,r20
 std Y+4,r18
 ldd r18,Y+2
 add r14,r18
 adc r15,r1
 rcall .Lgs_current
 /* Exact byte population count of lower present bits. */
 ldd r18,Y+4
 mov r19,r18
 lsr r19
 andi r19,85
 sub r18,r19
 mov r19,r18
 andi r18,51
 lsr r19
 lsr r19
 andi r19,51
 add r18,r19
 mov r19,r18
 swap r19
 andi r19,15
 add r18,r19
 andi r18,15
 add r24,r18
 ldd r18,Y+2
 add r14,r18
 adc r15,r1
 ldd r18,Y+3
 lsr r18
 lsr r18
 lsr r18
 sub r14,r18
 sbc r15,r1
 ldi r18,4
 mul r24,r18
 add r14,r0
 adc r15,r1
 clr r1
 rcall .Lgs_word
 movw r16,r24
 ldi r18,2
 add r14,r18
 adc r15,r1
 rcall .Lgs_word
 movw r14,r16
 movw r16,r24
 rcall .Lgs_limit
 brlo 1f
 rjmp .Lgs_unknown
1:
 mov r0,r16
 or r0,r17
 brne 1f
 rjmp .Lgs_unknown
1:
 ldi r18,2
 cp r1,r16
 cpc r18,r17
 brsh 1f
 rjmp .Lgs_unknown
1:
 rcall .Lgs_current
 std Y+6,r24
 std Y+5,r1
 ldi r18,1
 add r14,r18
 adc r15,r1
 tst r24
 brne .Lgs_variant
 rjmp .Lgs_unknown
.Lgs_variant:
 rcall .Lgs_current
 mov r5,r24
 ldi r18,1
 add r14,r18
 adc r15,r1
 rcall .Lgs_current
 tst r24
 brne 1f
 rjmp .Lgs_unknown
1:
 cpi r24,18
 brlo 1f
 rjmp .Lgs_unknown
1:
 std Y+2,r24
 ldi r18,1
 add r14,r18
 adc r15,r1
 clr r18
 sbrc r5,7
 rjmp 1f
 mov r18,r24
 subi r18,-3
 lsr r18
 lsr r18
1:
 std Y+7,r18
 add r18,r24
 dec r18
 std Y+8,r18
 cp r5,r13
 brne .Lgs_next_variant
 cp r24,r11
 brne .Lgs_next_variant
 clr r12
.Lgs_compare:
 ldd r18,Y+8
 cp r12,r18
 brsh .Lgs_match
 ldd r19,Y+7
 cp r12,r19
 brsh .Lgs_tile_byte
 mov r18,r12
 lsl r18
 lsl r18
 mov r19,r11
 sub r19,r18
 cpi r19,4
 brlo 1f
 ldi r19,4
1:
 movw r26,r8
 add r26,r10
 adc r27,r1
 add r26,r18
 adc r27,r1
 add r26,r19
 adc r27,r1
 clr r5
2:
 ld r18,-X
 lsl r5
 lsl r5
 or r5,r18
 dec r19
 brne 2b
 rjmp .Lgs_compare_byte
.Lgs_tile_byte:
 mov r18,r12
 sub r18,r19
 inc r18
 add r18,r10
 movw r26,r6
 add r26,r18
 adc r27,r1
 ld r5,X
.Lgs_compare_byte:
 movw r24,r14
 add r24,r12
 adc r25,r1
 rcall .Lgs_read
 cp r24,r5
 brne .Lgs_next_variant
 inc r12
 rjmp .Lgs_compare
.Lgs_match:
 ldd r18,Y+5
 movw r24,r16
 add r24,r18
 adc r25,r1
 rjmp .Lgs_return
.Lgs_next_variant:
 ldd r18,Y+8
 add r14,r18
 adc r15,r1
 ldd r18,Y+5
 inc r18
 std Y+5,r18
 ldd r19,Y+6
 cp r18,r19
 brsh .Lgs_unknown
 rjmp .Lgs_variant
.Lgs_unknown:
 ldi r24,255
 ldi r25,255
.Lgs_return:
 adiw r28,8
 in r0,_SFR_IO_ADDR(SREG)
 cli
 out _SFR_IO_ADDR(SPH),r29
 out _SFR_IO_ADDR(SREG),r0
 out _SFR_IO_ADDR(SPL),r28
 .irp reg,29,28,17,16,15,14,13,12,11,10,9,8,7,6,5,4,3,2
 pop r\reg
 .endr
 ret
/* C flag iff current14 is below the catalog limit. */
.Lgs_limit:
 ldi r18,14
 tst r4
 breq 1f
 ldi r18,6
1:
 cp r14,r1
 cpc r15,r18
 ret
/* Little-endian word at current14; temporary5, address unchanged. */
.Lgs_word:
 tst r4
 brne .Lgs_extension_word
 movw r24,r14
 subi r25,hi8(-0xd200)
 call PO_TableByte
 mov r5,r24
 movw r24,r14
 adiw r24,1
 subi r25,hi8(-0xd200)
 call PO_TableByte
 mov r25,r24
 mov r24,r5
 ret
.Lgs_extension_word:
 movw r24,r14
 rcall .Lgs_read
 mov r5,r24
 movw r24,r14
 adiw r24,1
 rcall .Lgs_read
 mov r25,r24
 mov r24,r5
 ret
.Lgs_current:
 movw r24,r14
/* The original base reader wraps virtual+offset at16 bits. The extension
 * reader rejects offsets>=1536 with po_error32 and no table access. */
.Lgs_read:
 tst r4
 brne .Lgs_extension_read
 subi r25,hi8(-0xd200)
 jmp PO_TableByte
.Lgs_extension_read:
 cpi r25,6
 brlo 2f
 ldi r24,32
 sts po_error,r24
 clr r24
 ret
2:
 subi r25,hi8(-0xda00)
 jmp PO_TableByte
.size PO_NativeGlyph_Select,.-PO_NativeGlyph_Select
