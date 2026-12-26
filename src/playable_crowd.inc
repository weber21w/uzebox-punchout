/* Live crowd strip. Fight data stays in banks 0/1; the clean strip, two
 * presentation buffers use bank 3; a 64-slot rendered-strip cache uses bank 2.
 * Small lossless palette profiles reside in the consumed intro-fight tail
 * of bank 3. Only scratch po_lines is invalidated by the raster interrupt.
 */
typedef struct __attribute__((packed,may_alias)) {
    uint16_t front,base,hits,misses;
    uint8_t profile,pose;int8_t x;int16_t top;
    uint8_t first,count,pad;
} CrowdState;
#define CW ((CrowdState *)((uint8_t*)&po_storage+536))
#define CW_BG ((uint8_t *)((uint16_t)po_ring_palette<<8))
#define CW_SPRITE (CW_BG+256)
#define CW_OUT (CW_BG+288)
#define CW_PROFILE_BYTES 896
extern void CrowdBlend(uint8_t *,const uint8_t *,uint8_t,uint8_t);
extern void CrowdEncode(uint8_t *,const uint8_t *,uint8_t,uint8_t);
extern void CrowdRead(uint8_t,uint16_t,void *,uint16_t);
extern void CrowdWrite(uint8_t,uint16_t,const void *,uint8_t);
extern void CrowdPaletteShadow(void);
#define crowd_read CrowdRead
#define crowd_write CrowdWrite
static void crowd_load(void){
    resource_open(96+po_opponent);
    uint32_t bytes=dword(sector+4);
    if(memcmp(sector,"PCR1",4) || bytes>65536UL || bytes<512)fail(32);
    CW->base=-bytes;resource_load(bytes,196608UL+CW->base);
    CW->front=CW->base-12288;CW->hits=CW->misses=0;CW->pose=CW->profile=255;
}
/* Constant writes exported from the original initializer. Spans deliberately
 * omit every byte that PO_StartMatch preserves, including the current RNG.
 */
static void crowd_start_match(void){
    uint8_t record[3];crowd_read(3,CW->base+32,record,2);
    uint16_t at=CW->base+word(record);
    for(;;){
        crowd_read(3,at,record,3);at+=3;uint16_t offset=word(record);
        if(offset==65535)break;
        crowd_read(3,at,(uint8_t*)&core+offset,record[2]);at+=record[2];
    }
}
static void crowd_init(void){
    for(uint16_t at=0;at<2560;at+=128){
        crowd_read(1,po_ring_base+3840+at,po_lines,128);
        for(uint8_t i=0;i<3;++i)crowd_write(3,CW->base-12288+(uint16_t)i*4096+at,po_lines,128);
    }
    memset(po_lines,0,64);
    crowd_write(3,CW->base-8192+2560,po_lines,64);crowd_write(3,CW->base-4096+2560,po_lines,64);
    CW->front=CW->base-12288;CW->pose=CW->profile=255;
}
static void crowd_cache_reset(void){
    for(uint8_t i=0;i<64;++i)SpiRamWriteU8(2,(uint16_t)i*1024,0);
}
static uint16_t crowd_profile_address(uint8_t profile){
    return CW->base+512+(uint16_t)poses*32+3840+(uint16_t)profile*CW_PROFILE_BYTES;
}
static void crowd_restore(uint16_t back,uint8_t row,uint8_t left,uint8_t count){
    if(!count)return;
    uint16_t offset=(uint16_t)row*80+left;
    crowd_read(3,CW->base-12288+offset,CW_BG,count);crowd_write(3,back+offset,CW_BG,count);
}
static uint16_t crowd_finish(uint16_t back,uint16_t slot){
    crowd_read(2,slot+8,CW_BG,64);crowd_write(3,back+2560,CW_BG,64);
    return back;
}
static __attribute__((noinline)) uint16_t crowd_build(uint16_t slot,uint8_t profile,int16_t top){
    uint16_t back=CW->front==(uint16_t)(CW->base-8192)?CW->base-4096:CW->base-8192;
    /* Dedicated scratch survives raster IRQs. Fetch old bounds once, replace
     * each consumed row with its new bounds, then publish both copies once. */
    /* Filled completely before use. Keep it after .bss so the existing
     * page-aligned palette/storage layout does not move. */
    static uint8_t bounds[64] __attribute__((section(".noinit")));
    uint8_t *bound=bounds;
    crowd_read(3,back+2560,bounds,64);
    /* Four-byte ready rows: SPI address, trimmed X, byte count/bank.
     * The builder places them in unused fight space or the consumed intro
     * tail. No descriptor inflate or transparency scan runs during a fight. */
    crowd_read(3,CW->base+256+(uint16_t)po_pose*3,CW_OUT,3);
    uint16_t source=word(CW_OUT)+(uint16_t)CW->pad*4;
    uint8_t bank=CW_OUT[2];
    uint16_t data=slot+72;uint8_t loaded=po_epoch-1;
    for(uint8_t row=0;row<32;++row){
        uint8_t left=0,count=0,y=row+48;
again:
        left=count=0;
        if(loaded!=po_epoch){
            crowd_read(3,crowd_profile_address(profile),po_lines,320);
            loaded=po_epoch;
            SpiRamReadInto(bank,source,po_lines+320,(uint8_t)(CW->count*4));
            if(loaded!=po_epoch){loaded=po_epoch-1;goto again;}
        }
        if(y>=CW->first && y<CW->first+CW->count){
            uint8_t *p=po_lines+320+(uint8_t)(y-CW->first)*4;
            uint16_t address=word(p);int16_t x=p[2]+po_x;
            uint8_t flags=p[3],n=flags&63;
            if(loaded!=po_epoch)goto again;
            if(n){
                crowd_read(flags>>7,address,CW_SPRITE,n);
                left=(uint8_t)PO_RingLayout(x);
                uint16_t end=x+(uint16_t)n*2;if(end>240)end=240;
                count=(uint8_t)PO_RingLayout(end+2)-left;
                uint8_t begin=left*3,even=begin&254;
                uint16_t clean=CW->base+512+(uint16_t)poses*32+(uint16_t)row*120+(even>>1);
                crowd_read(3,clean,CW_BG,((begin-even)+count*3+1)>>1);
                uint8_t shift=x-even;
                CrowdBlend(CW_BG+(shift>>1),CW_SPRITE,n,shift&1);
                uint8_t pixel=begin-even;
                CrowdEncode(CW_OUT,CW_BG+(pixel>>1),count,pixel&1);
            }
        }
        if(loaded!=po_epoch)goto again;
        crowd_write(2,data,CW_OUT,count);data+=count;
        uint8_t old=bound[0],n=bound[1],end=old+n;
        if(!count)crowd_restore(back,row,old,n);
        else{
            if(old<left)crowd_restore(back,row,old,(end<left?end:left)-old);
            if(end>left+count)crowd_restore(back,row,old>left+count?old:left+count,end-(old>left+count?old:left+count));
            crowd_write(3,back+(uint16_t)row*80+left,CW_OUT,count);
        }
        bound[0]=left;bound[1]=count;bound+=2;
    }
    crowd_write(2,slot+8,bounds,64);
    crowd_write(3,back+2560,bounds,64);
    CW_OUT[0]=165;CW_OUT[1]=po_pose;CW_OUT[2]=po_x;
    CW_OUT[3]=top;CW_OUT[4]=top>>8;CW_OUT[5]=profile;
    crowd_write(2,slot,CW_OUT,8);
    return back;
}
static uint16_t crowd_present(uint16_t slot){
    uint16_t back=CW->front==(uint16_t)(CW->base-8192)?CW->base-4096:CW->base-8192,data;uint8_t epoch;
    uint8_t row=0;data=slot+72;
retry:
    epoch=po_epoch;crowd_read(2,slot+8,po_lines,64);crowd_read(3,back+2560,po_lines+64,64);
    if(epoch!=po_epoch)goto retry;
    /* Completed rows survive the IRQ. Reload scratch metadata and resume
     * at the next unfinished row rather than copying the entire strip again. */
    for(;row<32;++row){
        uint8_t left=po_lines[row*2],count=po_lines[row*2+1];
        uint8_t old=po_lines[64+row*2],n=po_lines[65+row*2],end=old+n;
        if(epoch!=po_epoch)goto retry;
        if(!count)crowd_restore(back,row,old,n);
        else{
            if(old<left)crowd_restore(back,row,old,(end<left?end:left)-old);
            if(end>left+count)crowd_restore(back,row,old>left+count?old:left+count,end-(old>left+count?old:left+count));
            crowd_read(2,data,CW_BG,count);data+=count;
            crowd_write(3,back+(uint16_t)row*80+left,CW_BG,count);
        }
    }
    return crowd_finish(back,slot);
}
static void crowd_prepare(void){
    int16_t top=(int16_t)ybase+po_y+ymin;uint16_t front=CW->base-12288;uint8_t profile=CW->profile==255?0:CW->profile;
    crowd_read(3,CW->base+64+(uint16_t)po_pose*2,CW_OUT,2);
    int16_t first=top+CW_OUT[0],last=top+CW_OUT[1];
    if(first<last && first<80 && last>48){
        CW->first=first>48?first:48;CW->pad=CW->first-first;CW->count=(last<80?last:80)-CW->first;
        if(CW->front!=front && CW->pose==po_pose && CW->x==po_x && CW->top==top)front=CW->front;
        else{
            uint16_t slot=(((uint8_t)(po_pose*7)^((uint8_t)po_x)^((uint8_t)top*3))&63)*1024;
            crowd_read(2,slot,CW_OUT,8);
            if(CW_OUT[0]==165 && CW_OUT[1]==po_pose && CW_OUT[2]==(uint8_t)po_x && (int16_t)word(CW_OUT+3)==top){++CW->hits;profile=CW_OUT[5];front=crowd_present(slot);}
            else{
                ++CW->misses;
                crowd_read(3,CW->base+512+(uint16_t)po_pose*32+((top+128)>>3),CW_OUT,1);
                profile=CW_OUT[0];front=crowd_build(slot,profile,top);
            }
        }
    }
    /* A cold crowd build can finish late in the foreground window. Always
     * start body descriptor publication at a fresh boundary, even if that
     * build crossed a previous field, so scanout cannot see its half-decoded
     * pose or splice a new crowd head onto the preceding body. */
    if(po_enabled){ClearVsyncFlag();WaitVsync(1);}
    __asm__ __volatile__(".global po_crowd_vblank\npo_crowd_vblank:":::"memory");
    if(front && profile!=CW->profile){
        uint16_t address=crowd_profile_address(profile)+320;
        crowd_read(3,address,CW_BG+64,192);
        crowd_read(3,address+192,CW_BG-192,192);
        crowd_read(3,address+384,po_palette+64,192);
        CrowdPaletteShadow();
        CW->profile=profile;
    }
    uint8_t saved=SREG;__asm__ __volatile__("cli":::"memory");CW->front=front;SREG=saved;
    CW->pose=po_pose;CW->x=po_x;CW->top=top;
    __asm__ __volatile__(".global po_crowd_published\npo_crowd_published:":::"memory");
}
