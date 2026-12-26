/* Resident two-bank crowd compositor. The caller caches native pose commands
 * before calling this worker and commits crowd/body fronts together. */
#include "TripletAssets.h"
#include "TripletCrowdCache.h"
typedef struct __attribute__((packed,may_alias)) {
    uint16_t front,base,hits,misses;
    uint8_t profile,pose;int8_t x;int16_t top;
    uint8_t first,count,pad;
} CrowdState;
#define CW ((CrowdState *)((uint8_t*)&po_storage+536))
#define CW_BG po_ring_lookup
#define CW_SPRITE (CW_BG+256)
#define CW_OUT (CW_BG+288)
#define CW_CLEAN 3840
#define CW_FRONT ((uint16_t)PO_T3_CROWD_FRONT)
#define CW_BACK ((uint16_t)PO_T3_CROWD_BACK)
#define CW_PROFILE_BYTES 896
extern uint8_t po_ring_lookup[],po_triplet_inverse[],po_triplet_dispatch[],po_triplet_crowd_hash[];
extern void CrowdRead(uint8_t,uint16_t,void *,uint16_t);
extern void CrowdWrite(uint8_t,uint16_t,const void *,uint8_t);
extern void CompactCrowdBlend(uint8_t *,const uint8_t *,uint8_t,uint8_t);
extern void PO_TripletCrowdEncode(uint8_t *,const uint8_t *,uint8_t,uint8_t);
extern void PO_TripletCrowdRow(const uint8_t *,uint8_t *,const uint8_t *,uint8_t);
#define crowd_read CrowdRead
#define crowd_write CrowdWrite

static void crowd_load(void){
    /* The low byte of base is the RGB inverse shift; pad tracks the loaded
     * hash profile. Fixed asset addresses avoid adding persistent pointers. */
    CW->base=SpiRamReadU8(0,(uint16_t)PO_T3_EXTRA+393);
    CW->front=CW_CLEAN;CW->hits=CW->misses=0;CW->pose=CW->profile=CW->pad=255;
}
static void crowd_start_match(void){
#if PO_ROM_MAC_MOTION
    /* Native packets omit zero runs; reset the complete core before loading. */
    memset(&core,0,sizeof(core));
#endif
    uint8_t record[3];crowd_read(0,(uint16_t)PO_T3_CROWD_NATIVE+32,record,2);
    uint16_t at=(uint16_t)PO_T3_CROWD_NATIVE+word(record);
    for(;;){
        crowd_read(0,at,record,3);at+=3;uint16_t offset=word(record);
        if(offset==65535)break;
        crowd_read(0,at,(uint8_t*)&core+offset,record[2]);at+=record[2];
    }
}
static void crowd_init(void){
    for(uint16_t at=0;at<2560;at+=128){
        crowd_read(1,CW_CLEAN+at,po_lines,128);
        crowd_write(1,CW_FRONT+at,po_lines,128);crowd_write(1,CW_BACK+at,po_lines,128);
    }
    memset(po_lines,0,64);
    crowd_write(1,CW_FRONT+2560,po_lines,64);crowd_write(1,CW_BACK+2560,po_lines,64);
    CW->front=CW_CLEAN;CW->pose=CW->profile=CW->pad=255;
}
static void crowd_cache_reset(void){
    for(uint8_t i=0;i<8;++i)SpiRamWriteU8(0,PO_TripletCrowdSlot(i),0);
}
static uint16_t crowd_profile_address(uint8_t profile){
    return (uint16_t)PO_T3_CROWD_NATIVE+512+(uint16_t)poses*32+3840+(uint16_t)profile*CW_PROFILE_BYTES;
}
static void crowd_restore(uint16_t back,uint8_t row,uint8_t left,uint8_t count){
    if(!count)return;
    uint16_t at=(uint16_t)row*80+left;
    crowd_read(1,CW_CLEAN+at,CW_BG,count);crowd_write(1,back+at,CW_BG,count);
}
static uint16_t crowd_finish(uint16_t back,uint16_t slot){
    crowd_read(0,slot+8,CW_BG,64);crowd_write(1,back+2560,CW_BG,64);return back;
}
static void crowd_hash(uint8_t profile){
    if(CW->pad==profile)return;
    uint16_t at=crowd_profile_address(profile);
    crowd_read(0,at,po_triplet_dispatch,64);crowd_read(0,at+64,po_triplet_crowd_hash,256);
    CW->pad=profile;
}
static __attribute__((noinline)) uint16_t crowd_build(uint16_t slot,uint8_t profile,int16_t top){
    uint16_t back=CW->front==CW_FRONT?CW_BACK:CW_FRONT;
    static uint8_t bounds[64] __attribute__((section(".noinit")));
    crowd_read(1,back+2560,bounds,64);crowd_hash(profile);
    uint16_t data=slot+72;uint8_t loaded=po_epoch-1;
    for(uint8_t row=0;row<32;++row){
        uint8_t left=0,count=0,y=row+48;
again:
        left=count=0;
        if(loaded!=po_epoch){
            loaded=po_epoch;crowd_read(1,(uint16_t)PO_T3_INDEX_LUT,po_lines,384);
            if(loaded!=po_epoch)goto again;
        }
        if(y>=CW->first && y<CW->first+CW->count){
            uint16_t source=(uint16_t)PO_T3_POSE_CACHE+(uint16_t)(y-top)*3;
            crowd_read(1,source,CW_OUT,3);
            uint16_t address=word(CW_OUT);uint8_t flags=CW_OUT[2];
            int16_t x=(flags&127)+24+po_x;
            crowd_read(flags>>7,address,po_lines+384,22);
            uint8_t last=po_lines[405]^po_blue;
            last=po_triplet_inverse[(last>>(uint8_t)CW->base)&63];
            PO_TripletCrowdRow(po_lines+384,CW_SPRITE,po_lines,last);
            if(loaded!=po_epoch)goto again;
            uint8_t begin=0,end=32;
            while(begin<end && !CW_SPRITE[begin])++begin;
            while(end>begin && !CW_SPRITE[end-1])--end;
            uint8_t n=end-begin;x+=(uint16_t)begin*2;
            if(n){
                left=(uint8_t)PO_RingLayout(x);
                uint16_t right=x+(uint16_t)n*2;if(right>240)right=240;
                count=(uint8_t)PO_RingLayout(right+2)-left;
                uint8_t start=left*3,even=start&254;
                uint16_t clean=(uint16_t)PO_T3_CROWD_NATIVE+512+(uint16_t)poses*32+(uint16_t)row*120+(even>>1);
                crowd_read(0,clean,CW_BG,((start-even)+count*3+1)>>1);
                uint8_t shift=x-even;
                CompactCrowdBlend(CW_BG+(shift>>1),CW_SPRITE+begin,n,shift&1);
                uint8_t pixel=start-even;
                PO_TripletCrowdEncode(CW_OUT,CW_BG+(pixel>>1),count,pixel&1);
            }
        }
        if(loaded!=po_epoch)goto again;
        crowd_write(0,data,CW_OUT,count);data+=count;
        uint8_t *bound=bounds+row*2,old=bound[0],n=bound[1],end=old+n;
        if(!count)crowd_restore(back,row,old,n);
        else{
            if(old<left)crowd_restore(back,row,old,(end<left?end:left)-old);
            if(end>left+count)crowd_restore(back,row,old>left+count?old:left+count,end-(old>left+count?old:left+count));
            crowd_write(1,back+(uint16_t)row*80+left,CW_OUT,count);
        }
        bound[0]=left;bound[1]=count;
    }
    crowd_write(0,slot+8,bounds,64);crowd_write(1,back+2560,bounds,64);
    CW_OUT[0]=165;CW_OUT[1]=po_pose;CW_OUT[2]=po_x;
    CW_OUT[3]=top;CW_OUT[4]=top>>8;CW_OUT[5]=profile;
    crowd_write(0,slot,CW_OUT,8);return back;
}
static uint16_t crowd_present(uint16_t slot){
    uint16_t back=CW->front==CW_FRONT?CW_BACK:CW_FRONT,data=slot+72;uint8_t epoch,row=0;
retry:
    epoch=po_epoch;crowd_read(0,slot+8,po_lines,64);crowd_read(1,back+2560,po_lines+64,64);
    if(epoch!=po_epoch)goto retry;
    for(;row<32;++row){
        uint8_t left=po_lines[row*2],count=po_lines[row*2+1];
        uint8_t old=po_lines[64+row*2],n=po_lines[65+row*2],end=old+n;
        /* All four bounds must be captured before sampling the epoch. LTO
         * otherwise deferred left until after the check, so a video IRQ
         * could turn that one coordinate into a cleared-scratch color. */
        __asm__ __volatile__("":::"memory");
        if(epoch!=po_epoch)goto retry;
        if(!count)crowd_restore(back,row,old,n);
        else{
            if(old<left)crowd_restore(back,row,old,(end<left?end:left)-old);
            if(end>left+count)crowd_restore(back,row,old>left+count?old:left+count,end-(old>left+count?old:left+count));
            crowd_read(0,data,CW_BG,count);data+=count;crowd_write(1,back+(uint16_t)row*80+left,CW_BG,count);
        }
    }
    return crowd_finish(back,slot);
}
static uint16_t crowd_prepare(uint8_t *pending_profile){
    int16_t top=(int16_t)ybase+po_y+ymin;uint16_t front=CW_CLEAN;uint8_t profile=CW->profile==255?0:CW->profile;
    crowd_read(0,(uint16_t)PO_T3_CROWD_NATIVE+64+(uint16_t)po_pose*2,CW_OUT,2);
    int16_t first=top+CW_OUT[0],last=top+CW_OUT[1];
    if(first<last && first<80 && last>48){
        CW->first=first>48?first:48;CW->count=(last<80?last:80)-CW->first;
        if(CW->front!=front && CW->pose==po_pose && CW->x==po_x && CW->top==top)front=CW->front;
        else{
            uint16_t slot=PO_TripletCrowdSlot(((uint8_t)(po_pose*7)^(uint8_t)po_x^((uint8_t)top*3))&7);
            crowd_read(0,slot,CW_OUT,8);
            if(CW_OUT[0]==165 && CW_OUT[1]==po_pose && CW_OUT[2]==(uint8_t)po_x && (int16_t)word(CW_OUT+3)==top){
                ++CW->hits;profile=CW_OUT[5];front=crowd_present(slot);
            }else{
                ++CW->misses;crowd_read(0,(uint16_t)PO_T3_CROWD_NATIVE+512+(uint16_t)po_pose*32+((top+128)>>3),CW_OUT,1);
                profile=CW_OUT[0];front=crowd_build(slot,profile,top);
            }
        }
    }
    *pending_profile=profile;return front;
}
static void crowd_publish_profile(uint8_t profile){
    if(profile==CW->profile)return;
    uint16_t address=crowd_profile_address(profile)+320;
    crowd_read(0,address,CW_BG+64,192);crowd_read(0,address+192,CW_BG-192,192);
    crowd_read(0,address+384,po_palette+64,192);
    extern uint8_t po_triplet_mutable;
    memcpy((uint8_t*)&po_storage+552,po_palette+po_triplet_mutable,36);
}
