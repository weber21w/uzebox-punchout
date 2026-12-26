/* Packed complete case directory; existing pixel and palette leaves unchanged. */
#include "NativePackedGlyphCase.h"
.section .text.PO_NativePackedGlyph_DrawCase,"ax",@progbits
.global PO_NativePackedGlyph_DrawCase
.type PO_NativePackedGlyph_DrawCase,@function
PO_NativePackedGlyph_DrawCase:
 ldi r21,hi8(PO_NativeTaggedCatalog_CaseCount)
 cpi r22,lo8(PO_NativeTaggedCatalog_CaseCount)
 cpc r23,r21
 brlo .Lpacked_valid
 clr r24
 ret
.Lpacked_valid:
 push r16
 push r17
 push r28
 push r29
 push r20
 movw r16,r18
 movw r28,r24
 ldi r21,hi8(PO_PACKED_GLYPH_LEGACY_COUNT)
 cpi r22,lo8(PO_PACKED_GLYPH_LEGACY_COUNT)
 cpc r23,r21
 brlo .Lpacked_legacy
 subi r22,lo8(PO_PACKED_GLYPH_LEGACY_COUNT)
 sbci r23,hi8(PO_PACKED_GLYPH_LEGACY_COUNT)
 ldi r21,hi8(PO_PACKED_GLYPH_MAC_COUNT)
 cpi r22,lo8(PO_PACKED_GLYPH_MAC_COUNT)
 cpc r23,r21
 brlo .Lpacked_mac
 subi r22,lo8(PO_PACKED_GLYPH_MAC_COUNT)
 sbci r23,hi8(PO_PACKED_GLYPH_MAC_COUNT)
 ldi r21,hi8(PO_PACKED_GLYPH_EDGE_COUNT)
 cpi r22,lo8(PO_PACKED_GLYPH_EDGE_COUNT)
 cpc r23,r21
 brlo .Lpacked_edge
 subi r22,lo8(PO_PACKED_GLYPH_EDGE_COUNT)
 sbci r23,hi8(PO_PACKED_GLYPH_EDGE_COUNT)
 ldi r21,20
 ldi r20,14
 ldi r19,63
 ldi r30,lo8(PO_NativePackedGlyph_Referee)
 ldi r31,hi8(PO_NativePackedGlyph_Referee)
 rjmp .Lpacked_address
.Lpacked_legacy:
 ldi r21,22
 ldi r20,14
 ldi r19,255
 ldi r30,lo8(PO_NativePackedGlyph_Legacy)
 ldi r31,hi8(PO_NativePackedGlyph_Legacy)
 rjmp .Lpacked_address
.Lpacked_mac:
 ldi r21,19
 ldi r20,14
 ldi r19,31
 ldi r30,lo8(PO_NativePackedGlyph_Mac)
 ldi r31,hi8(PO_NativePackedGlyph_Mac)
 rjmp .Lpacked_address
.Lpacked_edge:
 ldi r21,14
 ldi r20,11
 ldi r19,7
 ldi r30,lo8(PO_NativePackedGlyph_Edge)
 ldi r31,hi8(PO_NativePackedGlyph_Edge)
.Lpacked_address:
 mul r22,r21
 movw r26,r0
 mul r23,r21
 add r27,r0
 clr r1
 mov r18,r26
 andi r18,7
 .rept 3
 lsr r27
 ror r26
 .endr
 add r30,r26
 adc r31,r27
 lpm r22,Z+
 lpm r23,Z+
 lpm r24,Z+
 lpm r25,Z
 tst r18
 breq .Lpacked_extract
.Lpacked_align:
 lsr r25
 ror r24
 ror r23
 ror r22
 dec r18
 brne .Lpacked_align
.Lpacked_extract:
 cpi r20,11
 breq .Lpacked_edge_extract
 mov r18,r23
 swap r18
 lsr r18
 lsr r18
 andi r18,3
 lsl r24
 lsl r24
 or r24,r18
 and r24,r19
 andi r23,63
 rjmp .Lpacked_draw
.Lpacked_edge_extract:
 mov r24,r23
 lsr r24
 lsr r24
 lsr r24
 andi r24,7
 andi r23,7
.Lpacked_draw:
 mov r20,r24
 pop r18
 movw r24,r28
 subi r22,lo8(-(PO_NativeTaggedCatalog_Data))
 sbci r23,hi8(-(PO_NativeTaggedCatalog_Data))
 call PO_NativeTaggedGlyph_Draw
 pop r29
 pop r28
 pop r17
 pop r16
 ret
.size PO_NativePackedGlyph_DrawCase,.-PO_NativePackedGlyph_DrawCase
