/* Hybrid semantic-role glyph producer: immutable flash data, mutable row. */
#include "NativeTaggedGlyph.h"
.section .text.PO_NativeTaggedGlyph_Draw,"ax",@progbits
.global PO_NativeTaggedGlyph_Draw
.type PO_NativeTaggedGlyph_Draw,@function
PO_NativeTaggedGlyph_Draw:
 mov r0,r24
 or r0,r25
 breq .Ltag_bad
 tst r16
 brne .Ltag_bad
 tst r17
 breq .Ltag_bad
 cpi r20,PO_TAGGED_GLYPH_ROW_BYTES
 brsh .Ltag_good
 tst r18
 breq .Ltag_good
 movw r30,r22
 lpm r19,Z+
 cpi r19,PO_TAGGED_GLYPH_ROW_BYTES+1
 brsh .Ltag_bad
 tst r19
 breq .Ltag_good
 cp r18,r19
 brlo .Ltag_span
 mov r18,r19
.Ltag_span:
 ldi r19,PO_TAGGED_GLYPH_ROW_BYTES
 sub r19,r20
 cp r18,r19
 brlo .Ltag_begin
 mov r18,r19
 rjmp .Ltag_begin
.Ltag_bad:
 clr r24
 ret
.Ltag_good:
 ldi r24,1
 ret
.Ltag_begin:
 push r28
 push r29
 mov r29,r17
 movw r26,r24
 add r26,r20
 adc r27,r1
.Ltag_command:
 lpm r21,Z+
 cpi r21,15
 breq .Ltag_long_skip
 mov r19,r21
 andi r19,15
 inc r19
 mov r28,r21
 swap r28
 andi r28,15
 cpi r28,13
 breq .Ltag_literal
 brsh .Ltag_bad_saved
 cp r19,r18
 brlo .Ltag_run_size
 mov r19,r18
.Ltag_run_size:
 sub r18,r19
 tst r28
 breq .Ltag_skip
 ld r0,Y
.Ltag_fill:
 st X+,r0
 dec r19
 brne .Ltag_fill
 rjmp .Ltag_more
.Ltag_long_skip:
 lpm r19,Z+
 cpi r19,209
 brsh .Ltag_bad_saved
 subi r19,-16
 cp r19,r18
 brlo .Ltag_long_size
 mov r19,r18
.Ltag_long_size:
 sub r18,r19
.Ltag_skip:
 add r26,r19
 adc r27,r1
.Ltag_more:
 tst r18
 breq .Ltag_done
 rjmp .Ltag_command
.macro tagged_pixel
 mov r28,r21
 andi r28,15
 ld r0,Y
 cpse r28,r1
 st X+,r0
 brne .Ltag_advanced_\@
 adiw r26,1
.Ltag_advanced_\@:
.endm
.Ltag_literal:
 cp r19,r18
 brlo .Ltag_literal_size
 mov r19,r18
.Ltag_literal_size:
 sub r18,r19
.Ltag_literal_pair:
 lpm r21,Z+
 tagged_pixel
 dec r19
 breq .Ltag_more
 swap r21
 tagged_pixel
 dec r19
 brne .Ltag_literal_pair
 rjmp .Ltag_more
.Ltag_bad_saved:
 pop r29
 pop r28
 clr r24
 ret
.Ltag_done:
 pop r29
 pop r28
 ldi r24,1
 ret
.size PO_NativeTaggedGlyph_Draw,.-PO_NativeTaggedGlyph_Draw
.section .text.PO_NativeTaggedGlyph_DrawCase,"ax",@progbits
.global PO_NativeTaggedGlyph_DrawCase
.type PO_NativeTaggedGlyph_DrawCase,@function
PO_NativeTaggedGlyph_DrawCase:
 ldi r21,hi8(PO_NativeTaggedCatalog_CaseCount)
 cpi r22,lo8(PO_NativeTaggedCatalog_CaseCount)
 cpc r23,r21
 brsh .Ltag_case_bad
 push r16
 push r17
 movw r16,r18
 mov r18,r20
 movw r30,r22
 lsl r30
 rol r31
 add r30,r22
 adc r31,r23
 subi r30,lo8(-(PO_NativeTaggedCatalog_Cases))
 sbci r31,hi8(-(PO_NativeTaggedCatalog_Cases))
 lpm r22,Z+
 lpm r23,Z+
 lpm r20,Z
 subi r22,lo8(-(PO_NativeTaggedCatalog_Data))
 sbci r23,hi8(-(PO_NativeTaggedCatalog_Data))
 call PO_NativeTaggedGlyph_Draw
 pop r17
 pop r16
 ret
.Ltag_case_bad:
 clr r24
 ret
.size PO_NativeTaggedGlyph_DrawCase,.-PO_NativeTaggedGlyph_DrawCase
.section .text.PO_NativeTaggedGlyph_BuildPalette,"ax",@progbits
.global PO_NativeTaggedGlyph_BuildPalette
.type PO_NativeTaggedGlyph_BuildPalette,@function
PO_NativeTaggedGlyph_BuildPalette:
 tst r24
 brne .Ltag_palette_bad
 tst r25
 breq .Ltag_palette_bad
 mov r0,r22
 or r0,r23
 breq .Ltag_palette_bad
 mov r0,r20
 or r0,r21
 breq .Ltag_palette_bad
 push r28
 push r29
 movw r28,r24
 movw r24,r22
 movw r22,r20
 ldi r30,lo8(PO_NativeTaggedCatalog_Roles)
 ldi r31,hi8(PO_NativeTaggedCatalog_Roles)
 ldi r18,PO_TAGGED_GLYPH_ROLE_COUNT
 st Y+,r1
.Ltag_palette_role:
 lpm r19,Z+
 lpm r20,Z+
 tst r19
 breq .Ltag_palette_lut
 cpi r19,1
 breq .Ltag_palette_fixed
 cpi r19,2
 breq .Ltag_palette_store
 rjmp .Ltag_palette_bad_saved
.Ltag_palette_fixed:
 cpi r20,16
 brlo .Ltag_palette_bad_saved
 cpi r20,21
 brsh .Ltag_palette_bad_saved
 subi r20,16
 movw r26,r22
 rjmp .Ltag_palette_load
.Ltag_palette_lut:
 movw r26,r24
.Ltag_palette_load:
 add r26,r20
 adc r27,r1
 ld r20,X
.Ltag_palette_store:
 st Y+,r20
 dec r18
 brne .Ltag_palette_role
 pop r29
 pop r28
 ldi r24,1
 ret
.Ltag_palette_bad_saved:
 pop r29
 pop r28
.Ltag_palette_bad:
 clr r24
 ret
.size PO_NativeTaggedGlyph_BuildPalette,.-PO_NativeTaggedGlyph_BuildPalette
