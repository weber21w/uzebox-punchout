/*
 *  Bootloader interface library
 *  Copyright (C) 2018 Sandor Zsuga (Jubatian)
 *
 *  This program is free software: you can redistribute it and/or modify
 *  it under the terms of the GNU General Public License as published by
 *  the Free Software Foundation, either version 3 of the License, or
 *  (at your option) any later version.
 *
 *  This program is distributed in the hope that it will be useful,
 *  but WITHOUT ANY WARRANTY; without even the implied warranty of
 *  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 *  GNU General Public License for more details.
 *
 *  You should have received a copy of the GNU General Public License
 *  along with this program.  If not, see <http://www.gnu.org/licenses/>.
*/



/* Read-only game wrapper: requires bootloader 5.0.06+. */
#include <avr/io.h>
.section .text
.equ	BL_Initialize,           0xF000
.equ	BL_Signature,            0xF002
.equ	BL_Version,              0xF006
.equ	BL_SD_CRC7_Byte,         0xF008
.equ	BL_SD_CRC16_Byte,        0xF00A
.equ	BL_SD_Wait_FF,           0xF00C
.equ	BL_SD_Command,           0xF00E
.equ	BL_SD_Release,           0xF010
.equ	BL_SD_Init,              0xF012
.equ	BL_SD_Read_Sector,       0xF014
.equ	BL_SD_Read_Sector_Rt,    0xF016
.equ	BL_FAT_Init,             0xF01C
.equ	BL_FAT_Get_Sector,       0xF01E
.equ	BL_FAT_Read_Sector,      0xF020
.equ	BL_FAT_Next_Sector,      0xF024
.equ	BL_FAT_Reset_Sector,     0xF026
.equ	BL_FAT_Select_Root,      0xF028
.equ	BL_FAT_Select_Cluster,   0xF02A
.equ	BL_FAT_Get_File_Cluster, 0xF02C
.equ	BL_Bootld_Request,       0xF030



bootlib_hasloader:

	push  r24
	push  ZL
	push  ZH
	ldi   ZL,      lo8(BL_Signature)
	ldi   ZH,      hi8(BL_Signature)
	lpm   r24,     Z+
	subi  r24,     0xB0
	lpm   r24,     Z+
	sbci  r24,     0x07
	lpm   r24,     Z+
	sbci  r24,     0x10
	lpm   r24,     Z+
	sbci  r24,     0xAD
	brne  bootlib_hasloader_nl
	lpm   r24,     Z+      ; Version high
	cpi   r24,     0x50
	brcs  bootlib_hasloader_nl
	brne  bootlib_hasloader_ok
	lpm   r24,     Z+      ; Version low
	cpi   r24,     0x06
	brcs  bootlib_hasloader_nl
bootlib_hasloader_ok:
	sec
	rjmp  .+2
bootlib_hasloader_nl:
	clc
	pop   ZH
	pop   ZL
	pop   r24
	ret




.global FS_Init
FS_Init:
 rcall bootlib_hasloader
 brcs 1f
 ldi r24,255
 ret
1: call BL_FAT_Init
 rjmp SPI_Set_Max
SPI_Set_SD:
 ldi ZL,(1<<MSTR)|(1<<SPE)|(1<<SPR0)
 rjmp SPI_Set_Rate
SPI_Set_Max:
 ldi ZL,(1<<MSTR)|(1<<SPE)
SPI_Set_Rate:
 out _SFR_IO_ADDR(SPCR),ZL
 ldi ZL,(1<<SPI2X)
 out _SFR_IO_ADDR(SPSR),ZL
 ret
.global FS_Read_Sector
FS_Read_Sector:
 rcall SPI_Set_SD
 call BL_FAT_Read_Sector
 rjmp SPI_Set_Max
.global FS_Next_Sector
FS_Next_Sector:
 rcall SPI_Set_SD
 call BL_FAT_Next_Sector
 rjmp SPI_Set_Max
.global FS_Select_Root
FS_Select_Root:
 jmp BL_FAT_Select_Root
.global FS_Select_Cluster
FS_Select_Cluster:
 jmp BL_FAT_Select_Cluster
FS_Get_File_Cluster:
 jmp BL_FAT_Get_File_Cluster
sdlib_get_secbuf:
 movw ZL,r10
 ldd r0,Z+1
 ldd ZH,Z+2
 mov ZL,r0
 ret
.global FS_Find
FS_Find:

	push  r2
	push  r3
	push  r4
	push  r5
	push  r6
	push  r7
	push  r8
	push  r9
	push  r10
	push  r11
	push  r12
	movw  r8,      r22     ; r9:r8: chars 0-1
	movw  r6,      r20     ; r7:r6: chars 2-3
	movw  r4,      r18     ; r5:r4: chars 4-5
	movw  r2,      r16     ; r3:r2: chars 6-7
	movw  r10,     r24     ; r11:r10: SD data structure pointer

	rcall FS_Select_Root

	ldi   r16,     0xFF
	ldi   r17,     0xFF    ; Current directory entry
	clr   r12              ; First sector will be loaded

FAT_Find_loop:

	subi  r16,     0xFF
	sbci  r17,     0xFF

	; If dir. entry low 4 bits are zero, that's the beginning of a 512
	; byte sector which has to be loaded.

	movw  XL,      r16
	andi  XL,      0x0F
	brne  FAT_Find_secloaded

	sbrs  r12,     7
	rjmp  FAT_Find_nextsec
	movw  r24,     r10
	rcall FS_Next_Sector
	cpi   r24,     0x00
	brne  FAT_Find_ret_zero
FAT_Find_nextsec:
	movw  r24,     r10
	rcall FS_Read_Sector
	cpi   r24,     0x00
	brne  FAT_Find_ret_zero
	dec   r12              ; Further sectors will be loaded (sets bit7)

FAT_Find_secloaded:

	; The appropriate sector of the root directory is loaded in the
	; sector buffer. Try to match the file.

	rcall sdlib_get_secbuf
	mov   XL,      r16
	andi  XL,      0x0F
	ldi   XH,      32
	mul   XL,      XH
	add   ZL,      r0
	adc   ZH,      r1      ; Address of directory entry
	clr   r1

	movw  r24,     r10
	movw  r22,     ZL
	push  ZL
	push  ZH
	rcall FS_Get_File_Cluster
	pop   ZH
	pop   ZL

	cp    r22,     r1      ; (r1 is zero)
	cpc   r23,     r1
	cpc   r24,     r1
	cpc   r25,     r1
	breq  FAT_Find_loop    ; Start cluster zero: Invalid entry, continue

	ldd   r0,      Z + 0   ; Char 0 match?
	cp    r0,      r9
	ldd   r0,      Z + 1   ; Char 1 match?
	cpc   r0,      r8
	ldd   r0,      Z + 2   ; Char 2 match?
	cpc   r0,      r7
	ldd   r0,      Z + 3   ; Char 3 match?
	cpc   r0,      r6
	ldd   r0,      Z + 4   ; Char 4 match?
	cpc   r0,      r5
	ldd   r0,      Z + 5   ; Char 5 match?
	cpc   r0,      r4
	ldd   r0,      Z + 6   ; Char 6 match?
	cpc   r0,      r3
	ldd   r0,      Z + 7   ; Char 7 match?
	cpc   r0,      r2
	ldd   r0,      Z + 8   ; Ext 0 match?
	cpc   r0,      r15
	ldd   r0,      Z + 9   ; Ext 1 match?
	cpc   r0,      r14
	ldd   r0,      Z + 10  ; Ext 2 match?
	cpc   r0,      r13
	brne  FAT_Find_loop

	; File matches. Return.

FAT_Find_ret:

	movw  r16,     r2
	pop   r12
	pop   r11
	pop   r10
	pop   r9
	pop   r8
	pop   r7
	pop   r6
	pop   r5
	pop   r4
	pop   r3
	pop   r2
	ret

FAT_Find_ret_zero:

	clr   r22
	clr   r23
	movw  r24,     r22
	rjmp  FAT_Find_ret



