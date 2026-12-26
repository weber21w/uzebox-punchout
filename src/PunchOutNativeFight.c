#include "PunchOutNativeFight.h"
#include "PunchOutInput.h"
#include "PunchOutMacSequence.h"
#include "PunchOutNativeRewards.h"
#include <avr/pgmspace.h>
#include "PunchOutMacPoseData.h"

void PO_NativeFight_Clock(u8 *r, u16 size) {
    u16 sum;
    u8 carry=0;
    if(!r || size<0x800 || !r[0x300]) return;
    if(r[0x300]&0x80) {
        for(u8 i=0;i<8;++i) r[0x300+i]=0;
        r[0x303]=0x2B;
        goto display;
    }
    if(r[0x301]) {
        if(r[0x301]&0x80) {
            if(--r[0x307]) return;
            r[0x307]=8;
            u8 blank=0;
            if(!(--r[0x306])) { r[0x300]=0; blank=1; }
            else blank=r[0x30B]==4;
            r[0x30B]=blank?0x28:4; r[0x30C]=blank?0x28:0x2C;
            r[0x30D]=r[0x30E]=blank?0x28:1; r[0x30A]=0x80;
        } else if(r[0x301]!=1 && !r[0x30A]) {
            r[0x301]=0x81; r[0x306]=16; r[0x307]=8;
        }
        return;
    }
    sum=(u16)r[0x307]+r[0x309]; r[0x307]=sum;
    r[0x306]+=r[0x308]+(sum>>8);
    if(r[0x306]<100) return;
    r[0x306]-=100; --r[0x311];
    if(++r[0x305]==10) {
        r[0x305]=0;
        if(++r[0x304]==6) {
            r[0x304]=0;
            if(++r[0x302]==3) {
                r[0x301]=2; r[0x90]=r[0x91]=r[0x51]=0; r[0x50]=0xC2;
            }
        }
    }
display:
    /* $87D9 propagates ADC carry from rightmost glyph to leftmost. */
    for(u8 i=4;i;--i) {
        sum=(u16)r[0x301+i]+1+carry;
        r[0x30A+i]=sum; carry=sum>>8;
    }
    r[0x30A]=0x80;
}
void PO_NativeFight_BeginFrame(u8 *r, u16 size, u8 buttons) {
    if(!r || size<0x800) return;
    PO_NativeFight_Clock(r,size);
    PO_NativeRewards_ScoreFrame(r,size);
    PO_NativeRewards_HealthFrame(r,size);
    PO_NativeRewards_HeartsFrame(r,size);
    PO_NativeRewards_StarsFrame(r,size);
    PO_Input_Poll(r,size,buttons);
}
u8 PO_NativeFight_MacPose(u8 *r, u16 size) {
    u8 pose,index;
    if(!r || size<0x800) return PO_MAC_SEQUENCE_BAD_MEMORY;
    if(!(r[0x60]&0x80)) return 0;
    pose=r[0x61];
    if(pose<98) index=pose;
    else if(pose>=0x80 && pose<0xAF) index=98+pose-0x80;
    else return PO_MAC_SEQUENCE_BAD_COMMAND;
    const u8 *entry=po_mac_pose_data+(u16)index*3;
    u8 high=pgm_read_byte(entry+2);
    r[0x63]=r[0xE0]=pgm_read_byte(entry);
    r[0x64]=r[0xE1]=0x21+(high>>4);
    r[0x66]=pgm_read_byte(entry+1); r[0x67]=0x88+(high&15);
    r[0x60]=1;
    return 0;
}
u8 PO_NativeFight_MacFrame(u8 *r, u16 size) {
    u8 result;
    if(!r || size<0x800) return PO_MAC_SEQUENCE_BAD_MEMORY;
    if(r[4]!=0xFF) return PO_NATIVE_FIGHT_ATTRACT_UNSUPPORTED;
    r[0x0D]=11;
    PO_Input_SelectFight(r,size);
    result=PO_MacSequence_Frame(r,size);
    if(!result) result=PO_NativeFight_MacPose(r,size);
    r[0x0D]=r[2];
    return result;
}
void PO_NativeFight_ActiveGate(u8 *r, u16 size) {
    if(!r || size<0x800) return;
    if(r[0x301]&0x80) { r[0]=0x40; return; }
    if(!r[0x90] || (r[0x343] && !(r[0x343]&0x80))) return;
    if(r[5]) {
        if(r[5]==2) {
            if(r[0x91]==0x83) { r[0x90]=0xC1; r[0x91]=0x81; }
        } else if(r[0x51]==0x83) { r[0x50]=0xC1; r[0x51]=0x81; }
        return;
    }
    u8 both=r[0x91]&r[0x51];
    if(both&1) {
        if(both!=0x83) return;
        r[0x91]=0; r[0x90]=0x81;
    } else if(r[0x91]!=0x82 || r[0x51]!=0x83) return;
    r[0x50]=0x82-r[0xBC]; r[0x51]=0x80;
}
