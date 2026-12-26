#include "PunchOutNativeContact.h"
#include "PunchOutNativeRewards.h"

static u8 byte(u8 *r, void *ctx, PO_ContactRead read, u16 address) {
    return address < 0x2000 ? r[address & 0x7FF] : read(ctx, r[2], address);
}
static u8 indirect(u8 *r, void *ctx, PO_ContactRead read, u8 zp, u8 index) {
    return byte(r, ctx, read, (u16)(r[zp] | ((u16)r[(u8)(zp+1)] << 8)) + index);
}
static void rotate(u8 *r, u8 carry) {
    for(u8 i=0; i<3; ++i) {
        u8 next=r[0x18]&1;
        r[0x18]=(r[0x18]>>1)|(carry<<7); carry=next;
    }
}
#define VALIDATE() do { if(!r || size<0x800 || !read) return PO_CONTACT_BAD_MEMORY; } while(0)

u8 PO_NativeContact_ComboStart(u8 *r, u16 size, void *ctx, PO_ContactRead read) {
    u8 x=0x80,y=0,a;
    VALIDATE();
    if(r[0x5C4]) {
        x=0; a=indirect(r,ctx,read,0x4E,0);
        if((a&0x80) || a==r[0x3B0]) {
            a=indirect(r,ctx,read,0x4E,1);
            if((a&0x80) || a==r[0x74]) {
                r[0x4D]=2; r[0x3B0]=r[0x74]; x=1;
            }
        }
    }
    r[0x4C]=x; r[0xE6]=r[0x5C2]; r[0xE7]=r[0x5C3];
    do {
        if(r[0x4A]<=indirect(r,ctx,read,0xE6,y)) break;
        y+=2;
    } while(y);
    r[0x4B]=indirect(r,ctx,read,0xE6,(u8)(y+1));
    return PO_CONTACT_OK;
}
u8 PO_NativeContact_ComboNext(u8 *r, u16 size, void *ctx, PO_ContactRead read) {
    u8 a,y;
    VALIDATE();
    for(u16 steps=0; steps<256; ++steps) {
        y=r[0x4D]; a=indirect(r,ctx,read,0x4E,y);
        if(!(a&0x80)) {
            if((r[0x74]&0x83)==a) goto advance;
            goto mismatch;
        }
        if(a==0xFE) return PO_CONTACT_OK;
        if(a!=0xFD) {
            r[0x4D]=indirect(r,ctx,read,0x4E,(u8)(y+1));
            if(r[0x4D]) continue;
        }
        if((r[0x3B0]^1)==r[0x74]) goto advance;
        goto mismatch;
    }
    return PO_CONTACT_LIMIT;
mismatch:
    r[0x4C]&=0xFE;
    return PO_CONTACT_OK;
advance:
    ++r[0x4D]; r[0x3B0]=r[0x74]; return PO_CONTACT_OK;
}
u8 PO_NativeContact_Referee(u8 *r, u16 size, void *ctx, PO_ContactRead read) {
    u8 a,y,carry=0;
    VALIDATE();
    if(r[5]==2) {
        for(u8 i=0;i<5;++i) r[0xC0+i]=byte(r,ctx,read,0xB39E + i);
        ++r[0x8F]; ++r[0x3D0]; ++r[0x3DC+r[6]];
        if(r[0x8F]==3) { r[0xC0]=0; return 0; }
        r[0xE6]=r[0x5D0]; r[0xE7]=r[0x5D1]; y=r[0x3C1];
        r[0x3C4]=r[0x5D2]=indirect(r,ctx,read,0xE6,y++);
        a=indirect(r,ctx,read,0xE6,y++);
        r[0x3C3]=r[0x3B1]<a ? 0x7F : indirect(r,ctx,read,0xE6,y);
        r[0x3C1]=y; r[0x70]=0x43;
        return 0;
    }
    if(r[5]!=1) return 0;
    for(u8 i=0;i<11;++i) r[0xC0+i]=byte(r,ctx,read,0xB393+i);
    ++r[0x3CA]; ++r[0x3D1];
    if(r[0x3CA]==3) { r[0xC0]=0; return 0; }
    a=r[0xBA]; r[0xBA]=0; if(a==0xFF) return 0;
    r[0xE6]=r[0x5D5]; r[0xE7]=r[0x5D6]; y=r[0x3C9];
    a=indirect(r,ctx,read,0xE6,y);
    /* Preserve carry into the ROM's ROR-based random update. */
    carry=r[0x3CA]>=3;
    if(!a) {
        carry=r[0x50]>=0x0D;
        if(r[0x50]==0x0D) goto next;
    } else {
        if(a&0x80) {
            if(r[6]!=1 || r[0x302]) goto random_refill;
            a&=0x7F;
        }
        carry=a>=r[0x391];
        if(a<=r[0x391]) goto next;
    }
random_refill:
    a=r[0x18]; rotate(r,carry); a&=7;
    if(a>=6) a&=1;
    y=a+2+r[0x3C9]; goto refill;
next:
    ++y;
    if(!y) goto random_refill;
refill:
    a=indirect(r,ctx,read,0xE6,y); if(!a) return 0;
    r[0x39E]=r[0x398]; r[0x397]=r[0x391]; r[0x39E]=(a&15)<<3;
    carry=(a>>3)&1; a>>=4;
    if(a) {
        if(a==1 || a==7 || a==9) r[0x3CB]=a;
        a+=0x99;
    } else {
        a=r[0x18]; rotate(r,carry); a=r[0x5E0+(a>>5)];
    }
    r[0xC4]=a; r[0x3C9]+=8; return 0;
}

static void freeze(u8 *r, void *ctx, PO_ContactRead read) {
    r[0x51]=r[0x91]=0x81;
    PO_NativeContact_Referee(r,0x800,ctx,read); r[0x0D]=7;
}
#define REWARD(name, ...) PO_NativeRewards_##name(r,0x800,##__VA_ARGS__)
#define STATE(base) REWARD(OpponentState,base,3)

u8 PO_NativeContact_Frame(u8 *r, u16 size, void *ctx, PO_ContactRead read) {
    u8 a,x,y=0,status;
    VALIDATE();
    if(r[0x98]&0x80) {
        if(r[0x58]&0x80) r[0x58]=0;
        r[0x4FD]=0; x=r[0xB4]&1; a=r[0x76+x];
        if(a==0xFF || a==0x80) {
            if(a==0xFF) { r[0x3B0]=r[0x50]; r[0x3C5]=0; x=r[0x5A0]; a=4; }
            else { x=r[r[0x50]==0x0E ? 0x5A2:0x5A1]; a=2; }
            r[0x98]=r[0xBD]=a;
            if(!r[0xBC]) { REWARD(RecoverHearts,x); if(r[0xBC]) r[0x3C5]=0; }
            r[0xB5]=r[0xB4]=0; return 0;
        }
        a=r[0xB5]-r[0x76+x];
        if(!a || (a&0x80)) {
            if(r[0x76+x]!=8) { r[0x98]=r[0xBD]=2; return 0; }
            r[0x98]=r[0xBD]=1; r[0x50]=0x88; REWARD(LoseHearts,1);
            r[0x3D2]=0x82;
            if(REWARD(Damage,r[0xBC]?2:4,0)) goto clear_freeze;
            r[0x98]=r[0xBD]=3; REWARD(MacHitReaction); goto mac_down;
        }
        r[0xE0]=a; a=r[0x75]-r[0xB6+(r[0x74]&3)];
        r[0xE1]=(a&0x80)?0:a;
        if(r[0xE1]) {
            r[0x98]=r[0xBD]=0; STATE(0x8D); REWARD(MacHitReaction);
            REWARD(LoseHearts,3); r[0x341]=0xFF;
            r[0x3D2]=r[0x3CB]==9?0:0x81;
            /* $819C loads outgoing damage, but $819E overwrites A with zero. */
            if(REWARD(Damage,0,1)) x=0x82;
            else { REWARD(Knockdown,1); x=0; }
            r[0x3D2]=x; goto damage_mac;
        }
        r[0x98]=r[0xBD]=3;
        if(!r[0xBC]) { REWARD(RecoverHearts,r[0x5A3]); r[0x329]=1; }
        a=r[0x581]-r[0x582]; r[0x581]=a<r[0x583]?r[0x583]:a;
        REWARD(LoseHearts,3); r[0x341]=0xFF; REWARD(MacHitReaction);
        if(r[0x3C5]) { r[0x391]=0; goto mac_down; }
        r[0x3D2]=0x82; REWARD(Boost,1);
damage_mac:
        if(REWARD(Damage,(u8)(r[0xE0]+r[0x5AF]),0)) goto clear_freeze;
mac_down:
        REWARD(Knockdown,0); goto just_freeze;
    }
    if(!(r[0x58]&0x80)) return 0;
    r[0x344]=0;
    if(r[0x58]!=0x80) {
        if((r[0x74]&0x80) || !(y=r[0x4A])) goto clear_combo;
        a=r[0xB6+(r[0x74]&3)];
        if(a) {
            if(a!=8) goto miss;
            REWARD(ClearCombo); y=0; goto blocked;
        }
        r[0x581]=r[0x580]; r[0x4A]=0x20; r[0x3E5]=1; r[0x3E0]=0x80;
        if(r[0x4B]) {
            --r[0x4B];
            if(r[0x4B]) { if(!(r[0x4C]&1)) goto combo_continue; }
            else if(r[0x4C]&1) ++r[0x4B];
            else goto combo_end;
            if(!(--r[0x5C4])) r[0x4C]=0;
            else {
                status=PO_NativeContact_ComboNext(r,size,ctx,read); r[0x0D]=7;
                if(status) return status;
            }
combo_continue:
            r[0x58]=3; STATE(0x91); goto combo_damage;
        }
combo_end:
        REWARD(ClearCombo); r[0x58]=3; STATE(0x8D); freeze(r,ctx,read);
combo_damage:
        REWARD(StarCountdown); r[0x3D2]=r[0x3CB]==9?0:0x81;
        if(REWARD(Damage,r[0x5C5],1)) { REWARD(ClearWindows); return 0; }
        goto opponent_reaction_down;
    }
    if(r[0x74]&0x80) {
clear_combo:
        REWARD(ClearCombo); y=0;
    }
    x=r[0x74]&3;
    if(r[0xB6+x]&0x80) goto miss;
    a=r[0x75]-r[0xB6+x];
    if(!a || (a&0x80)) {
        if(r[0xB6+x]==8) goto blocked;
        r[0x58]=2; r[0xBB]=0; return 0;
    }
    r[0xE0]=a; a=r[0xB5]-r[0x76+(r[0xB4]&1)];
    r[0xE1]=(a&0x80)?0:a;
    if(r[0xE1]) {
        r[0x58]=0; STATE(0x8D); REWARD(MacHitReaction); REWARD(LoseHearts,1);
        r[0x341]=0xFF; r[0x3D2]=0x82;
        if(REWARD(Damage,(u8)(r[0xE1]+r[0x5AF]),0)) x=r[0x3CB]==9?0:0x81;
        else { REWARD(Knockdown,0); x=0; }
        r[0x3D2]=x;
        if(REWARD(Damage,r[0xE0],1)) goto clear_freeze;
        goto opponent_down;
    }
    r[0x58]=3; r[0x3D2]=0x81;
    r[(r[0x74]&0x80)?0x3E4:0x3E5]=(r[0x74]&0x80)?5:1; r[0x3E0]=0x80;
    if(r[0xBA]) { r[0x398]=0; goto opponent_reaction_down; }
    if(r[0x3CB]==1 && (r[0x74]&0x80)) { r[0x398]=0; goto star_down; }
    if(r[0x3CB]==9 && !(r[0x74]&0x80)) r[0x3D2]=0;
    REWARD(Boost,0); a=r[0xE0]; if(r[0x74]&0x80) a+=r[0x5D3];
    if(!REWARD(Damage,a,1)) {
        if(!(r[0x74]&0x80)) goto opponent_reaction_down;
star_down:
        r[0x90]=0x82; goto opponent_down;
    }
    r[0x581]=r[0x580]; ++r[0x3B1];
    if(r[0x4A]) {
        if(!r[0x4B]) {
            PO_NativeContact_ComboStart(r,size,ctx,read); r[0x0D]=7;
            if(r[0x4B]==1) r[0x4C]=0x80;
        }
        r[0x4A]=0x20; STATE(0x91); REWARD(StarCountdown); REWARD(ClearWindows); return 0;
    }
    if(r[0x74]&0x80) { r[0x90]=0x82; REWARD(StarCountdown); goto clear_freeze; }
    STATE(0x8D);
    if(!(--r[0x347])) { r[0x347]=r[0x5B1]; if(r[0x347]) goto award; }
    if((r[0x343]&0x80) || !r[0x342]) goto clear_freeze;
    r[0xEF]=r[0x5B4]; r[0xEE]=15;
    if(r[0xEF]!=15) {
        a=r[0x18]; rotate(r,r[0xEF]>=15); r[0xEE]=a&15;
        if(r[0xEF]<=r[0xEE]) goto clear_freeze;
    }
award:
    r[0x343]=0x80; goto clear_freeze;
miss:
    r[0x58]=2; REWARD(LoseHearts,1); y=0;
    if(r[0xB6+(r[0x74]&3)]!=0x80) { freeze(r,ctx,read); y=1; }
    r[0xBB]=y; REWARD(ClearWindows); return 0;
blocked:
    r[0x58]=1; r[0x343]=r[0x4FD]=y; STATE(0x85); REWARD(LoseHearts,1);
clear_freeze:
    REWARD(ClearWindows); goto just_freeze;
opponent_reaction_down:
    STATE(0x8D);
opponent_down:
    REWARD(Knockdown,1);
just_freeze:
    freeze(r,ctx,read); return 0;
}
