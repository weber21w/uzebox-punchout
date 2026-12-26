/* High-speed 60FPS assembly kernels for the 128K Triplet renderer.
 *
 * Compact, cycle-counted AVR assembly:
 * - Preserves AVR C ABI (r2..r17, r28..r29, r1=0)
 * - Strictly >=17-clock SPI transfer spacing (matching kernel/spiram.s)
 * - Leaves CS high and SPI bus idle on exit
 * - Zero static SRAM, zero EEPROM, zero SD access
 */
#include <avr/io.h>

#define SR_PORT _SFR_IO_ADDR(PORTA)
#define SR_PIN  4
#define SR_DR   _SFR_IO_ADDR(SPDR)

.extern po_epoch
.extern po_blue
.extern po_lines
.extern po_ring_lookup
.extern po_palette
.extern po_triplet_rgb1
.extern po_triplet_rgb2
.extern po_triplet_inverse
.extern po_triplet_dispatch
.extern po_triplet_crowd_hash
.extern SpiRamReadInto

.section .text.TripletFast60,"ax",@progbits

/* Shared SPI command lead-in: r25=cmd, r24=bank, r23:r22=addr.
 * Returns 4 cycles after addr_lo launch; clobbers r25. */
.Lspi_cmd:
 cbi SR_PORT,SR_PIN
 out SR_DR,r25
 rcall .Lspi_w14
 out SR_DR,r24
 rcall .Lspi_w14
 out SR_DR,r23
 rcall .Lspi_w14
 out SR_DR,r22
 ret

/* Shared epoch check epilogue: r25=expected epoch -> r24=(po_epoch==r25). */
.Lret_epoch:
 lds r24,po_epoch
 cp r24,r25
 ldi r24,1
 breq 1f
 clr r24
1:
 ret

/* Shared SPI READ lead-in + prime byte 0: r24=bank, r23:r22=addr.
 * Returns >=17 clks after priming byte 0 (SPDR ready to `in`), with r21=0xFF. */
.Lspi_read_prime:
 ldi r25,3
 rcall .Lspi_cmd          ; t=4
 ldi r21,0xFF             ; t=5
 rcall .Lspi_w10          ; t=18
 out SR_DR,r21            ; prime byte 0
 rjmp .Lspi_w14           ; tail-call 17-clk wait!

/* Exact 17-clock delay including rcall (3 + 1 + 8 + 1 + 4 = 17). */
.Lspi_w14:
 ldi r25,3
1:
 dec r25
 brne 1b
 nop
 ret

/* Exact 13-clock delay including rcall (3 + 1 + 5 + 4 = 13). */
.Lspi_w10:
 ldi r25,2
1:
 dec r25
 brne 1b
 ret

/* ============================================================================
 * uint8_t PO_TripletStreamWrite(uint16_t back, const uint8_t *src,
 *                               uint8_t prefix, uint8_t active,
 *                               uint8_t suffix, int8_t x, uint8_t epoch)
 * Streams (prefix + active + suffix)*3 bytes to SPI bank 1 : back at 17 clks/byte,
 * shifting byte 2's low 7 bits by signed x on the fly during SPI wait cycles!
 * Blank triplet is in po_ring_lookup[0..2]. Leaves src (po_lines) UNMODIFIED.
 * Args: r25:r24=back, r23:r22=src, r20=prefix, r18=active, r16=suffix,
 *       r14=x, r12=epoch.
 * ============================================================================ */
.global PO_TripletStreamWrite
.type PO_TripletStreamWrite,@function
PO_TripletStreamWrite:
 lds r19,po_epoch
 cp r19,r12
 breq 1f
 clr r24
 ret
1:
 push r15
 push r16
 push r17
 push r28
 movw r26,r22             ; X = src
 movw r22,r24             ; addr = back
 ldi r24,1                ; bank = 1
 ldi r25,2                ; WRITE
 rcall .Lspi_cmd          ; t=4
 lds r15,po_ring_lookup   ; (2) t=6
 lds r17,po_ring_lookup+1 ; (2) t=8
 lds r19,po_ring_lookup+2 ; (2) t=10
 mov r28,r18              ; (1) t=11 active
 mov r21,r16              ; (1) t=12 suffix
 rjmp .                   ; (2) t=14
 rjmp .                   ; (2) t=16
 nop                      ; (1) t=17
 rcall .Lsw_blanks        ; streams r20 blank rows
 tst r28
 breq .Lsw_tail
.Lsw_act_loop:
 ld r24,X+
 out SR_DR,r24            ; byte 0, t=0
 rcall .Lspi_w10          ; 13
 ld r24,X+                ; 15
 rjmp .                   ; 17
 out SR_DR,r24            ; byte 1, t=0
 ld r24,X+                ; 2 (flags: bit7=bank, bits0..6=x)
 mov r22,r24              ; 3
 andi r24,127             ; 4
 add r24,r14              ; 5 (x=0 for Mac -> preserves all 8 bits!)
 andi r22,128             ; 6
 or r24,r22               ; 7
 ldi r25,3                ; 8
2:
 dec r25                  ; 9,12,15
 brne 2b                  ; 11,14,16
 nop                      ; 17
 out SR_DR,r24            ; byte 2, t=0
 rcall .Lspi_w10          ; 13
 dec r28                  ; 14
 nop                      ; 15
 brne .Lsw_act_loop       ; 17 / 16
 nop                      ; 17
.Lsw_tail:
 mov r20,r21
 rcall .Lsw_blanks        ; streams r21 blank rows
 sbi SR_PORT,SR_PIN
 pop r28
 pop r17
 pop r16
 pop r15
 mov r25,r12
 rjmp .Lret_epoch

/* Stream r20 blank rows (r15, r17, r19) at 17 clks/byte. Leaves >=17 after last out. */
.Lsw_blanks:
 tst r20
 breq .Lsw_blanks_ret
.Lsw_bl_loop:
 out SR_DR,r15            ; t=0
 rcall .Lspi_w14          ; 17
 out SR_DR,r17            ; t=0
 rcall .Lspi_w14          ; 17
 out SR_DR,r19            ; t=0
 rcall .Lspi_w10          ; 13
 dec r20                  ; 14
 nop                      ; 15
 brne .Lsw_bl_loop        ; 17 / 16
 nop                      ; 17
.Lsw_blanks_ret:
 ret
.size PO_TripletStreamWrite,.-PO_TripletStreamWrite

/* ============================================================================
 * uint8_t PO_TripletReadMac(uint16_t address, uint8_t height, int8_t x_bias, uint8_t epoch)
 * Reads 3 non-interleaved Mac planes (stride 3738) from SPI bank 0 directly into
 * interleaved po_lines, adding x_bias to plane 2! When height==66 (referee poses
 * 55..78), automatically appends po_mac=33's 22-row Mac-at-rear tail at po_lines+198.
 * Args: r25:r24=address, r22=height, r20=x_bias, r18=epoch.
 * ============================================================================ */
.global PO_TripletReadMac
.type PO_TripletReadMac,@function
PO_TripletReadMac:
 tst r22
 brne 1f
 ldi r24,1
 ret
1:
 push r12
 push r13
 push r14
 push r15
 push r16
 push r17
 push r28
 push r29
 ldi r26,lo8(po_lines)
 ldi r27,hi8(po_lines)
 movw r12,r26             ; dst pointer
 movw r28,r24             ; Y = current plane SPI address
 mov r14,r22              ; height
 mov r15,r20              ; saved x_bias
 mov r16,r18              ; expected epoch
.Lrm_pass:
 clr r17                  ; channel = 0
.Lrm_plane:
 lds r24,po_epoch
 cp r24,r16
 brne .Lrm_fail
 movw r22,r28
 clr r24                  ; bank = 0
 rcall .Lspi_read_prime   ; primes byte 0, sets r21=0xFF
 movw r26,r12
 add r26,r17
 adc r27,r1
 mov r19,r14              ; count = height
 clr r20                  ; bias = 0 for ch 0/1
 cpi r17,2
 brne .Lrm_loop
 mov r20,r15              ; bias = x_bias for ch 2
.Lrm_loop:
 in r24,SR_DR             ; read byte
 dec r19
 breq .Lrm_last
 out SR_DR,r21            ; launch next byte (t=0)
 add r24,r20              ; (1) t=1
 st X,r24                 ; (2) t=3
 adiw r26,3               ; (2) t=5
 rcall .Lspi_w10          ; (13) t=18
 rjmp .Lrm_loop           ; (2) -> in at t=20 (>=17)
.Lrm_last:
 add r24,r20
 st X,r24
 sbi SR_PORT,SR_PIN
 inc r17
 cpi r17,3
 breq .Lrm_pass_done
 subi r28,lo8(-3738)
 sbci r29,hi8(-3738)
 rjmp .Lrm_plane
.Lrm_pass_done:
 mov r24,r14
 cpi r24,66
 brne .Lrm_done
 /* Append pose 33's 22-row Mac-at-rear footer (directory entry at bank 0 : 132). */
 lds r24,po_epoch
 cp r24,r16
 brne .Lrm_fail
 ldi r22,132
 clr r23
 clr r24
 rcall .Lspi_read_prime
 in r28,SR_DR
 out SR_DR,r21
 rcall .Lspi_w14
 in r29,SR_DR
 sbi SR_PORT,SR_PIN
 ldi r26,lo8(po_lines+198)
 ldi r27,hi8(po_lines+198)
 movw r12,r26
 ldi r24,22
 mov r14,r24
 rjmp .Lrm_pass
.Lrm_done:
 mov r25,r16
 rcall .Lret_epoch
 rjmp .Lrm_exit
.Lrm_fail:
 clr r24
.Lrm_exit:
 pop r29
 pop r28
 pop r17
 pop r16
 pop r15
 pop r14
 pop r13
 pop r12
 ret
.size PO_TripletReadMac,.-PO_TripletReadMac

/* ============================================================================
 * uint8_t PO_TripletDecode(uint32_t address, uint16_t count,
 *                          uint8_t height, uint8_t epoch)
 * Fast AVR ASM LZ + delta-sum decoder (exact match to TripletPose.c).
 * Uses po_ring_lookup[0..239] as a 240-byte input buffer (1-2 SPI reads/pose).
 * Args: r25:r24:r23:r22=address, r21:r20=count, r18=height, r16=epoch.
 * ============================================================================ */
.global PO_TripletDecode
.type PO_TripletDecode,@function
PO_TripletDecode:
 lds r19,po_epoch
 cp r19,r16
 breq .Ldec_save
 clr r24
 ret
.Ldec_save:
 push r8
 push r9
 push r10
 push r11
 push r12
 push r13
 push r14
 push r15
 push r16
 push r17
 push r28
 push r29
 movw r8,r22
 mov r10,r24
 mov r11,r20
 mov r12,r21
 mov r13,r18
 mov r14,r16
 clr r15                  ; channel = 0
 clr r16                  ; buf_at = 0
 clr r17                  ; buf_n = 0

.Ldec_chan_loop:
 ldi r28,lo8(po_lines)
 ldi r29,hi8(po_lines)
 add r28,r15
 adc r29,r1
 clr r21                  ; i = 0
.Ldec_token_loop:
 cp r21,r13
 brsh .Ldec_delta_pass
 rcall .Ldec_next_byte
 brcc .Ldec_fail_near
 mov r19,r24
 sbrc r24,7
 rjmp .Ldec_lz_len
 /* Literal run: n = token */
 tst r19
 breq .Ldec_fail_near
 add r21,r19
.Ldec_lit_loop:
 cp r16,r17
 brsh .Ldec_lit_slow
 ldi r31,hi8(po_ring_lookup)
 mov r30,r16
 inc r16
 ld r24,Z
 rjmp .Ldec_lit_st
.Ldec_lit_slow:
 rcall .Ldec_next_byte
 brcc .Ldec_fail_near
.Ldec_lit_st:
 st Y,r24
 adiw r28,3
 dec r19
 brne .Ldec_lit_loop
 rjmp .Ldec_token_loop

.Ldec_fail_near:
 rjmp .Ldec_fail

.Ldec_lz_len:
 andi r19,127
 subi r19,-3              ; n = (token & 127) + 3
 rcall .Ldec_next_byte    ; distance
 brcc .Ldec_fail_near
 add r21,r19
 ldi r18,3
 mul r24,r18
 movw r30,r28
 sub r30,r0
 sbc r31,r1
 clr r1
.Ldec_lz_copy:
 ld r0,Z
 st Y,r0
 adiw r30,3
 adiw r28,3
 dec r19
 brne .Ldec_lz_copy
 rjmp .Ldec_token_loop

.Ldec_delta_pass:
 ldi r28,lo8(po_lines)
 ldi r29,hi8(po_lines)
 add r28,r15
 adc r29,r1
 clr r20                  ; total = 0
 mov r19,r13
.Ldec_delta_loop:
 ld r0,Y
 add r20,r0
 st Y,r20
 adiw r28,3
 dec r19
 brne .Ldec_delta_loop

 inc r15
 mov r24,r15
 cpi r24,3
 brsh 1f
 rjmp .Ldec_chan_loop
1:
 mov r25,r14
 rcall .Lret_epoch
 rjmp .Ldec_exit

.Ldec_fail:
 clr r24
.Ldec_exit:
 pop r29
 pop r28
 pop r17
 pop r16
 pop r15
 pop r14
 pop r13
 pop r12
 pop r11
 pop r10
 pop r9
 pop r8
 ret

.Ldec_next_byte:
 cp r16,r17
 brlo .Ldec_buf_hit
 mov r0,r11
 or r0,r12
 breq .Ldec_nb_err
 push r18
 push r19
 push r20
 push r21
 ldi r18,64
 tst r12
 brne .Ldec_have_n
 cp r11,r18
 brsh .Ldec_have_n
 mov r18,r11
.Ldec_have_n:
 clr r19
 movw r30,r8
 add r30,r18
 adc r31,r1
 brcc .Ldec_no_wrap
 mov r18,r8
 neg r18
.Ldec_no_wrap:
 mov r17,r18
 clr r16
 mov r24,r10
 movw r22,r8
 ldi r20,lo8(po_ring_lookup)
 ldi r21,hi8(po_ring_lookup)
 call SpiRamReadInto
 add r8,r17
 adc r9,r1
 adc r10,r1
 sub r11,r17
 sbc r12,r1
 pop r21
 pop r20
 pop r19
 pop r18
 lds r24,po_epoch
 cp r24,r14
 brne .Ldec_nb_err
.Ldec_buf_hit:
 ldi r31,hi8(po_ring_lookup)
 mov r30,r16
 inc r16
 ld r24,Z
 sec
 ret
.Ldec_nb_err:
 clc
 ret
.size PO_TripletDecode,.-PO_TripletDecode

/* ============================================================================
 * uint16_t PO_CrowdReadDecodeRow(uint8_t bank, uint16_t address, uint8_t shift)
 * Streams 22 opponent bytes from SPI RAM directly into CW_SPRITE (0x0D00) as
 * 32 packed 4-bit native color bytes using permanently resident SRAM RGB pages
 * (0x100/0x200/0x300) + po_triplet_inverse (0x500) DURING SPI waits!
 * Returns r25:r24 = (end<<8)|begin (0..32), or 0xFFFF if po_epoch changed.
 * Args: r24=bank, r23:r22=address, r20=shift (0 or 1).
 * ============================================================================ */
.global PO_CrowdReadDecodeRow
.type PO_CrowdReadDecodeRow,@function
PO_CrowdReadDecodeRow:
 push r15
 push r16
 push r17
 push r28
 push r29
 lds r15,po_epoch
 mov r17,r20
 rcall .Lspi_read_prime
 ldi r28,lo8(po_ring_lookup+256)
 ldi r29,hi8(po_ring_lookup+256)
 ldi r16,10
 mov r24,r21

.Lcrd_pair:
 in r20,SR_DR
 out SR_DR,r24
 rcall .Lcrd_decode_code
 st Y+,r21
 swap r22
 mov r18,r22
 in r20,SR_DR
 out SR_DR,r24
 rcall .Lcrd_decode_code
 mov r19,r21
 swap r19
 andi r19,15
 or r18,r19
 st Y+,r18
 swap r21
 andi r21,240
 or r21,r22
 st Y+,r21
 dec r16
 brne .Lcrd_pair

 in r20,SR_DR
 out SR_DR,r24
 rcall .Lcrd_decode_code
 st Y+,r21
 swap r22
 in r25,SR_DR
 sbi SR_PORT,SR_PIN
 lds r23,po_blue
 eor r25,r23
 mov r20,r22
 mov r22,r25
 rcall .Lcrd_inv1
 or r20,r22
 st Y+,r20

 /* Scan non-zero bounds in CW_SPRITE (0x0D00..0x0D1F): r24=begin, r25=end. */
 ldi r28,lo8(po_ring_lookup+256)
 ldi r29,hi8(po_ring_lookup+256)
 clr r24
.Lcrd_sb:
 ld r20,Y+
 tst r20
 brne .Lcrd_se_init
 inc r24
 cpi r24,32
 brne .Lcrd_sb
 clr r25
 rjmp .Lcrd_chk
.Lcrd_se_init:
 ldi r28,lo8(po_ring_lookup+288)
 ldi r29,hi8(po_ring_lookup+288)
 ldi r25,32
.Lcrd_se:
 ld r20,-Y
 tst r20
 brne .Lcrd_len
 dec r25
 rjmp .Lcrd_se
.Lcrd_len:
 sub r25,r24
.Lcrd_chk:
 lds r20,po_epoch
 cp r20,r15
 breq 1f
 ldi r24,0xFF
 ldi r25,0xFF
1:
 pop r29
 pop r28
 pop r17
 pop r16
 pop r15
 ret

/* Decode triplet code r20 -> r21=(p0<<4)|p1, r22=p2.
 * Inlined inverse lookups: 18+ clks on zero, 40 clks on non-zero (was 77 clks!). */
.Lcrd_decode_code:
 tst r20
 brne .Lcrd_nz
 clr r21
 clr r22
 rjmp .                   ; +2 (total >=18 clks on tightest path)
 rjmp .                   ; +2
 ret
.Lcrd_nz:
 mov r30,r20
 ldi r31,1
 ld r25,Z
 inc r31
 ld r23,Z
 inc r31
 ld r22,Z
 ldi r31,hi8(po_triplet_inverse)
 sbrc r17,0
 lsr r25
 andi r25,63
 mov r30,r25
 ld r21,Z
 swap r21
 sbrc r17,0
 lsr r23
 andi r23,63
 mov r30,r23
 ld r25,Z
 or r21,r25
.Lcrd_inv1:
 sbrc r17,0
 lsr r22
 andi r22,63
 mov r30,r22
 ldi r31,hi8(po_triplet_inverse)
 ld r22,Z
 ret
.size PO_CrowdReadDecodeRow,.-PO_CrowdReadDecodeRow

/* ============================================================================
 * uint8_t PO_CrowdReadBlend(uint16_t clean_addr, uint8_t n_clean,
 *                           const uint8_t *sprite, uint8_t sprite_n, uint8_t bshift)
 * Streams n_clean bytes of bank-0 clean crowd into CW_BG (0x0C00) while
 * blending sprite (sprite_n bytes) at nibble offset bshift DURING SPI waits!
 * Args: r25:r24=clean_addr, r22=n_clean, r21:r20=sprite, r18=sprite_n, r16=bshift.
 * ============================================================================ */
.global PO_CrowdReadBlend
.type PO_CrowdReadBlend,@function
PO_CrowdReadBlend:
 push r15
 push r16
 push r17
 lds r15,po_epoch
 movw r30,r20             ; Z = sprite
 mov r17,r16
 lsr r17                  ; r17 = prefix bytes (bshift >> 1)
 andi r16,1               ; r16 = odd nibble (bshift & 1)
 mov r19,r22              ; r19 = n_clean
 movw r22,r24             ; addr = clean_addr
 clr r24                  ; bank = 0
 rcall .Lspi_read_prime   ; primes byte 0, sets r21=0xFF
 ldi r26,lo8(po_ring_lookup)
 ldi r27,hi8(po_ring_lookup)
 clr r20                  ; carry = 0
.Lcrb_loop:
 in r24,SR_DR
 dec r19
 breq .Lcrb_last
 out SR_DR,r21            ; t=0
 rcall .Lcrb_blend        ; >=14 clks on every path
 st X+,r24                ; +2
 rjmp .Lcrb_loop          ; +2 -> >=18 clks >= 17!
.Lcrb_last:
 sbi SR_PORT,SR_PIN
 rcall .Lcrb_blend
 st X+,r24
 mov r25,r15
 pop r17
 pop r16
 pop r15
 rjmp .Lret_epoch

.Lcrb_blend:
 tst r17
 breq .Lcrb_act
 dec r17
 rjmp .
 rjmp .
 ret
.Lcrb_act:
 tst r16
 brne .Lcrb_odd
 tst r18
 brne .Lcrb_ev_go
 rjmp .
 ret
.Lcrb_ev_go:
 dec r18
 ld r22,Z+
 mov r23,r22
 andi r23,0xF0
 breq 1f
 andi r24,0x0F
 or r24,r23
1:
 andi r22,0x0F
 breq 2f
 andi r24,0xF0
 or r24,r22
2:
 ret
.Lcrb_odd:
 tst r20
 breq 1f
 andi r24,0x0F
 or r24,r20
 clr r20
1:
 tst r18
 brne .Lcrb_od_go
 nop
 ret
.Lcrb_od_go:
 dec r18
 ld r22,Z+
 mov r23,r22
 swap r23
 andi r23,0x0F
 breq 2f
 andi r24,0xF0
 or r24,r23
2:
 andi r22,0x0F
 swap r22
 mov r20,r22
 ret
.size PO_CrowdReadBlend,.-PO_CrowdReadBlend

/* ============================================================================
 * uint8_t PO_CrowdEncodeWrite(uint16_t back_addr, const uint8_t *bg,
 *                             uint8_t count, uint8_t odd)
 * Overlapped CompactCrowdEncode + SPI write to bank 1 : back_addr + copy to CW_OUT.
 * Inlined hash avoids rcall/ret (saves 7 clks/triplet).
 * Args: r25:r24=back_addr, r23:r22=bg, r20=count, r18=odd.
 * ============================================================================ */
.global PO_CrowdEncodeWrite
.type PO_CrowdEncodeWrite,@function
PO_CrowdEncodeWrite:
 push r16
 push r28
 push r29
 lds r16,po_epoch
 movw r28,r22             ; Y = bg
 movw r22,r24             ; addr = back_addr
 ldi r24,1                ; bank = 1
 ldi r25,2                ; WRITE
 rcall .Lspi_cmd          ; t=4
 tst r18
 brne .Lcew_odd
.Lcew_even:
 ld r19,Y+
 ld r22,Y
 mov r21,r19
 andi r21,0x0f
 swap r21
 swap r19
 andi r19,0x0f
 swap r22
 andi r22,0x0f
 rcall .Lcew_hash_tx
 dec r20
 breq .Lcew_done
.Lcew_odd:
 ld r19,Y+
 ld r22,Y+
 andi r19,0x0f
 mov r21,r22
 andi r21,0xf0
 andi r22,0x0f
 rcall .Lcew_hash_tx
 dec r20
 brne .Lcew_even
.Lcew_done:
 rcall .Lspi_w14          ; wait >=17 clocks for last byte
 sbi SR_PORT,SR_PIN
 mov r25,r16
 pop r29
 pop r28
 pop r16
 rjmp .Lret_epoch

.Lcew_hash_tx:
 or r21,r19
 lsr r19
 lsr r19
 lsl r22
 lsl r22
 or r19,r22
 ldi r30,lo8(po_triplet_dispatch)
 ldi r31,hi8(po_triplet_dispatch)
 add r30,r19
 ld r25,Z
 add r21,r25
 mov r30,r21
 ldi r31,hi8(po_triplet_crowd_hash)
 ld r25,Z
 subi r25,-64
 out SR_DR,r25
 ret
.size PO_CrowdEncodeWrite,.-PO_CrowdEncodeWrite
