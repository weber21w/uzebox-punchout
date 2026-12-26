/* Exact physical strip/palette load; original C remains the reference.
 * ABI glyph24,band22,scratch20. Invalid calls are a no-frame leaf.
 * Saved anchors: glyph2,scratch4,band6,count8. Three local attribute bytes.
 */
#include <avr/io.h>
.section .text.PO_NativeGlyph_Load,"ax",@progbits
.global PO_NativeGlyph_Load
.type PO_NativeGlyph_Load,@function
PO_NativeGlyph_Load:
 mov r0,r24
 or r0,r25
 breq .Lgload_bad
 mov r0,r20
 or r0,r21
 breq .Lgload_bad
 movw r30,r24
 ldd r18,Z+7
 cpi r18,2
 brsh .Lgload_bad
 tst r18
 brne .Lgload_check_ref
 cpi r22,11
 brlo .Lgload_bad
 cpi r22,28
 brlo .Lgload_enter
 rjmp .Lgload_bad
.Lgload_check_ref:
 cpi r22,24
 breq .Lgload_enter
 cpi r22,17
 brlo .Lgload_bad
 cpi r22,23
 brlo .Lgload_enter
.Lgload_bad:
 clr r24
 ret
.Lgload_enter:
 .irp reg,2,3,4,5,6,8,28,29
 push r\reg
 .endr
 push r1
 push r1
 push r1
 in r28,_SFR_IO_ADDR(SPL)
 in r29,_SFR_IO_ADDR(SPH)
 movw r2,r24
 movw r4,r20
 mov r6,r22
 tst r18
 brne .Lgload_ref
 cpi r22,27
 breq .Lgload_feet
 ldi r18,5
 mov r8,r18
 subi r22,11
 mul r22,r18
 mov r24,r0
 clr r1
 rjmp .Lgload_read_strip
.Lgload_feet:
 ldi r18,8
 mov r8,r18
 ldi r24,197
 movw r22,r4
 ldi r20,2
 call PO_NativeGlyph_ShadowRead
 ldi r24,80
 movw r22,r4
 subi r22,lo8(-2)
 sbci r23,hi8(-2)
 ldi r20,5
 call PO_NativeGlyph_ShadowRead
 ldi r24,199
 movw r22,r4
 subi r22,lo8(-7)
 sbci r23,hi8(-7)
 ldi r20,1
 call PO_NativeGlyph_ShadowRead
 rjmp .Lgload_palettes
.Lgload_ref:
 cpi r22,24
 brne .Lgload_ref_main
 ldi r18,8
 mov r8,r18
 ldi r24,203
 rjmp .Lgload_read_strip
.Lgload_ref_main:
 ldi r18,17
 mov r8,r18
 subi r22,17
 mul r22,r18
 mov r24,r0
 clr r1
 subi r24,lo8(-95)
.Lgload_read_strip:
 movw r22,r4
 mov r20,r8
 call PO_NativeGlyph_ShadowRead
.Lgload_palettes:
 movw r26,r4
 adiw r26,17
 mov r18,r8
 ldi r19,3
1:
 st X+,r19
 dec r18
 brne 1b
 /* Reload actor after scratch writes, preserving legal g/scratch aliases. */
 movw r30,r2
 ldd r18,Z+7
 tst r18
 breq .Lgload_commit
 mov r18,r6
 subi r18,17
 cpi r18,3
 brsh .Lgload_commit
 ldi r24,200
 movw r22,r28
 subi r22,lo8(-1)
 sbci r23,hi8(-1)
 ldi r20,3
 call PO_NativeGlyph_ShadowRead
 movw r26,r4
 adiw r26,19
 mov r18,r6
 cpi r18,17
 brne 1f
 ldi r18,1
 st X+,r18
 st X,r18
1:
 movw r26,r4
 adiw r26,21
 movw r30,r28
 adiw r30,1
 ldi r18,3
.Lgload_attr:
 ld r19,Z+
 sbrc r6,1
 swap r19
 mov r20,r19
 andi r20,3
 st X+,r20
 st X+,r20
 lsr r19
 lsr r19
 andi r19,3
 st X+,r19
 st X+,r19
 dec r18
 brne .Lgload_attr
.Lgload_commit:
 movw r30,r2
 st Z,r4
 std Z+1,r5
 movw r24,r4
 adiw r24,17
 std Z+2,r24
 std Z+3,r25
 std Z+4,r8
 ldi r24,255
 std Z+8,r24
 pop r0
 pop r0
 pop r0
 .irp reg,29,28,8,6,5,4,3,2
 pop r\reg
 .endr
 ldi r24,1
 ret
.size PO_NativeGlyph_Load,.-PO_NativeGlyph_Load
