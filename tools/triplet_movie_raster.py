"""Scattered two-bank movie rows with the native 18-clock triplet cadence."""
from probe_128k_round_scanout import raster_source


def source():
    code=raster_source()
    assert code.count('WAIT r19,1241')==1
    code=code.replace('WAIT r19,1241','WAIT r19,1239\n ldi YL,lo8(po_lines+2)\n ldi YH,hi8(po_lines+2)')
    old=''' WAIT r19,90
 dec r14
 brne .Lcropped_next
 sbi _SFR_IO_ADDR(PORTA),4
 jmp .Lend_sync
.Lcropped_next:
 nop
 nop
 rjmp .Lcropped_row
'''
    new=''' dec r14
 breq .Lscatter_done
 /* Aligned word pointers cover all 128 KiB in two SRAM bytes. */
 ld r12,Y+
 ld r13,Y+
 lsl r12
 rol r13
 clr r20
 rol r20
 sbi _SFR_IO_ADDR(PORTA),4
 cbi _SFR_IO_ADDR(PORTA),4
 ldi r18,3
 out _SFR_IO_ADDR(SPDR),r18
 WAIT r19,15
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,15
 out _SFR_IO_ADDR(SPDR),r13
 WAIT r19,15
 out _SFR_IO_ADDR(SPDR),r12
 WAIT r19,15
 ldi r18,255
 out _SFR_IO_ADDR(SPDR),r18
 WAIT r19,14
 rjmp .Lcropped_row
.Lscatter_done:
 WAIT r19,89
 sbi _SFR_IO_ADDR(PORTA),4
 jmp .Lend_sync
'''
    assert code.count(old)==1
    return code.replace(old,new)
