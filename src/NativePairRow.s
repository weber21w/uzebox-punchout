/* C ABI row25:24, packet23:22, length20 -> bool24. r1 stays zero.
 * Validate all ranges/aliasing and the entire bitmap length before publishing
 * any output byte. Only Y needs saving, and only on successful decode paths.
 */
#include <avr/io.h>
#include "NativePairRow.h"
.section .text.PO_NativePairRow_Expand,"ax",@progbits
.global PO_NativePairRow_Expand
.type PO_NativePairRow_Expand,@function
.macro pair_need branch
 \branch 1f
 rjmp .Lpair_bad
1:
.endm
PO_NativePairRow_Expand:
 cpi r20,PO_PAIR_ROW_MASK_BYTES
 pair_need brsh
 cpi r20,PO_PAIR_ROW_MAX_PACKET+1
 pair_need brlo
 cpi r25,1
 pair_need brsh
 cpi r25,hi8(RAMEND+1)
 pair_need brlo
 movw r18,r24
 subi r18,lo8(-PO_PAIR_ROW_BYTES)
 sbci r19,hi8(-PO_PAIR_ROW_BYTES)
 ldi r21,hi8(RAMEND+1)
 cp r1,r18
 cpc r21,r19
 pair_need brsh
 cpi r23,1
 pair_need brsh
 cpi r23,hi8(RAMEND+1)
 pair_need brlo
 movw r26,r22
 add r26,r20
 adc r27,r1
 ldi r21,hi8(RAMEND+1)
 cp r1,r26
 cpc r21,r27
 pair_need brsh
 cp r24,r26
 cpc r25,r27
 brsh .Lpair_disjoint
 cp r22,r18
 cpc r23,r19
 pair_need brsh
.Lpair_disjoint:
 /* Neither input nor output may alias our two saved-Y bytes or any live
  * caller stack. Interrupts are already disabled by the video caller. */
 in r21,_SFR_IO_ADDR(SPL)
 in r0,_SFR_IO_ADDR(SPH)
 subi r21,1
 sbc r0,r1
 cp r21,r18
 cpc r0,r19
 pair_need brsh
 cp r21,r26
 cpc r0,r27
 pair_need brsh
 cpi r20,PO_PAIR_ROW_BYTES
 brne .Lpair_bitmap_check
 push r28
 push r29
 movw r28,r24
 movw r26,r22
 ldi r18,15
.Lpair_raw:
 .rept 8
 ld r0,X+
 st Y+,r0
 .endr
 dec r18
 brne .Lpair_raw
 rjmp .Lpair_good
.Lpair_bitmap_check:
 movw r26,r22
 ldi r19,PO_PAIR_ROW_MASK_BYTES
 clr r21
.Lpair_count:
 ld r18,X+
 .rept 8
 lsr r18
 adc r21,r1
 .endr
 dec r19
 brne .Lpair_count
 subi r20,PO_PAIR_ROW_MASK_BYTES
 cp r21,r20
 pair_need breq
 push r28
 push r29
 movw r28,r24
 movw r30,r22
 ldi r19,PO_PAIR_ROW_MASK_BYTES
.Lpair_expand:
 ld r18,Z+
 .irp bit,0,1,2,3,4,5,6,7
 clr r0
 sbrc r18,\bit
 ld r0,X+
 st Y+,r0
 .endr
 dec r19
 brne .Lpair_expand
.Lpair_good:
 pop r29
 pop r28
 ldi r24,1
 ret
.Lpair_bad:
 clr r24
 ret
.size PO_NativePairRow_Expand,.-PO_NativePairRow_Expand
