#define PO_T3_STATIC_CROWD 1
/* Fast 60FPS v2 resident two-bank crowd compositor:
 * - Decodes opponent rows directly via resident SRAM RGB pages + inlined
 *   po_triplet_inverse during SPI waits, returning (begin, end) from ASM.
 * - Fused PO_CrowdReadBlend streams clean crowd from bank 0 while blending
 *   CW_SPRITE during SPI waits (eliminates CompactCrowdBlend pass).
 * - Fused PO_CrowdEncodeWrite overlaps inlined hash encode with SPI write.
 * - Reuses decoded pose pointers directly from po_lines (zero PO_T3_POSE_CACHE
 *   write/read on tall unseeded cold poses!).
 * - Skips bank-0 cache writes on sliding (po_x!=0) and tall (>12 rows) poses,
 *   enabling single-pass merged span writes with zero crowd_restore_edges.
 * - Tracks populated dynamic slots in 1-byte cw_slot_mask (skips empty SPI reads).
 */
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
extern uint16_t PO_CrowdReadDecodeRow(uint8_t,uint16_t,uint8_t);
extern uint8_t PO_CrowdReadBlend(uint16_t,uint8_t,const uint8_t *,uint8_t,uint8_t);
extern uint8_t PO_CrowdEncodeWrite(uint16_t,const uint8_t *,uint8_t,uint8_t);
static void triplet_buf_cache_reset(void);
static uint8_t triplet_pose(void);
#define crowd_read CrowdRead
#define crowd_write CrowdWrite

static uint8_t cw_slot_mask UI_STORAGE;
static uint8_t cw_pending_idx UI_STORAGE;
static uint8_t cw_cold UI_STORAGE,cw_flash_t UI_STORAGE,cw_flash_slot UI_STORAGE,cw_step UI_STORAGE;
static uint8_t cw_anim_mask[2] UI_STORAGE;
static uint8_t cw_flash_save[6] UI_STORAGE;
static uint8_t cw_bounds[64] __attribute__((section(".noinit")));
static const uint8_t po_crowd_slots[16] PROGMEM={
    7,55,14,71,
    6,54,22,70,
    5,58,11,69,
    11,55,19,63
};

static void crowd_load(void){
    CW->base=SpiRamReadU8(0,(uint16_t)PO_T3_EXTRA+393);
    CW->hits=CW->misses=0;
    cw_flash_t=0;
}
static void crowd_start_match(void){
    uint8_t record[3];crowd_read(0,(uint16_t)PO_T3_CROWD_NATIVE+32,record,2);
    uint16_t at=(uint16_t)PO_T3_CROWD_NATIVE+word(record);
    for(;;){
        crowd_read(0,at,record,3);at+=3;uint16_t offset=word(record);
        if(offset==65535)break;
        crowd_read(0,at,(uint8_t*)&core+offset,record[2]);at+=record[2];
    }
    /* NES $B5AD: apply each opponent's Round 1 HeartTable ($05A6) starting hearts.
     * Bald Bull 2 (M09) also sets $03CB=9 during his Bank 3 entrance script. */
    uint8_t bcd=core.ram[0x5A6-0x2D0],t=bcd>>4,o=bcd&15;
    core.ram[0x321-0x200]=core.ram[0x323-0x200]=t;
    core.ram[0x322-0x200]=core.ram[0x324-0x200]=o;
    core.mac_hearts=t*10+o;
    if(po_opponent==9)core.ram[0x3CB-0x200]=9;
}
static void crowd_animate(void);
static void crowd_init(void){
    if(cw_flash_t){cw_flash_t=1;cw_cold=0;crowd_animate();}
    for(uint16_t at=0;at<2560;at+=128){
        crowd_read(1,CW_CLEAN+at,po_lines,128);
        crowd_write(1,CW_FRONT+at,po_lines,128);crowd_write(1,CW_BACK+at,po_lines,128);
    }
    memset(po_lines,0,64);
    crowd_write(1,CW_FRONT+2560,po_lines,64);crowd_write(1,CW_BACK+2560,po_lines,64);
    CW->front=CW_CLEAN;CW->pose=CW->profile=CW->pad=255;
    cw_anim_mask[0]=cw_anim_mask[1]=cw_flash_t=cw_cold=cw_step=0;
}
static void crowd_cache_reset(void){
    cw_slot_mask=cw_pending_idx=0;
    triplet_buf_cache_reset();
}
static uint16_t crowd_profile_address(uint8_t profile){
    return (uint16_t)PO_T3_CROWD_NATIVE+512+(uint16_t)poses*32+3840+(uint16_t)profile*CW_PROFILE_BYTES;
}
static void crowd_restore(uint16_t back,uint8_t row,uint8_t left,uint8_t count){
    if(!count)return;
    uint16_t at=(uint16_t)row*80+left;
    crowd_read(1,CW_CLEAN+at,CW_BG,count);crowd_write(1,back+at,CW_BG,count);
}
static __attribute__((noinline)) void crowd_restore_edges(
        uint16_t back,uint8_t row,uint8_t old,uint8_t n,uint8_t left,uint8_t count){
    if(!n)return;
    if(!count){crowd_restore(back,row,old,n);return;}
    uint8_t end=old+n,right=left+count;
    if(old<left)crowd_restore(back,row,old,(end<left?end:left)-old);
    if(end>right){uint8_t s=old>right?old:right;crowd_restore(back,row,s,end-s);}
}
static uint16_t crowd_finish(uint16_t back,uint16_t slot,uint8_t bank){
    crowd_read(bank,slot+8,CW_BG,64);crowd_write(1,back+2560,CW_BG,64);return back;
}
static void crowd_hash(uint8_t profile){
    if(CW->pad==profile)return;
    uint16_t at=crowd_profile_address(profile);
    crowd_read(0,at,po_triplet_dispatch,64);crowd_read(0,at+64,po_triplet_crowd_hash,256);
    CW->pad=profile;
}
static __attribute__((noinline)) uint16_t cw_slot_addr(uint8_t idx){
    return PO_TripletCrowdSlot(idx);
}
static __attribute__((noinline)) void crowd_stamp(uint8_t idx){
    CW_OUT[6]=(uint8_t)po_ticks;crowd_write(0,cw_slot_addr(idx)+6,CW_OUT+6,1);
    CW->base=((uint16_t)(idx+1)<<8)|(uint8_t)CW->base;
}
static __attribute__((noinline)) void crowd_commit_pending(uint8_t idx){
    uint16_t slot=cw_slot_addr(idx),src=CW->front,data=slot+72;
    crowd_write(0,slot+8,cw_bounds,64);
    for(const uint8_t *b=cw_bounds;b<cw_bounds+64;b+=2,src+=80){
        uint8_t count=b[1];
        if(count){
            crowd_read(1,src+b[0],CW_BG,count);
            crowd_write(0,data,CW_BG,count);
            data+=count;
        }
    }
    crowd_write(0,slot+1,&CW->pose,4);
    crowd_write(0,slot+5,&CW->profile,1);
    cw_slot_mask|=(uint8_t)(1U<<idx);
    crowd_stamp(idx);
}
static __attribute__((noinline)) uint16_t crowd_build(
        uint8_t profile,int16_t top,uint8_t ptr_epoch){
    uint16_t back=CW->front==CW_FRONT?CW_BACK:CW_FRONT;
    crowd_read(1,back+2560,cw_bounds,64);
    crowd_hash(profile);
    uint8_t first_row=CW->first-48,last_row=first_row+CW->count;
    uint16_t ptr_base=(uint16_t)(CW->first-top)*3;
    uint16_t cache_src=(uint16_t)PO_T3_POSE_CACHE+ptr_base;
    if(cached_pose!=po_pose)ptr_epoch=triplet_pose();
    uint8_t shift=(uint8_t)CW->base;
    uint16_t clean_base=(uint16_t)PO_T3_CROWD_NATIVE+512+(uint16_t)poses*32;
    for(uint8_t row=0;row<32;++row){
        uint8_t *bound=cw_bounds+row*2,old=bound[0],old_n=bound[1],old_end=old+old_n;
        uint8_t n=0,begin=0;
        int16_t x=0;
        if(row>=first_row && row<last_row){
            uint16_t address;uint8_t flags;
            for(;;){
                uint8_t epoch=po_epoch;
                if(ptr_epoch!=epoch){
                    crowd_read(1,cache_src,po_lines,(uint8_t)(CW->count*3));
                    if(po_epoch!=epoch)continue;
                    ptr_base=0;ptr_epoch=epoch;
                }
                uint8_t *pp=po_lines+ptr_base+(uint8_t)((row-first_row)*3);
                address=word(pp);flags=pp[2];
                if(po_epoch==epoch)break;
            }
            x=(flags&127)+24+po_x;
            uint16_t bn;
            do{bn=PO_CrowdReadDecodeRow(flags>>7,address,shift);}while(bn==0xFFFFU);
            begin=(uint8_t)bn;n=(uint8_t)(bn>>8);
        }
        if(!n){
            crowd_restore_edges(back,row,old,old_n,0,0);bound[0]=bound[1]=0;
            continue;
        }
        x+=(uint8_t)(begin<<1);
        uint8_t left=(uint8_t)PO_RingLayout(x);
        uint16_t right=x+(uint8_t)(n<<1);if(right>240)right=240;
        uint8_t count=(uint8_t)PO_RingLayout(right+2)-left;
        uint8_t u_left=left,u_right=left+count,merged=0;
        if(old_n){
            uint8_t ml=old<u_left?old:u_left;
            uint8_t mr=old_end>u_right?old_end:u_right;
            if(mr-ml<=30){u_left=ml;u_right=mr;merged=1;}
        }
        uint8_t u_count=u_right-u_left;
        uint8_t start=u_left*3,pixel=start&1,even=start-pixel;
        uint8_t n_clean=(uint8_t)(pixel+u_count*3+1)>>1;
        uint8_t bshift=(uint8_t)x-even;
        while(!PO_CrowdReadBlend(clean_base+(uint16_t)row*120+(even>>1),n_clean,CW_SPRITE+begin,n,bshift)){}
        while(!PO_CrowdEncodeWrite(back+(uint16_t)row*80+u_left,CW_BG,u_count,pixel)){}
        if(!merged)crowd_restore_edges(back,row,old,old_n,left,count);
        bound[0]=left;bound[1]=count;
    }
    crowd_write(1,back+2560,cw_bounds,64);
    CW->base=(uint8_t)CW->base;
    return back;
}
static __attribute__((noinline)) uint16_t crowd_present(uint16_t slot,uint8_t bank){
    uint16_t back=CW->front==CW_FRONT?CW_BACK:CW_FRONT,data=slot+72;uint8_t epoch,row=0;
retry:
    epoch=po_epoch;crowd_read(bank,slot+8,po_lines,64);crowd_read(1,back+2560,po_lines+64,64);
    if(epoch!=po_epoch)goto retry;
    for(;row<32;++row){
        uint8_t *p=po_lines+(uint8_t)(row<<1);
        uint8_t left=p[0],count=p[1],old=p[64],n=p[65];
        __asm__ __volatile__("":::"memory");
        if(epoch!=po_epoch)goto retry;
        crowd_restore_edges(back,row,old,n,left,count);
        if(count){
            crowd_read(bank,data,CW_BG,count);data+=count;crowd_write(1,back+(uint16_t)row*80+left,CW_BG,count);
        }
    }
    return crowd_finish(back,slot,bank);
}
#include "TripletCrowdSeeds.inc"
static uint8_t crowd_slot_dyn(int16_t top){
    uint8_t selected=0,oldest=0,empty=0,now=po_ticks,start=CW->base>>8;
    if(start)--start;
    for(uint8_t n=0;n<8;++n){
        uint8_t idx=(start+n)&7;
        if(!(cw_slot_mask&(uint8_t)(1U<<idx))){
            if(!empty){empty=1;selected=idx;}
            continue;
        }
        crowd_read(0,cw_slot_addr(idx),CW_OUT,8);
        if(CW_OUT[1]==po_pose && CW_OUT[2]==(uint8_t)po_x && (int16_t)word(CW_OUT+3)==top)return idx|128;
        uint8_t age=now-CW_OUT[6];
        if(!empty && age>=oldest){oldest=age;selected=idx;}
    }
    return selected;
}
static uint16_t crowd_prepare(uint8_t *pending_profile,uint8_t c_state,int16_t top,uint8_t ptr_epoch){
    uint16_t front=CW_CLEAN;uint8_t profile=CW->profile==255?0:CW->profile;
    cw_cold=0;
    if(c_state==1){
        front=CW->front;
        if(cw_pending_idx){crowd_commit_pending(cw_pending_idx-1);cw_pending_idx=0;cw_cold=1;}
        else if(CW->base>>8)crowd_stamp((CW->base>>8)-1);
    }else{
        cw_pending_idx=0;
        if(c_state){
            cw_cold=1;
            uint16_t slot;uint8_t bank=0,hit,idx=0;
            if(c_state==3){
                slot=word(CW_OUT+16);bank=CW_OUT[18];
                crowd_read(bank,slot,CW_OUT,8);hit=1;
            }else{
                idx=crowd_slot_dyn(top);hit=idx>>7;idx&=7;slot=cw_slot_addr(idx);
            }
            if(hit){
                ++CW->hits;profile=CW_OUT[5];front=crowd_present(slot,bank);
                if(c_state==3)CW->base=(uint8_t)CW->base;else crowd_stamp(idx);
            }else{
                ++CW->misses;crowd_read(0,(uint16_t)PO_T3_CROWD_NATIVE+512+(uint16_t)po_pose*32+((top+128)>>3),CW_OUT,1);
                profile=CW_OUT[0];front=crowd_build(profile,top,ptr_epoch);
                if(po_x==0)cw_pending_idx=idx+1;
            }
        }
    }
    *pending_profile=profile;return front;
}
static void __attribute__((noinline)) crowd_patch_row(
        uint8_t row,uint8_t col,const uint8_t *src,uint8_t n){
    uint16_t off=(uint16_t)row*80+col;
    uint8_t r2=row<<1,*b=CW_BG+16;
    crowd_write(1,CW_CLEAN+off,src,n);
    uint16_t base=CW_FRONT;
    for(uint8_t i=2;i--;base=CW_BACK){
        crowd_read(1,base+2560+r2,b,2);
        if(!b[1] || col>=b[0]+b[1] || (uint8_t)(col+n)<=b[0])
            crowd_write(1,base+off,src,n);
    }
}
static void __attribute__((noinline)) crowd_animate(void){
    if(cw_cold)return;
    uint8_t tk=(uint8_t)po_ticks,cheer=po_audio_crowd;
    uint8_t flash=!cw_flash_t && !(tk&(uint8_t)(cheer?15:63));
    if(!cw_flash_t && !flash && (tk&(uint8_t)(cheer?1:7)))return;
    uint8_t slot=cw_flash_t?cw_flash_slot:(uint8_t)(((cw_step+=5+flash)^(core.ram[0x18]&12))&15);
    uint8_t r0=(slot&12)<<1,col=pgm_read_byte(po_crowd_slots+slot);
    uint8_t *buf=CW_BG;
    if(cw_flash_t){
        uint8_t t=--cw_flash_t;
        if(t==2 || !t){
            buf[0]=69;buf[1]=147;
            for(uint8_t r=0;r<3;++r)
                crowd_patch_row(r0+1+r,col,(t && r==1)?buf:cw_flash_save+(r<<1),2);
        }
        return;
    }
    if(flash){
        uint16_t off=(uint16_t)(r0+1)*80+col;
        for(uint8_t r=0;r<3;++r,off+=80){
            crowd_read(1,CW_CLEAN+off,cw_flash_save+(r<<1),2);
            buf[0]=r==1?171:69;buf[1]=r==1?171:147;
            crowd_patch_row(r0+1+r,col,buf,2);
        }
        cw_flash_slot=slot;cw_flash_t=5;
        return;
    }
    uint16_t off=(uint16_t)r0*80+col;
    for(uint8_t k=0;k<15;k+=3,off+=80)crowd_read(1,CW_CLEAN+off,buf+k,3);
    uint8_t bit=1;for(uint8_t b=slot&7;b--;)bit<<=1;
    uint8_t *mp=cw_anim_mask+(slot>>3),up=!(*mp&bit);*mp^=bit;
    uint8_t idx=up?3:12;
    for(uint8_t r=0;r<5;++r){
        crowd_patch_row(r0+r,col,buf+idx,3);
        idx+=3;if(idx==15)idx=0;
    }
}
static void crowd_publish_profile(uint8_t profile){
    if(profile==CW->profile)return;
    uint16_t address=crowd_profile_address(profile)+320;
    crowd_read(0,address,CW_BG+64,192);crowd_read(0,address+192,CW_BG-192,192);
    crowd_read(0,address+384,po_palette+64,192);
    extern uint8_t po_triplet_mutable;
    uint8_t *mp=po_palette+po_triplet_mutable;
    memcpy((uint8_t*)&po_storage+552,mp,36);
    for(uint8_t i=0;i<6;++i){uint8_t c=((uint8_t*)&po_storage)[588+i];for(uint8_t k=0;k<6;++k)*mp++=c;}
}
