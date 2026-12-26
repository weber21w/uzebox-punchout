/* Post-initialization SD transfers at the RAM bus rate. Card initialization
 * still uses the bootloader's original slow-clock sequence. CRC checking
 * remains in the bootloader's sector reader. */
#include <avr/io.h>
.section .text.FS_Next_Sector_Fast,"ax",@progbits
.global FS_Next_Sector_Fast
FS_Next_Sector_Fast:
 ldi r30,(1<<MSTR)|(1<<SPE)
 out _SFR_IO_ADDR(SPCR),r30
 ldi r30,(1<<SPI2X)
 out _SFR_IO_ADDR(SPSR),r30
 jmp 0xF024
.section .text.TMI_FS_GetSector,"ax",@progbits
.global TMI_FS_GetSector
TMI_FS_GetSector:
 jmp 0xF01E
.section .text.TMI_SD_Command,"ax",@progbits
.global TMI_SD_Command
TMI_SD_Command:
 jmp 0xF00E
.section .text.TMI_SD_WaitFF,"ax",@progbits
.global TMI_SD_WaitFF
TMI_SD_WaitFF:
 jmp 0xF00C
.section .text.TMI_SD_Release,"ax",@progbits
.global TMI_SD_Release
TMI_SD_Release:
 jmp 0xF010
