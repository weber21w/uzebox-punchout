/* Private joined-producer memo: two ten-byte actor records at work+348.
 * Key = actor, band, full viewport, bank, incoming latch, epoch.
 * Value = exact class ID and physical first-tile bias. No saved regs/static.
 * Begin is mandatory after changes to the immutable OAM/shadow/image inputs.
 * Glyph is AVR ABI: tiles0,palettes2,count4,bank5,high6,actor7,first8.
 */
.section .text.PO_NativeFightRows_MemoBegin,"ax",@progbits
.global PO_NativeFightRows_MemoBegin
.type PO_NativeFightRows_MemoBegin,@function
PO_NativeFightRows_MemoBegin:
 mov r0,r24
 or r0,r25
 breq .Lbegin_bad
 cpi r23,1
 brlo .Lbegin_bad
 brne .Lbegin_ok
 cpi r22,112
 brlo .Lbegin_bad
.Lbegin_ok:
 movw r30,r24
 subi r30,lo8(-348)
 sbci r31,hi8(-348)
 st Z,r1
 std Z+10,r1
 ldi r24,1
 ret
.Lbegin_bad:
 clr r24
 ret
.size PO_NativeFightRows_MemoBegin,.-PO_NativeFightRows_MemoBegin

.section .text.PO_NativeFightGlyph_MemoProbe,"ax",@progbits
.global PO_NativeFightGlyph_MemoProbe
.type PO_NativeFightGlyph_MemoProbe,@function
PO_NativeFightGlyph_MemoProbe:
 movw r30,r18
 subi r30,lo8(-348)
 sbci r31,hi8(-348)
 movw r26,r24
 adiw r26,5
 ld r19,X
 adiw r26,2
 ld r21,X+
 cpi r21,2
 brsh .Lmemo_miss
 tst r21
 breq 1f
 adiw r30,10
1:
 ld r18,Z
 cpi r18,167
 brne .Lmemo_miss
 ldd r18,Z+1
 cp r18,r22
 brne .Lmemo_miss
 ldd r18,Z+2
 cp r18,r20
 brne .Lmemo_miss
 ldd r18,Z+3
 cp r18,r19
 brne .Lmemo_miss
 ldd r18,Z+4
 cp r18,r16
 brne .Lmemo_miss
 lds r23,po_epoch
 ldd r18,Z+8
 cp r18,r23
 brne .Lmemo_miss
 ldd r24,Z+5
 ldd r25,Z+6
 ldd r18,Z+7
 st X,r18
 ret
.Lmemo_miss:
 ldi r24,255
 ldi r25,255
 ret
.size PO_NativeFightGlyph_MemoProbe,.-PO_NativeFightGlyph_MemoProbe

.section .text.PO_NativeFightGlyph_MemoStore,"ax",@progbits
.global PO_NativeFightGlyph_MemoStore
.type PO_NativeFightGlyph_MemoStore,@function
PO_NativeFightGlyph_MemoStore:
 movw r30,r18
 subi r30,lo8(-348)
 sbci r31,hi8(-348)
 movw r26,r24
 adiw r26,5
 ld r19,X
 adiw r26,2
 ld r21,X+
 cpi r21,2
 brsh .Lmemo_store_done
 tst r21
 breq 1f
 adiw r30,10
1:
 st Z,r1
 std Z+1,r22
 std Z+2,r20
 std Z+3,r19
 std Z+4,r16
 std Z+5,r14
 std Z+6,r15
 ld r18,X
 std Z+7,r18
 std Z+8,r12
 ldi r18,167
 st Z,r18
.Lmemo_store_done:
 ret
.size PO_NativeFightGlyph_MemoStore,.-PO_NativeFightGlyph_MemoStore
