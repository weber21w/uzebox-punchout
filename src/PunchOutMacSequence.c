#include "PunchOutMacSequence.h"
#include <avr/pgmspace.h>
#if PO_MAC_SEQUENCE_SPI
/* Production shares the epoch-safe sparse reader with the other native
 * fight scripts. Host ROM tests can supply the same callback directly. */
extern u8 PO_MacMotionRead(void *context,u8 bank,u16 address);
#else
#include "PunchOutMacSequenceData.h"
#endif

/* Calculated-JSR addresses are useful when comparing full 6502 snapshots.
 * Production can omit that trace without changing script state or timing. */
#ifndef PO_MAC_SEQUENCE_TRACE
#define PO_MAC_SEQUENCE_TRACE 1
#endif
#if PO_MAC_SEQUENCE_TRACE
static const u16 primary[16] PROGMEM = {
    0x8363,0x8371,0x837F,0x838B,0x839C,0x83A7,0x83A7,0x83A7,
    0x83A7,0x83AE,0x83AE,0x83AE,0x83AE,0x83AE,0x83AE,0x84EC
};
static const u16 secondary[14] PROGMEM = {
    0x83CE,0x83D2,0x83D6,0x83F4,0x8417,0x8459,0x8465,
    0x8482,0x848F,0x8493,0x84AF,0x84BE,0x84CD,0x84E1
};
static const u16 special[16] PROGMEM = {
    0x8510,0x8539,0x854D,0x8556,0x8565,0x856D,0x8574,0x857E,
    0x858C,0,0x8596,0x85A4,0x85A8,0x85C1,0,0x85CA
};
#endif
static u8 read_byte(u8 *ram, u16 size, u16 address, u8 *error) {
    if(address < size) return ram[address];
    if(address >= 0x9800 && address < 0xA000)
#if PO_MAC_SEQUENCE_SPI
        return PO_MacMotionRead(0,11,address);
#else
        return pgm_read_byte(po_mac_sequence_data + address - 0x9800);
#endif
    *error = PO_MAC_SEQUENCE_BAD_MEMORY;
    return 0;
}
#if PO_MAC_SEQUENCE_TRACE
static void dispatch(u8 *ram, u16 handler, u8 y) {
    /* Preserve the original computed-JSR scratch bytes as well as state. */
    ram[0x4C9] = y; ram[0xEE] = handler; ram[0xEF] = handler >> 8;
}
#endif
u8 PO_MacSequence_Frame(u8 *r, u16 size) {
    u8 a, x, y, op, error = 0, carry, old;
    u16 ptr, steps = 0;
#if PO_MAC_SEQUENCE_TRACE
    u16 handler;
#endif
    if(size < 0x4CA) return PO_MAC_SEQUENCE_BAD_MEMORY;
#define READ(addr) read_byte(r, size, (u16)(addr), &error)
#define NEXT() READ((u16)(r[0x54] | ((u16)r[0x55] << 8)) + y)
    a = r[0x50];
    if(!a) return 0;
    if(a & 0x80) {
        a &= 0x7F;
        if(!((a >= 1 && a <= 21 && a != 15) || (a >= 0x40 && a <= 0x42)))
            return PO_MAC_SEQUENCE_BAD_COMMAND;
        r[0x50] = a; r[0x51] |= 0x80; r[0x52] = 1;
        r[0x53] = r[0x56] = r[0x58] = r[0x59] = 0;
        r[0x5B] = r[0x4A] && r[0x4B] ? 1 : 0;
        r[0x74] = r[0x75] = r[0x76] = r[0x77] = 0;
        ptr = a < 0x40 ? 0x9800 + (u16)a * 2 : 0x982C + (u16)(a - 0x40) * 2;
        r[0x54] = READ(ptr); r[0x55] = READ(ptr + 1);
    }
    if(--r[0x52]) return 0;
    ++r[0x52];
command:
    if(error) return error;
    if(++steps > 256) return PO_MAC_SEQUENCE_LIMIT;
    y = r[0x53]; a = NEXT(); ++r[0x53]; ++y;
    if(error) return error;
    x = a & 15; op = a >> 4;
#if PO_MAC_SEQUENCE_TRACE
    handler = pgm_read_word(primary + op); dispatch(r, handler, y);
#endif
    switch(op) {
        case 0: goto pose;
        case 1: goto pose_position;
        case 2: goto move;
        case 3: goto random_branch;
        case 4: goto pose_move;
        case 5: case 6: case 7: case 8:
            r[0x52] = NEXT(); ++r[0x53]; goto done;
        case 15: goto special_command;
    }
    if(x >= 14) return PO_MAC_SEQUENCE_BAD_COMMAND;
#if PO_MAC_SEQUENCE_TRACE
    dispatch(r, pgm_read_word(secondary + x), y);
#endif
    switch(x) {
        case 0: case 1: case 2:
            r[0xE0] = x == 0 ? 9 : (x == 1 ? 10 : 4);
            if((r[0xD3] & 0x80) && (r[0xD2] & r[0xE0])) {
                r[0xD3] &= 0x7F; y = NEXT();
            } else if(!++y) goto compare_zp;
            r[0x53] = y; goto command;
        case 3: compare_zp: r[0xE0] = NEXT(); ++y; a = 0; goto compare;
        case 4: block_command:
            if(!r[0x6A]) { if(!(r[0xD3] & 0x81)) r[0x6A] = 1; }
            else if(r[0x6A] & 0x80) {
                if(!(r[0xD3] & 0x81)) r[0x50] = r[0xBC] ? 0x81 : 0x82;
            } else if((r[0xD3] & 0x80) && (r[0xD2] & 4)) {
                r[0xD3] &= 0x7F; r[0x50] = 14; y = NEXT();
                r[0x53] = y; goto command;
            }
            ++y; goto store_y;
        case 5: r[0x99] = 1; r[0x74] = NEXT(); ++y; goto store_y;
        case 6:
            a = NEXT(); if(a && !r[0x300]) r[0x300] = a;
            r[0xE7] = a ^ 1; r[0x301] = (r[0x301] & 0xFE) | r[0xE7];
            ++r[0x53]; goto done;
        case 7: case 8:
            x -= 7; a = r[0x70 + x] + NEXT(); ++y;
            r[0x70 + x] = a; r[0x61] = a; goto dirty_pose;
        case 9:
            r[0x7E] = r[0x54]; r[0x7F] = r[0x55];
            x = NEXT(); ++y; a = NEXT(); ++y; r[0x7D] = y;
            r[0x54] = x; r[0x55] = a; r[0x53] = 0; goto command;
        case 10: r[0x54] = r[0x7E]; r[0x55] = r[0x7F]; r[0x53] = r[0x7D]; goto command;
        case 11: r[0x391] = r[0x397]; r[0x398] = r[0x39E]; goto command;
        case 12:
            a = NEXT(); ++r[0x53]; x = a & 3; a &= 0xFC;
            if(!(a & 0x80)) a >>= 2;
            r[0xF0 + x] = a; goto command;
        case 13: r[0xE0] = NEXT(); ++y; a = NEXT(); ++y; goto compare;
    }
compare:
    r[0xE1] = a; a = NEXT(); ++y; r[0x53] = y;
    ptr = r[0xE0] | ((u16)r[0xE1] << 8);
    if(a == READ(ptr)) y = NEXT(); else if(!++y) goto block_command;
    r[0x53] = y; goto command;
pose:
    r[0x52] = x; r[0x61] = NEXT(); ++y;
dirty_pose:
    r[0x60] = 0x80;
store_y:
    r[0x53] = y;
done:
    return error;
pose_position:
    r[0x52] = x; r[0x61] = NEXT(); ++y; r[0x15] = NEXT(); ++y;
    /* $837D tests INY flags, not the position byte written by STA. */
    if(y) goto dirty_pose;
    goto move;
    /* Preserve the ROM's zero-result fallthroughs ($837D/$8389). */
pose_move:
    a = NEXT(); ++y; r[0x61] = a; r[0x60] = 0x80;
move:
    r[0x52] = x; a = NEXT(); ++y; r[0x15] += a;
    if(r[0x15]) goto store_y;
random_branch:
    r[0xEF] = x; r[0xEE] = 15;
    if(x != 15) {
        a = r[0x18]; carry = x >= 15;
        for(u8 i = 0; i < 3; ++i) {
            old = r[0x18]; r[0x18] = (old >> 1) | (carry ? 0x80 : 0); carry = old & 1;
        }
        r[0xEE] = (a & 15) + 1;
    }
    if(x >= r[0xEE]) y = NEXT(); else if(!++y) goto pose_move;
    r[0x53] = y; goto command;
special_command:
#if PO_MAC_SEQUENCE_TRACE
    handler = pgm_read_word(special + x);
    if(!handler) return PO_MAC_SEQUENCE_BAD_COMMAND;
    dispatch(r, handler, y);
#else
    if(x==9 || x==14)return PO_MAC_SEQUENCE_BAD_COMMAND;
#endif
    switch(x) {
        case 0:
            x = r[0x58];
            if(!x || (x & 0x80)) {
                if(!x) r[0x58] = r[0x5B] ? 0x81 : 0x80;
                --r[0x53]; goto done;
            }
            if(x == 1) y = NEXT();
            else if(x == 2) { ++y; y = NEXT(); }
            else { y += 2; if(!y) goto jump_stream; }
            goto resume;
        case 1: jump_stream:
            x = NEXT(); ++y; r[0xE0] = NEXT(); ++y; a = NEXT();
            r[0x54] = x; r[0x55] = r[0xE0]; y = a;
            if(r[0x55]) goto resume;
            /* Zero high byte falls into the unlock handler. */
            goto unlock;
        case 2: unlock: r[0x51] &= 0x7F; goto command;
        case 3:
            if(--r[0x56]) y = NEXT(); else if(!++y) goto neutral;
            r[0x53] = y; goto command;
        case 4: neutral: r[0x50] = 0x82 - r[0xBC]; goto done;
        case 5: r[0x56] = NEXT(); ++r[0x53]; goto done;
        case 6: r[0x75] = NEXT(); ++y; goto separator;
        case 7: r[0x76] = NEXT(); ++y; r[0x77] = NEXT(); ++y; goto separator;
        case 8: x = NEXT(); ++r[0x53]; ++r[x]; goto command;
        case 10: x = NEXT(); ++y; a = NEXT(); ++y; r[0x53] = y; r[x] = a; goto check_separator;
        case 11: a = 0x30; x = 0x8F; goto cue;
        case 12: a = r[0x4A1]; x = r[0xBC] ? 0x8F : 0x14; goto cue;
        case 13: r[0x59] = NEXT(); ++r[0x53]; goto command;
        case 15: --r[0x53]; r[0x51] = 0x83; goto done;
    }
    return PO_MAC_SEQUENCE_BAD_COMMAND;
resume:
    r[0x53] = y; r[0x58] = 0; goto command;
cue:
    r[0x48E] = x; r[0x48D] = a; r[0x4A0] = 0x81; goto command;
separator:
    r[0x53] = y;
check_separator:
    y = r[0x53]; a = NEXT();
    if(a) goto done;
    if(++r[0x53]) goto command;
    goto done;
#undef READ
#undef NEXT
}
