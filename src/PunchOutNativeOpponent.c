#include "PunchOutNativeOpponent.h"

static u8 byte(u8 *r,void *ctx,PO_ContactRead read,u16 address) {
    return address<0x2000?r[address&0x7FF]:read(ctx,r[2],address);
}
static u16 pointer(u8 *r,u8 zp) { return r[zp]|((u16)r[(u8)(zp+1)]<<8); }
static u8 indirect(u8 *r,void *ctx,PO_ContactRead read,u8 zp,u8 y) {
    return byte(r,ctx,read,pointer(r,zp)+y);
}
#define VALIDATE() do { if(!r || size<0x800 || !read) return 1; } while(0)
#define READ(z,y) indirect(r,ctx,read,z,y)
u8 PO_NativeOpponent_Profile(u8 *r,u16 size,void *ctx,PO_ContactRead read) {
    u8 a,x,y=0,count;u16 destination,sum;
    VALIDATE();
    if(!r[0x30]) return 0;
    a=READ(0x31,y);
    if(a<0xD0) { if(a!=r[0x311]) return 0; a=READ(0x31,++y); }
    for(u16 steps=0;steps<256;++steps) {
        ++y;
        if(a<0xE0) { a&=0x87; r[0x37]=a; if(a) goto next; }
        if(a<0xF0) {
            if(a==0xE0) goto next;
            r[0xE0]=a&15; r[0xE1]=READ(0x31,y++); r[0xE2]=READ(0x31,y++); x=0;
            do {
                a=READ(0x31,y++);
                /* Original STA ($E1,X), not linear destination+X. */
                destination=pointer(r,(u8)(0xE1+x));
                if(destination>=0x2000) return 1;
                r[destination&0x7FF]=a; ++x;
            } while(--r[0xE0]);
        } else if(a==0xFF) {
            x=READ(0x31,y++); r[0xE2]=READ(0x31,y++); a=READ(0x31,y++); r[0xE3]=y;
            y=a; r[0xE0]=READ(0x33,y++); r[0xE1]=READ(0x33,y); y=0;
            do { r[0x500+x]=READ(0xE0,y++); ++x; } while(--r[0xE2]);
            y=r[0xE3];
            /* A zero restored Y falls into the $FE single-byte handler. */
            if(!y) goto single;
        } else if(a==0xFE || a==0xFD) {
            count=a==0xFE?1:2;
copy_inline:
            r[0xE0]=count; x=READ(0x31,y++);
            do { r[0x500+x]=READ(0x31,y++); ++x; } while(--r[0xE0]);
        }
next:
        a=READ(0x31,y);
        if(!a) { a=READ(0x31,++y); continue; }
        sum=(u16)r[0x31]+y; r[0x31]=sum; r[0x32]+=sum>>8; return 0;
single:
        count=1; goto copy_inline;
    }
    return 2;
}
static void select_set(u8 *r,u8 value) {
    u8 x,y;
    r[0x35]=value&7; x=(r[0x35]&6)<<4; r[0xEE]=x; y=x+((r[0x35]&1)<<1);
    r[0x3B]=r[0x500+y]; r[0x3C]=r[0x501+y]; r[0x3A]=r[0x37]=0; r[0x39]=1;
    r[0x584]=r[0x504+x]; r[0x580]=r[0x581]=r[0x505+x];
    r[0x582]=r[0x506+x]&7; r[0x583]=r[0x506+x]>>3;
    for(y=0;y<8;++y) r[0x585+y]=r[0x507+x+y];
    r[0x36]=0x80;
}
void PO_NativeOpponent_Select(u8 *r,u16 size) {
    u8 flags;
    if(!r || size<0x800 || (r[0x90]&0x7F)!=1) return;
    flags=r[0x36]; if(flags&0x80) return;
    if(!flags) { if(r[0x37]&0x80) select_set(r,r[0x37]); return; }
    if(flags&1) select_set(r,1);
    else if(flags&2) select_set(r,7);
    else if(flags&4) select_set(r,6);
    else if(flags&8) select_set(r,2);
}
static u8 rotate(u8 *r,u8 carry) {
    for(u8 i=0;i<3;++i) { u8 bit=r[0x18]&1; r[0x18]=(r[0x18]>>1)|(carry<<7); carry=bit; }
    return carry;
}
static void dispatch(u8 *r,u8 y,u16 handler) {
    r[0x4C9]=y; r[0xEE]=handler; r[0xEF]=handler>>8;
}
u8 PO_NativeOpponent_Pattern(u8 *r,u16 size,void *ctx,PO_ContactRead read) {
    u8 a,x,y,old,carry;u16 sum,destination;
    VALIDATE();
    if(!r[0x38] || r[0x90]!=1) return 0;
    if(--r[0x39]) return 0;
    ++r[0x39];
    for(u16 steps=0;steps<256;++steps) {
        y=r[0x3A]; a=READ(0x3B,y++); ++r[0x3A]; x=a&15;
        if(a<0x80) {
            if(a>=0x30) return 3;
            dispatch(r,y,a<0x10?0xB1C1:(a<0x20?0xB1CE:0xB1DF));
            if(a<0x10) { r[0x39]=x; ++r[0x3A]; goto action; }
            if(a<0x20) {
                r[0xEF]=x; r[0xEE]=15;
                if(x!=15) { old=r[0x18]; rotate(r,0); r[0xEE]=old&15; if(x<=r[0xEE]) { carry=0; goto skip; } }
                goto jump;
            }
            carry=0;
indexed_random:
            r[0x39]=x; old=r[0x18]; rotate(r,carry);
            sum=(old&7)+(u16)r[0x3A]; y=sum; carry=sum>>8;
            r[0x3A]+=8+carry;
            if(r[0x3A]) goto action;
            /* Wrapped indexed-random instruction falls through $B1F4. */
            a=0;
        }
        if(a<0x90) {
            if(!x) goto delay;
            if(x!=1) { a=x<<2; if(a) { r[0x39]=a; return 0; } goto copy_block; }
            carry=1;
random_delay:
            old=r[0x18]; carry=rotate(r,carry);
            /* BMI tests the third ROR's memory result, not the old A. */
            if(!(r[0x18]&0x80)) {
                if(++y) goto delay;
                a=old<<2;
                if(a) { r[0x39]=a; return 0; }
                goto copy_block;
            }
            a=READ(0x3B,y); if(!++y) goto random_delay;
            ++y; goto store_delay;
delay:
            a=READ(0x3B,y++);
store_delay:
            r[0x3A]=y; r[0x39]=a; return 0;
        }
        if(a<0xF0) {
copy_block:
            r[0xE0]=x; r[0xE1]=READ(0x3B,y++); r[0xE2]=READ(0x3B,y++);
            do {
                a=READ(0x3B,y); destination=pointer(r,0xE1);
                if(destination>=0x2000) return 1;
                r[destination&0x7FF]=a; ++y; ++r[0xE1];
            } while(--r[0xE0]);
            r[0x3A]=y; continue;
        }
        if(x>4) return 3;
        dispatch(r,y,x==0?0xB24A:x==1?0xB250:x==2?0xB259:x==3?0xB26A:0xB273);
        if(!x) { select_set(r,r[0x584]); return 0; }
        if(x==1) { r[0x36]&=0x7F; continue; }
        if(x==2) { x=READ(0x3B,y++); a=READ(0x3B,y++); if(a!=r[x]) { carry=a>=r[x]; goto skip; } goto jump; }
        if(x==3) { r[0x3D]=READ(0x3B,y); ++r[0x3A]; continue; }
        if(--r[0x3D]) goto jump;
        carry=0;
skip:
        ++y;
        /* A wrapped B1DC index falls into the indexed random-action handler. */
        if(!y) goto indexed_random;
        r[0x3A]=y; continue;
jump:
        r[0x3A]=READ(0x3B,y); continue;
action:
        r[0x90]=READ(0x3B,y); r[0x92]=1; return 0;
    }
    return 2;
}

static u8 direction(u8 *r) {
    r[0xE7]=r[0x4FF]&0x7F;
    return r[0xD2]>>3;
}
static u8 chance(u8 *r,u8 threshold,u8 mask) {
    u8 old;
    r[0xEF]=threshold; r[0xEE]=mask;
    if(threshold==mask) return 1;
    old=r[0x18]; rotate(r,threshold>=mask); r[0xEE]=old&mask;
    return threshold>r[0xEE];
}
/* $C291: directional vulnerability and reaction to Mac's new punch. */
void PO_NativeOpponent_React(u8 *r,u16 size) {
    u8 a,x,dir;
    if(!r || size<0x800 || !r[0x90]) return;
    if(r[0x90]==0x81) {
        if(!(r[0xAC]&0x80)) { r[0x4FE]=r[0xAC]=0; r[0x4FF]|=0x80; }
    } else if(r[0x90]==1) {
        if(r[0x4FD]) {
            --r[0x4FD]; if(r[0x4FD]==0x80) r[0x4FD]=0;
            if(!r[0x4FD]) { dir=direction(r); r[0x4FF]=dir|0x80; }
        } else if(r[0xAC] && !(r[0xAC]&0x80)) {
            if(r[0x4FE]) {
                --r[0x4FE]; dir=direction(r);
                if(dir!=r[0xE7]) { r[0x4FD]=r[0x5B8]; r[0x4FE]=0; }
            } else if((r[0x50]&0x7F)==1) {
                dir=direction(r);
                if(dir!=r[0xE7]) {
                    if(r[0x5BC]&0x80) r[0x4FD]=r[0x5B8];
                    else { r[0x4FE]=r[0x5BC]; dir=direction(r); r[0x4FF]=dir|0x80; }
                }
            }
        }
    }
    if(!r[0x99]) return;
    r[0xE5]=r[0x99]; r[0x99]=r[0xE7]=0;
    if(r[0x4FD]) {
        if(!(r[0x4FD]&0x80)) r[0x4FD]=r[r[0x4FD]>=r[0x5B9]?0x5BA:0x5BB];
        return;
    }
    if(r[0x97] || r[0x4A]) return;
    a=r[0x74];
    if(!r[0x348] && (a&0x80)) { r[0x90]=0x83; return; }
    if(r[0x3CB]==1 && (a&0x80)) return;
    if(r[0x3CB]==7) { if(a&0x80) r[0x90]=0x83; return; }
    if(a&0x80) { r[0x90]=0x89; return; }
    x=a&2; r[0xE6]=(x^2)>>1;
    if((r[0xE5]&0x80) && (r[0xE5]&0x7F&r[0x58A]) && chance(r,r[0x58B],0xFF) && r[0x58C]) {
        r[0x90]=r[0x58C]; return;
    }
    if(!(r[0xAC]&0x80) && (r[0x90]&0x7F)==1 && (r[0x4FF]&0x7F)==r[0xE6]) ++r[0xE7];
    if(x) {
        if(!r[0xE7] && !chance(r,r[0x587],0xFF)) return;
        a=r[0x589];
high:
        if(chance(r,a&0x7F,0x7F)) r[0xAB]=1;
        r[0xE7]=0x89; r[0x90]=0x89+(r[0x74]&3); return;
    }
    if(!r[0xE7] && !chance(r,r[0x586],0xFF)) return;
    a=r[0x588]; if(a&0x80) goto high;
    if(chance(r,r[0x588],0x7F)) r[0xAB]=0x80;
    r[0xE7]=0x83; r[0x90]=0x83+(r[0x74]&1);
}

u8 PO_NativeOpponent_Schedule(u8 *r,u16 size,void *ctx,PO_ContactRead read) {
    u8 result=PO_NativeOpponent_Profile(r,size,ctx,read);
    if(result) return result;
    PO_NativeOpponent_Select(r,size);
    PO_NativeOpponent_React(r,size);
    return PO_NativeOpponent_Pattern(r,size,ctx,read);
}