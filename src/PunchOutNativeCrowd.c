#include "PunchOutNativeCrowd.h"
static u8 random_nibble(u8 *r,u8 threshold){
    if(threshold==15)return 1;
    u8 old=r[0x18];r[0x18]=(old>>3)|((old&3)<<6);
    return threshold>(old&15);
}
u8 PO_NativeCrowd_Frame(u8 *r,u16 size,void *ctx,PO_ContactRead read){
    if(!r || size<0x800 || !read)return 1;
#define ROM(a) read(ctx,7,(u16)(a))
#define STREAM(y) ROM((r[0x44]|((u16)r[0x45]<<8))+(u8)(y))
    u8 a=r[0x40],x,y;
    if(a&128){
        if(r[0x1E]&15)goto finish;
        r[0x40]=a&=127;r[0x41]=128;r[0x42]=1;r[0x43]=0;
        y=a<<1;r[0x44]=ROM(0x8CD2+y);r[0x45]=ROM(0x8CD3+y);
    }
    if(!a)goto finish;
    y=r[0x46];
    if(y){
        for(x=0;x<6;++x)r[0x410+x]=ROM(0x8A12+x);
        a=r[0x5BD+y];y=a+(a>>1);
        for(x=3;x;--x)r[0x410+x]=ROM(0x8A17+y--);
        return 0;
    }
    if(a==3 && !(r[0x1E]&15))r[0x40]=4;
    if(a==2 || a==3){
        r[0x48A]=(r[0x48A]&15)|ROM(0x8B8B+(r[0x1E]&15));r[0x4A0]=0x81;
    }
    if(r[0x410]&128)return 0;
    if(--r[0x42])goto finish;
    r[0x42]=1;
    for(u16 steps=0;steps<256;++steps){
        y=r[0x43];a=STREAM(y++);++r[0x43];x=a&31;
        switch(a>>5){
        case 0:
            if(random_nibble(r,x&15))y=STREAM(y);else ++y;
            r[0x43]=y;continue;
        case 2:case 3:{
            u8 dest=(a>>5)==3?2:0,n=x&15;
            if(n>=11)n-=5;
            u8 old=r[0x18];r[0x18]=(old>>3)|((old&3)<<6);
            y=((n<<3)|(old&7))<<1;
            r[0x400+dest]=ROM(0x8B9B+y);r[0x401+dest]=ROM(0x8B9C+y);
            goto finish;
        }
        case 4:
            a=STREAM(y);if(random_nibble(r,x&15))a&=15;else a>>=4;
            ++r[0x43];r[0x42]=a;goto finish;
        case 6:case 7:{
            u8 dest=(a>>5)==7?2:0;
            r[0x412]=r[0x400+dest];r[0x411]=r[0x401+dest];
            u16 pointer=ROM(0x8C4B+(u16)x*2)|((u16)ROM(0x8C4C+(u16)x*2)<<8);
            y=0;dest=3;a=ROM(pointer);
            for(u16 n=0;n<256;++n){
                if(a){
                    ++y;r[0x410+dest++]=a;
                    a=ROM(pointer+y);
                    if(a){++y;r[0x410+dest++]=a;continue;}
                }
                r[0x410+dest++]=0;++y;a=ROM(pointer+y);
                if(a)continue;
                r[0x410+dest]=0;++r[0x410];goto finish;
            }
            return 2;
        }
        default:return 2;
        }
    }
    return 2;
finish:
    if(r[0x410])r[0x410]|=128;
    return 0;
#undef STREAM
#undef ROM
}
