/* Fast fosc/2 SD block reader (CMD17 single + CMD18/CMD12 multi-sector) and
 * FAT-sector-cached cluster skipper. Uses bootloader 5.0.06+ init/command/release
 * vectors while keeping all bulk I/O at 14.3 MHz SPI. */
#include <avr/io.h>

.section .text.FS_Next_Sector_Fast,"ax",@progbits
.global FS_Next_Sector_Fast
FS_Next_Sector_Fast:
 ldi r30,(1<<MSTR)|(1<<SPE)
 out _SFR_IO_ADDR(SPCR),r30
 ldi r30,(1<<SPI2X)
 out _SFR_IO_ADDR(SPSR),r30
 jmp 0xF024

/* Single-sector and multi-sector (1..3 blocks into po_storage, po_palette, po_palette+512)
 * readers for the fixed global fs at po_lines+384. */
.section .text.SD_Fast_IO,"ax",@progbits
.global FS_Read_Sector_Fast
FS_Read_Sector_Fast:
 ldi r24,1
.global SD_Read_Multi
SD_Read_Multi:
 push r24                     ; save count
 ldi r24,lo8(po_lines+384)
 ldi r25,hi8(po_lines+384)
 call 0xF01E                  ; FAT_Get_Sector -> r25:r24 (hi), r23:r22 (lo)
 movw r20,r22                 ; r23:r20 = lba
 movw r22,r24
 pop r18                      ; r18 = count
 /* Fall through into SD_Read_Lba_Count */

/* Internal: r23:r20 = 32-bit LBA, r18 = count (1..3). Returns r24 = 0 on ok. */
SD_Read_Lba_Count:
 push r12
 push r13
 push r14
 push r15
 push r16
 push r17
 lds r24,po_lines+384         ; fs.flags
 sbrc r24,1                   ; SDC_FLAGS_SDHC
 rjmp .Lrd_sdhc
 mov r23,r22                  ; SDSC: byte address = lba << 9
 mov r22,r21
 mov r21,r20
 clr r20
 lsl r21
 rol r22
 rol r23
.Lrd_sdhc:
 movw r12,r20
 movw r14,r22                 ; r15:r12 = card address
 mov r16,r18                  ; r16 = count
 ldi r24,(1<<MSTR)|(1<<SPE)
 out _SFR_IO_ADDR(SPCR),r24
 ldi r24,(1<<SPI2X)
 out _SFR_IO_ADDR(SPSR),r24
 ldi r17,2                    ; 2 attempts
.Lrd_try:
 movw r20,r12
 movw r22,r14
 ldi r24,17                   ; CMD17
 cpi r16,1
 breq 1f
 ldi r24,18                   ; CMD18
1:
 call 0xF00E                  ; SD_Command
 tst r24
 brne .Lrd_cmd_fail
 clr r18                      ; block index i = 0
.Lrd_blk:
 call 0xF00C                  ; SD_Wait_FF
 cpi r24,254
 brne .Lrd_tok_fail
 ldi r30,lo8(po_storage)
 ldi r31,hi8(po_storage)
 tst r18
 breq 2f
 clr r30                      ; po_palette is 256B aligned (0x0100)
 ldi r31,hi8(po_palette)
 sbrs r18,0                   ; i==2 -> po_palette+512 (0x0300)
 subi r31,-2
2:
 /* Fast fosc/2 512-byte sector receive + 2 trailing CRC bytes (SPIF-polled, WCOL-safe). */
 ldi r25,255
 out _SFR_IO_ADDR(SPDR),r25
 ldi r20,0
 ldi r21,2
3:
 in r0,_SFR_IO_ADDR(SPSR)
 sbrs r0,SPIF
 rjmp 3b
 in r24,_SFR_IO_ADDR(SPDR)
 out _SFR_IO_ADDR(SPDR),r25
 st Z+,r24
 subi r20,1
 sbci r21,0
 brne 3b
4:
 in r0,_SFR_IO_ADDR(SPSR)
 sbrs r0,SPIF
 rjmp 4b
 in r0,_SFR_IO_ADDR(SPDR)
 out _SFR_IO_ADDR(SPDR),r25
5:
 in r0,_SFR_IO_ADDR(SPSR)
 sbrs r0,SPIF
 rjmp 5b
 in r0,_SFR_IO_ADDR(SPDR)
 inc r18
 cp r18,r16
 brlo .Lrd_blk
 rcall .Lrd_finish
 clr r24
 rjmp .Lrd_done
.Lrd_tok_fail:
 rcall .Lrd_finish
 ldi r24,3
 rjmp .Lrd_retry
.Lrd_cmd_fail:
 call 0xF010                  ; SD_Release
 ldi r24,2
.Lrd_retry:
 dec r17
 brne .Lrd_try
.Lrd_done:
 pop r17
 pop r16
 pop r15
 pop r14
 pop r13
 pop r12
 ret

.Lrd_finish:
 cpi r16,1
 brne SD_Cmd12_Stop
 jmp 0xF010                   ; SD_Release

/* Spec-compliant CMD12 (STOP_TRANSMISSION) + stuff byte + R1 + busy wait + release. */
SD_Cmd12_Stop:
 ldi r24,0x4C
 rcall .Lsd_xchg
 ldi r20,4
1:
 clr r24
 rcall .Lsd_xchg
 dec r20
 brne 1b
 ldi r24,0x61                 ; exact CRC7 for CMD12(0)
 rcall .Lsd_xchg
 ldi r24,255
 rcall .Lsd_xchg              ; stuff byte
 call 0xF00C                  ; SD_Wait_FF -> R1
 ldi r20,0
 ldi r21,0
2:
 ldi r24,255
 rcall .Lsd_xchg              ; wait busy release (0xFF)
 cpi r24,255
 breq 3f
 subi r20,1
 sbci r21,0
 brne 2b
3:
 jmp 0xF010                   ; SD_Release
.Lsd_xchg:
 out _SFR_IO_ADDR(SPDR),r24
4:
 in r0,_SFR_IO_ADDR(SPSR)
 sbrs r0,SPIF
 rjmp 4b
 in r24,_SFR_IO_ADDR(SPDR)
 ret

/* FAT-sector-cached cluster skipper: uint8_t SD_Skip_Fast(uint16_t n)
 * Operates on fixed global fs at po_lines+384, caching fat_sec in po_storage+512..515.
 * 100% fragmentation-safe on FAT16 and FAT32. Returns 0 on ok, 5 on error. */
.global SD_Skip_Fast
SD_Skip_Fast:
 push r16
 push r17
 push r28
 push r29
 movw r16,r24                 ; r17:r16 = n
 ldi r28,lo8(po_lines+384)
 ldi r29,hi8(po_lines+384)    ; Y = &fs
 ldi r30,lo8(po_storage+512)
 ldi r31,hi8(po_storage+512)
 ldi r24,255
 ldi r20,4
0:
 st Z+,r24
 dec r20
 brne 0b
.Lskip_loop:
 mov r24,r16
 or r24,r17
 breq .Lskip_done             ; r24 == 0
 ldd r24,Y+3                  ; csize
 ldd r25,Y+22                 ; csec
 sub r24,r25                  ; rem = csize - csec
 cp r16,r24
 cpc r17,r1
 brsh .Lskip_clus
 add r25,r16
 std Y+22,r25
 clr r24
.Lskip_done:
 pop r29
 pop r28
 pop r17
 pop r16
 ret
.Lskip_clus:
 sub r16,r24
 sbc r17,r1                   ; n -= rem
 ldd r25,Y+18                 ; cl0
 ldd r20,Y+19                 ; cl >> 8
 ldd r21,Y+20
 ldd r22,Y+21
 clr r23
 ldd r0,Y+0                   ; flags
 sbrs r0,2                    ; FAT32?
 rjmp .Lskip_fat16
 lsl r25                      ; FAT32: cl >> 7
 rol r20
 rol r21
 rol r22
 rol r23
.Lskip_fat16:
 ldd r24,Y+4                  ; fatp
 ldd r25,Y+5
 add r20,r24
 adc r21,r25
 adc r22,r1
 adc r23,r1                   ; need = fatp + fat_rel_sec
 ldi r30,lo8(po_storage+512)
 ldi r31,hi8(po_storage+512)
 ld r24,Z+
 cp r20,r24
 ld r24,Z+
 cpc r21,r24
 ld r24,Z+
 cpc r22,r24
 ld r24,Z+
 cpc r23,r24
 breq .Lskip_have
 st -Z,r23
 st -Z,r22
 st -Z,r21
 st -Z,r20
 ldi r18,1
 rcall SD_Read_Lba_Count
 tst r24
 brne .Lskip_err
 call PO_AudioService
.Lskip_have:
 ldd r20,Y+18                 ; cl low byte
 clr r21
 ldd r0,Y+0                   ; flags
 lsl r20
 rol r21                      ; *2 (FAT16: 0..510)
 sbrs r0,2                    ; FAT32?
 rjmp .Lskip_off
 lsl r20
 rol r21
 andi r21,1                   ; *4 mod 512 (FAT32: 0..508)
.Lskip_off:
 ldi r30,lo8(po_storage)
 ldi r31,hi8(po_storage)
 add r30,r20
 adc r31,r21
 ld r20,Z+
 ld r21,Z+
 clr r22
 clr r23
 sbrs r0,2
 rjmp .Lskip_chk16
 ld r22,Z+
 ld r23,Z+
 andi r23,0x0F                ; FAT32 28-bit cluster
 cpi r22,0xFF
 ldi r24,0x0F
 cpc r23,r24
 brlo .Lskip_store
.Lskip_chk16:
 cpi r20,0xF0
 ldi r24,0xFF
 cpc r21,r24
 brsh .Lskip_err
.Lskip_store:
 std Y+18,r20
 std Y+19,r21
 std Y+20,r22
 std Y+21,r23
 std Y+22,r1                  ; csec = 0
 rjmp .Lskip_loop
.Lskip_err:
 ldi r24,5
 rjmp .Lskip_done
