#include "PunchOutNativeVideoSeed.h"
#include "PunchOutNativeRowStorage.h"
#include "TripletAssets.h"
#include <avr/pgmspace.h>

#define DIRECTORY (PO_T3_EXTRA+480UL)
#define PARTS 4
#define SEED_OAM 36

static const u8 registers[32] PROGMEM={
    0x10,0x13,0x14,0x15,0x16,0x17,0x20,0x21,
    0x63,0x64,0x66,0x67,0x69,0x80,0x81,0x82,
    0xB0,0xB1,0xB2,0xB3,0xA0,0xA1,0xA2,0xA3,
    0xA4,0xA5,0xA6,0xA7,0xA8,0xA9,0xAA,0xAB
};
static u16 word(const u8 *p){return p[0]|((u16)p[1]<<8);}
static u32 triple(const u8 *p){return word(p)|((u32)p[2]<<16);}
static u8 epoch(void){
    __asm__ __volatile__("":::"memory");
    u8 value=PO_NativeRowStorage_Epoch();
    __asm__ __volatile__("":::"memory");
    return value;
}
static u8 physical(u8 started,u32 at,u8 *to,u8 count){
    if(!count || at>=131072UL || at+count>131072UL ||
       (u32)(u16)at+count>65536UL)return PO_VIDEO_SEED_FORMAT;
    if(started!=epoch())return PO_VIDEO_SEED_INTERRUPTED;
    u8 ok=PO_NativeRowStorage_ReadPhysical(at,to,count);
    if(started!=epoch())return PO_VIDEO_SEED_INTERRUPTED;
    return ok?0:PO_VIDEO_SEED_IO;
}
static u8 stream(u8 started,const u8 *parts,u8 count,u16 offset,u8 *to,u16 size){
    if(offset>=PO_VIDEO_SEED_BYTES || size>PO_VIDEO_SEED_BYTES-offset)
        return PO_VIDEO_SEED_FORMAT;
    u16 begin=0;
    for(u8 part=0;part<count && size;++part,parts+=5){
        u16 length=word(parts+3),end=begin+length;
        if(offset<end){
            u16 within=offset-begin,available=end-offset;
            while(available && size){
                u8 n=size>32?32:size;
                if(n>available)n=available;
                u8 error=physical(started,triple(parts)+within,to,n);
                if(error)return error;
                within+=n;offset+=n;to+=n;available-=n;size-=n;
            }
        }
        begin=end;
    }
    return size?PO_VIDEO_SEED_FORMAT:0;
}
static u8 load(u8 match,u8 *ram,u8 *oam){
    u8 dir[8+PARTS*5],values[32],magic[4],started=epoch(),error;
    error=physical(started,PO_T3_HEADER,magic,4);
    if(error)return error;
    if(word(magic)!=0x4E50 || (word(magic+2)!=0x3534 && word(magic+2)!=0x3235))return PO_VIDEO_SEED_FORMAT;
    error=physical(started,DIRECTORY,dir,8);
    if(error)return error;
    u8 count=dir[6];
    if(word(dir)!=0x564E || word(dir+2)!=0x3135 || word(dir+4)!=PO_VIDEO_SEED_BYTES ||
       !count || count>PARTS || dir[7]!=match)return PO_VIDEO_SEED_FORMAT;
    error=physical(started,DIRECTORY+8,dir+8,count*5);
    if(error)return error;
    u16 total=0;
    for(u8 index=0;index<count;++index){
        const u8 *part=dir+8+index*5;
        u32 address=triple(part);u16 size=word(part+3);
        if(!size || size>PO_VIDEO_SEED_BYTES-total || address>=131072UL ||
           address+size>131072UL || (u32)(u16)address+size>65536UL)
            return PO_VIDEO_SEED_FORMAT;
        if((address<PO_T3_EXTRA+512UL && address+size>PO_T3_EXTRA) ||
           (address<PO_T3_HEADER+512UL && address+size>PO_T3_HEADER) ||
           (address<PO_T3_CROWD_CACHE+5632UL && address+size>PO_T3_CROWD_CACHE))
            return PO_VIDEO_SEED_FORMAT;
        for(u8 prior=0;prior<index;++prior){
            const u8 *other=dir+8+prior*5;
            u32 at=triple(other);u16 bytes=word(other+3);
            if(address<at+bytes && at<address+size)return PO_VIDEO_SEED_FORMAT;
        }
        total+=size;
    }
    if(total!=PO_VIDEO_SEED_BYTES)return PO_VIDEO_SEED_FORMAT;
    error=stream(started,dir+8,count,0,magic,4);
    if(error)return error;
    if(word(magic)!=0x4856 || word(magic+2)!=0x3035)return PO_VIDEO_SEED_FORMAT;
    error=stream(started,dir+8,count,4,values,32);
    if(error)return error;
    /* The entrance leaves a coherent8x8 or8x16 geometry interpreter. */
    u8 height=values[13],stride=values[14];
    if((height!=8 && height!=16) || stride!=height/8 ||
       values[15]!=(u8)(0-stride) || ((values[0]&32)!=0)!=(height==16))
        return PO_VIDEO_SEED_FORMAT;
    error=stream(started,dir+8,count,SEED_OAM,oam,256);
    if(error)return error;
    /* All reads are now complete and coherent. Private stack/OAM survives
     * IRQs; a later SPI epoch change cannot invalidate these acquired bytes.
     * There are no further failing operations after RAM publication starts. */
    for(u8 i=0;i<32;++i)ram[pgm_read_byte(registers+i)]=values[i];
    return 0;
}
u8 PO_NativeVideoSeed_Load(u8 match,u8 *ram,u16 size,u8 *oam){
    if(match>13 || !ram || size<2048 || !oam)return PO_VIDEO_SEED_ARGUMENT;
    for(u8 attempt=0;attempt<3;++attempt){
        u8 error=load(match,ram,oam);
        if(error!=PO_VIDEO_SEED_INTERRUPTED)return error;
    }
    return PO_VIDEO_SEED_INTERRUPTED;
}
