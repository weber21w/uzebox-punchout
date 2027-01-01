/* Read-only game bootlib wrapper (bootloader 5.0.06+) specialized for PUNCHOUT.UZE. */
#include <avr/io.h>
.section .text.PlayableBootlib,"ax",@progbits
.equ BL_Signature,            0xF002
.equ BL_FAT_Init,             0xF01C
.equ BL_FAT_Select_Root,      0xF028
.equ BL_FAT_Select_Cluster,   0xF02A
.equ BL_FAT_Get_File_Cluster, 0xF02C

po_filename:
 .ascii "PUNCHOUTUZE"
 .byte 0

/* uint8_t FS_Init_PunchOut(void):
 * Verifies bootloader >= 5.0.06, initializes FAT on global fs (po_lines+384),
 * locates PUNCHOUT.UZE in root directory, selects its cluster, and sets max SPI.
 * Returns 0 on success, 3 if not found, 10+err on FAT_Init failure, 255 if no loader. */
.global FS_Init_PunchOut
FS_Init_PunchOut:
 push r16
 push r17
 ldi r30,lo8(BL_Signature)
 ldi r31,hi8(BL_Signature)
 lpm r24,Z+
 subi r24,0xB0
 lpm r24,Z+
 sbci r24,0x07
 lpm r24,Z+
 sbci r24,0x10
 lpm r24,Z+
 sbci r24,0xAD
 brne .Lf_nobl
 lpm r24,Z+
 cpi r24,0x50
 brlo .Lf_nobl
 brne .Lf_init
 lpm r24,Z+
 cpi r24,0x06
 brsh .Lf_init
.Lf_nobl:
 ldi r24,255
 rjmp .Lf_ret
.Lf_init:
 ldi r24,lo8(po_lines+384)
 ldi r25,hi8(po_lines+384)
 call BL_FAT_Init
 tst r24
 breq .Lf_find
 subi r24,-10
 rjmp .Lf_ret
.Lf_find:
 ldi r24,lo8(po_lines+384)
 ldi r25,hi8(po_lines+384)
 call BL_FAT_Select_Root
 ldi r16,0xFF
 ldi r17,0xFF
.Lf_loop:
 subi r16,0xFF
 sbci r17,0xFF
 mov r24,r16
 andi r24,15
 brne .Lf_loaded
 mov r24,r16
 or r24,r17
 breq .Lf_read
 ldi r24,lo8(po_lines+384)
 ldi r25,hi8(po_lines+384)
 call FS_Next_Sector_Fast
 tst r24
 brne .Lf_notfound
.Lf_read:
 call FS_Read_Sector_Fast
 tst r24
 brne .Lf_notfound
.Lf_loaded:
 mov r24,r16
 andi r24,15
 ldi r25,32
 mul r24,r25
 ldi r26,lo8(po_storage)
 ldi r27,hi8(po_storage)
 add r26,r0
 adc r27,r1
 clr r1
 movw r22,r26
 ldi r24,lo8(po_lines+384)
 ldi r25,hi8(po_lines+384)
 push r26
 push r27
 call BL_FAT_Get_File_Cluster
 pop r27
 pop r26
 mov r20,r22
 or r20,r23
 or r20,r24
 or r20,r25
 breq .Lf_loop
 ldi r30,lo8(po_filename)
 ldi r31,hi8(po_filename)
 ldi r20,11
.Lf_cmp:
 lpm r0,Z+
 ld r21,X+
 cp r0,r21
 brne .Lf_loop
 dec r20
 brne .Lf_cmp
 movw r20,r22
 movw r22,r24
 ldi r24,lo8(po_lines+384)
 ldi r25,hi8(po_lines+384)
 call BL_FAT_Select_Cluster
 ldi r24,(1<<MSTR)|(1<<SPE)
 out _SFR_IO_ADDR(SPCR),r24
 ldi r24,(1<<SPI2X)
 out _SFR_IO_ADDR(SPSR),r24
 clr r24
.Lf_ret:
 pop r17
 pop r16
 ret
.Lf_notfound:
 ldi r24,3
 rjmp .Lf_ret
