/* Lossless columnar entrance seed. Match-time only, no static allocation.
 * Keep the old implementation as a one-attempt compatibility backend.
 */
#include "NativeVideoSeedCompressed.h"
#define PO_NativeVideoSeed_Load PO_NativeVideoSeed_LoadLegacy
#include "PunchOutNativeVideoSeed.c"
#undef PO_NativeVideoSeed_Load

typedef struct {
    const u8 *parts;
    u16 size,at;
    u8 count,started,position,available,buffer[16];
} SeedInput;

static u8 compressed_read(SeedInput *s,u8 n){
    u16 begin=0,offset=s->at;u8 *to=s->buffer;
    if(!n || offset>=s->size || n>s->size-offset)return PO_VIDEO_SEED_FORMAT;
    for(u8 i=0;i<s->count && n;++i){
        const u8 *part=s->parts+(u16)i*5;u16 end=begin+word(part+3);
        if(offset<end){
            u16 within=offset-begin,available=end-offset;u8 bytes=n;
            if(bytes>available)bytes=available;
            u8 error=physical(s->started,triple(part)+within,to,bytes);
            if(error)return error;
            offset+=bytes;to+=bytes;n-=bytes;
        }
        begin=end;
    }
    return n?PO_VIDEO_SEED_FORMAT:0;
}

static u8 take(SeedInput *s,u8 *value){
    if(s->at>=s->size)return PO_VIDEO_SEED_FORMAT;
    if(s->position==s->available){
        u16 remaining=s->size-s->at;u8 n=remaining>16?16:remaining;
        u8 error=compressed_read(s,n);if(error)return error;
        s->position=0;s->available=n;
    }
    *value=s->buffer[s->position++];++s->at;return 0;
}

static u8 decoded(u16 at,u8 value,u8 *values,u8 *oam){
    if(at<4){
        u8 expected=at==0?'V':at==1?'H':at==2?'5':'0';
        return value==expected?0:PO_VIDEO_SEED_FORMAT;
    }
    if(at<36)values[at-4]=value;
    else if(oam){
        u16 index=at-36;
        oam[(u8)((index&63)*4+(index>>6))]=value;
    }
    return 0;
}

static u8 decompress(const u8 *parts,u8 count,u16 size,u8 started,
    u8 *values,u8 *oam){
    SeedInput input={parts,size,0,count,started,0,0,{0}};u16 output=0;
    while(output<PO_VIDEO_SEED_BYTES){
        u8 token,value=0,error=take(&input,&token);if(error)return error;
        u8 length=(token&127)+1;
        if(length>PO_VIDEO_SEED_BYTES-output)return PO_VIDEO_SEED_FORMAT;
        if(token&128){error=take(&input,&value);if(error)return error;}
        for(u8 i=0;i<length;++i){
            if(!(token&128)){error=take(&input,&value);if(error)return error;}
            error=decoded(output++,value,values,oam);if(error)return error;
        }
    }
    return input.at==input.size?0:PO_VIDEO_SEED_FORMAT;
}

static u8 geometry(const u8 *values){
    u8 height=values[13],stride=values[14];
    return (height==8 || height==16) && stride==height/8 &&
        values[15]==(u8)(0-stride) && ((values[0]&32)!=0)==(height==16);
}

static u8 compressed_load(u8 match,u8 *ram,u8 *oam,u8 started){
    u8 dir[8+PARTS*5],values[32],magic[4];
    u8 error=physical(started,PO_T3_HEADER,magic,4);if(error)return error;
    if(word(magic)!=0x4e50 || (word(magic+2)!=0x3534 && word(magic+2)!=0x3235))return PO_VIDEO_SEED_FORMAT;
    error=physical(started,DIRECTORY,dir,8);if(error)return error;
    u16 encoded=word(dir+4);u8 count=dir[6];
    if(word(dir)!=0x5a4e || word(dir+2)!=0x3537 || encoded<2 ||
       encoded>PO_VIDEO_SEED_COMPRESSED_MAX_BYTES || !count || count>PARTS || dir[7]!=match)return PO_VIDEO_SEED_FORMAT;
    error=physical(started,DIRECTORY+8,dir+8,count*5);if(error)return error;
    u16 total=0;
    for(u8 index=0;index<count;++index){
        const u8 *part=dir+8+(u16)index*5;u32 address=triple(part);u16 size=word(part+3);
        if(!size || size>encoded-total || address>=131072UL || address+size>131072UL ||
           (u32)(u16)address+size>65536UL)return PO_VIDEO_SEED_FORMAT;
        if((address<PO_T3_EXTRA+512UL && address+size>PO_T3_EXTRA) ||
           (address<PO_T3_HEADER+512UL && address+size>PO_T3_HEADER) ||
           (address<PO_T3_CROWD_CACHE+5632UL && address+size>PO_T3_CROWD_CACHE))return PO_VIDEO_SEED_FORMAT;
        for(u8 prior=0;prior<index;++prior){
            const u8 *other=dir+8+(u16)prior*5;u32 at=triple(other);u16 bytes=word(other+3);
            if(address<at+bytes && at<address+size)return PO_VIDEO_SEED_FORMAT;
        }
        total+=size;
    }
    if(total!=encoded)return PO_VIDEO_SEED_FORMAT;
    /* Validate the entire stream and geometry before touching private OAM.
     * The second pass then writes its columns directly, without a292-byte
     * temporary or persistent SRAM. RAM remains unchanged on every failure.
     */
    error=decompress(dir+8,count,encoded,started,values,0);if(error)return error;
    if(!geometry(values))return PO_VIDEO_SEED_FORMAT;
    error=decompress(dir+8,count,encoded,started,values,oam);if(error)return error;
    if(!geometry(values))return PO_VIDEO_SEED_FORMAT;
    for(u8 i=0;i<32;++i)ram[pgm_read_byte(registers+i)]=values[i];
    return 0;
}

u8 PO_NativeVideoSeed_Load(u8 match,u8 *ram,u16 size,u8 *oam){
    if(match>13 || !ram || size<2048 || !oam)return PO_VIDEO_SEED_ARGUMENT;
    for(u8 attempt=0;attempt<3;++attempt){
        u8 started=epoch(),magic[4];u8 error=physical(started,DIRECTORY,magic,4);
        if(!error){
            if(word(magic)==0x564e && word(magic+2)==0x3135)error=load(match,ram,oam);
            else if(word(magic)==0x5a4e && word(magic+2)==0x3537)error=compressed_load(match,ram,oam,started);
            else error=PO_VIDEO_SEED_FORMAT;
        }
        if(error!=PO_VIDEO_SEED_INTERRUPTED)return error;
    }
    return PO_VIDEO_SEED_INTERRUPTED;
}
