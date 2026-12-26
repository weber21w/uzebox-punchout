#include "PunchOutNativeRewards.h"
#include <avr/pgmspace.h>
#include "PunchOutNativeRewardsData.h"
#include "PunchOutNativeVideo.h"

static inline void StarOAMStore(u8 *r,u16 address,u8 value){
#if PO_NATIVE_VIDEO
    (void)r;
    PO_NativeVideo_Working()[address-0x200]=value;
#else
    r[address]=value;
#endif
}

void PO_NativeRewards_LoseHearts(u8 *r, u16 size, u8 loss) {
    u8 ones, tens, borrow;
    if(size < 0x600 || !(r[0x324] | r[0x323])) return;
    r[0xE7] = loss;
    borrow = r[0x324] < loss;
    ones = r[0x324] - loss;
    if(borrow) ones += 10;
    tens = r[0x323] - borrow;
    r[0x322] = ones; r[0x321] = tens;
    if(r[0x323] < borrow || !(tens | ones)) {
        r[0xBC] = r[0x329] = 0;
        r[0x328] = 0x20; r[0x32A] = r[0x5A4];
        r[0x48E] = 0x14; r[0x320] = r[0x4A0] = 0x80;
        r[0x36] = (r[0x36] & 0x80) | 4;
    }
}
void PO_NativeRewards_RecoverHearts(u8 *r, u16 size, u8 adjustment) {
    u8 value, index;
    if(size < 0x600) return;
    value = r[0x328] + adjustment;
    r[0x328] = value;
    if(value && !(value & 0x80)) {
        if(value >= r[0x32A]) r[0x328] = r[0x32A];
        return;
    }
    if(value & 0x80) r[0x328] = 0;
    r[0xBC] = 1; r[0x48E] = 0x8F; r[0x4A0] = 0x80;
    r[0x36] = (r[0x36] & 0x80) | 8;
    /* $84E2 ASL supplies carry to ADC #5; it is not a plain shift+5. */
    index = (u8)(r[0x329] << 1) + 5 + (r[0x329] >> 7);
    r[0x321] = r[0x328 + index];
    r[0x322] = r[0x329 + index];
}
u8 PO_NativeRewards_Damage(u8 *r, u16 size, u8 damage, u8 opponent) {
    u16 current = opponent ? 0x399 : 0x392;
    u8 value;
    if(size < 0x600) return 1;
    r[0xE7] = damage;
    value = r[current] - damage;
    if(!value || (value & 0x80)) {
        r[current - 1] = 0;
        return r[0x3D2] ? 0 : 1;
    }
    r[current - 1] = value;
    return 1;
}
void PO_NativeRewards_Boost(u8 *r, u16 size, u8 opponent) {
    u16 current = opponent ? 0x399 : 0x392;
    u8 cap;
    if(size < 0x600) return;
    cap = opponent ? r[0x5D7] : 15;
    if(cap >= r[current]) r[current - 1] = r[current] + 4;
}
void PO_NativeRewards_MacHitReaction(u8 *r, u16 size) {
    if(size < 0x600) return;
    r[0x50] = (r[0x5A] & 0x80) ? r[0x5A] : ((r[0xB4] & 1) | 0x90) + r[0x59];
    r[0x48E] = 0x25; r[0x4A0] = 0x81;
}
void PO_NativeRewards_ClearWindows(u8 *r, u16 size) {
    if(size < 0x600) return;
    for(u8 i = 1; i <= 4; ++i) r[0x73 + i] = r[0xB3 + i] = 0;
    r[0xB8] = r[0xB9] = 0;
}
void PO_NativeRewards_ClearCombo(u8 *r, u16 size) {
    if(size < 0x600) return;
    r[0x4A] = r[0x4B] = r[0x4C] = 0;
}
void PO_NativeRewards_StarCountdown(u8 *r, u16 size) {
    if(size < 0x600) return;
    if(!(--r[0x347])) r[0x347] = 1;
}
void PO_NativeRewards_Knockdown(u8 *r, u16 size, u8 opponent) {
    if(size < 0x600) return;
    r[0x301] |= 1;
    if(opponent) {
        PO_NativeRewards_ClearCombo(r, size);
        r[0x3E3] = 1; r[0x3E0] = 0x80;
        r[5] = r[0x36] = 1; r[0xBB] = r[0x3CB] = 0;
    } else {
        r[0x320] = r[0x340] = r[0xBB] = 0x80;
        r[5] = 2; r[0xBC] = 1; r[0x3C5] = 0;
    }
}
void PO_NativeRewards_OpponentState(u8 *r, u16 size, u8 base, u8 mask) {
    if(size < 0x600) return;
    r[0xE7] = base;
    r[0x90] = base + (mask & r[0x74]);
}
void PO_NativeRewards_ScoreFrame(u8 *r, u16 size) {
    u8 status, carry = 0, value;
    u16 sum;
    if(size < 0x600) return;
    status = r[0x3E7];
    if(!status) return;
    if(status & 0x80) {
        r[0x3E7] = r[0x3E0] = 1;
        for(u8 i = 0; i < 6; ++i) {
            r[0x3E1 + i] = 0;
            if(status == 0x80) r[0x3E8 + i] = 0;
        }
    } else if(!r[0x3E0]) return;
    for(u8 i = 6; i; ) {
        --i;
        sum = (u16)r[0x3E8 + i] + r[0x3E1 + i] + carry;
        value = sum;
        /* CMP #10 replaces ADC carry; SBC #10 keeps carry set on this path. */
        carry = value >= 10;
        if(carry) value -= 10;
        r[0x3E8 + i] = value;
    }
    for(u8 i = 0; i < 7; ++i) r[0x3E0 + i] = 0;
    /* Decimal display glyph IDs: blank leading zeroes, digit+1 elsewhere. */
    u8 seen = 0;
    for(u8 i = 0; i < 5; ++i) {
        value = r[0x3E8 + i];
        if(value) seen = 1;
        r[0x3F1 + i] = seen ? value + 1 : 0xFF;
    }
    r[0x3F6] = r[0x3ED] + 1;
    r[0x3F0] = 0x80;
}

/* Bank $07:$881E. Current health commits immediately; display catches up
 * one point at a time and waits for the renderer to clear its dirty flag. */
void PO_NativeRewards_HealthFrame(u8 *r, u16 size) {
    u8 value, half, part, index, increasing;
    if(size < 0x600 || !r[0x390]) return;
    if(r[0x390] & 0x80) {
        r[0x390] &= 0x7F;
        for(u8 i = 0; i < 15; ++i) r[0x391 + i] = 0;
        r[0x391] = r[0x398] = 0x60;
        return;
    }
    for(u8 opponent = 0; opponent < 2; ++opponent) {
        u16 current = opponent ? 0x399 : 0x392;
        r[current] = r[current - 1];
        value = r[current + 1];
        if((r[current + 2] & 0x80) || value == r[current]) continue;
        increasing = value < r[current];
        value += increasing ? 1 : -1;
        r[current + 1] = value;
        half = value >> 1;
        if(value & 1) {
            if(!increasing || half) continue;
            half = 1;
        }
        r[0xE0] = half;
        part = half & 7;
        index = half >> 3;
        if(increasing) {
            r[0xE1] = part ? 0 : 1;
            r[current + 4] = (opponent ? 0x88 : 0x80) + part;
            index -= r[0xE1];
        } else {
            r[current + 4] = part ? (opponent ? 0x88 : 0x80) + part : 0xFC;
        }
        if(opponent) r[current + 3] = index + 0x68;
        else { r[0xE0] = index; r[current + 3] = 0x66 - index; }
        r[current + 2] = 0x80;
    }
}
void PO_NativeRewards_HeartsFrame(u8 *r, u16 size) {
    u8 status, carry = 0;
    u16 glyph;
    if(size < 0x600 || !(status = r[0x320])) return;
    if(status & 0x80) {
        r[0x320] = 1;
        if(status == 0x80) r[0x323] = r[0x324] = 0;
    } else {
        if(!(r[0x321] | r[0x322])) return;
        r[0x323] = r[0x321]; r[0x324] = r[0x322];
    }
    r[0x321] = r[0x322] = 0;
    if(!r[0x323]) r[0x326] = 0xFC;
    else {
        glyph = (u16)r[0x323] + 0x40;
        r[0x326] = glyph; carry = glyph >> 8;
    }
    r[0x327] = r[0x324] + 0x40 + carry;
    r[0x325] = 0x80;
}
void PO_NativeRewards_StarsFrame(u8 *r, u16 size) {
    u8 value, index;
    if(size < 0x600 || !r[0x340]) return;
    if(r[0x340] & 0x80) {
        r[0x341] = r[0x342] = r[0x343] = 0; r[0x340] = 1;
        goto display_stars;
    }
    if(r[0x341]) {
        value = r[0x341]; r[0x341] = 0;
        value += r[0x342];
        if(value & 0x80) value = 0;
        else if(value >= 3) {
            value = 3;
            if(!r[0x348]) {
                r[0x348] = r[0x5B3];
                /* $8972 falls back into the entry when this table byte is 0. */
                if(!r[0x348]) goto award;
            }
        }
        r[0x342] = value;
display_stars:
        r[0x34A] = r[0x342] + 0x40; r[0x349] = 0x80;
    }
award:
    index = r[0x343];
    if(!index) return;
    if(index & 0x80) {
        if(!r[0x344]) return;
        StarOAMStore(r,0x2FF,r[0x344]);StarOAMStore(r,0x2FC,r[0x345]);
        StarOAMStore(r,0x208,r[0x345]+8);StarOAMStore(r,0x2FE,2);
        r[0x343] = index = 20;
    } else {
        r[0x343] = --index;
        if(!index) {
            if(r[0x3E0]) { ++r[0x343]; return; }
            r[0x344]=0;StarOAMStore(r,0x208,0);StarOAMStore(r,0x2FC,0xF8);
            r[0x341] = r[0x3E4] = r[0x3E0] = 1;
            r[0x17] = 0x81;
            return;
        }
    }
    StarOAMStore(r,0x2FD,pgm_read_byte(star_frames+index));
    if(index == 16) r[0xF1] = 3;
    r[0x17] = 0x81;
}
