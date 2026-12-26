#define PO_COMPACT_HUD 1
#define PO_HUD_ROWS 16
#include <uzebox.h>
#include <spiram.h>
#include <bootlib.h>
#include <string.h>
#include "assets.h"
#include "PlayableStorage.h"
#include "PlayableAudio.h"
#include "PunchOutCore.h"
#include "ring_assets.h"
static PunchOutCore core;
extern uint8_t po_palette[256];
static const uint8_t po_floors[14] PROGMEM={216,216,216,40,40,40,40,160,160,160,160,160,160,186};
volatile uint16_t po_missed;
volatile uint8_t po_page,po_action,po_opp_action,po_phase,po_health,po_opp_health;
/* NES x=8..247: 8 flash + 224 RAM + 8 flash pixels. */
uint8_t po_lines[448],po_enabled,po_blue;extern uint8_t po_commands[152][6];
uint16_t po_sides;

static sdc_struct_t fs;
union { uint8_t sector[512];uint8_t ring_scratch[620]; } po_storage;
#define sector po_storage.sector
volatile uint8_t po_epoch;
volatile uint16_t po_ticks,po_age,po_sd_reads;
volatile uint8_t po_pose,po_mac,po_error,po_opponent,po_loading;
volatile int8_t po_x,po_mac_x,po_mac_y;volatile int16_t po_y;volatile uint8_t po_down;
static uint8_t height,ymin,ybase,yrange,poses,cached_pose;
static int8_t xmin,xmax;
static uint32_t dummy;
static void fail(uint8_t n){po_error=n;po_enabled=0;SetRenderingParameters(16,0);for(;;);}
static uint16_t word(const uint8_t *p){return p[0]|((uint16_t)p[1]<<8);}
static uint32_t dword(const uint8_t *p){return word(p)|((uint32_t)word(p+2)<<16);}
static int8_t triangle(uint16_t t,int8_t lo,int8_t hi){
    uint8_t span=hi-lo,phase;if(!span)return lo;
    phase=t%(span*2);return lo+(phase<=span?phase:span*2-phase);
}
/* Shared SD resource loader: the caller consumes the first-sector header. */
static void resource_open(uint8_t index){
    FS_Select_Root(&fs);uint32_t cluster=FS_Find(&fs,0x5055,0x4e43,0x484f,0x5554,0x555a,0x4500);
    if(!cluster)fail(3);FS_Select_Cluster(&fs,cluster);
    for(uint16_t n=0;n<121;++n)if(FS_Next_Sector(&fs))fail(5);
    if(FS_Read_Sector(&fs))fail(4);++po_sd_reads;
    if(memcmp(sector,"PFB1",4))fail(8);
    uint16_t skip=word(sector+8+(uint16_t)index*4);
    if(skip<122)fail(8);
    for(skip-=121;skip;--skip)if(FS_Next_Sector(&fs))fail(5);
    if(FS_Read_Sector(&fs))fail(4);++po_sd_reads;
}
static void resource_load(uint32_t bytes,uint32_t offset){
    /* All resource sizes/destinations are sector-aligned; headers limit
     * each transfer to 128 KiB. The caller has already read its first sector. */
    uint16_t to=offset,left=(uint16_t)(bytes>>8)>>1;
    uint8_t bank=offset>>16;
    while(left){
        SpiRamWriteFrom(bank,to,sector,512);
        to+=512;if(!to)++bank;
        if(!--left)break;
        if(FS_Next_Sector(&fs))fail(5);
        if(FS_Read_Sector(&fs))fail(4);++po_sd_reads;
    }
}
static uint32_t descriptor_base;
/* The consumed common-asset source becomes the mutable ring framebuffer. */
uint16_t po_ring_base;
uint8_t po_ring_palette;
/* Unused bytes between the two lookup pages also hold the HUD cache.
 * SD/scene use ends before ring_init resets this shared storage. */
#define ring_last ((uint8_t *)&po_storage+594)
#define ring_cursor (ring_last[25])
static void ring_init(uint16_t source,uint16_t destination);
extern void CrowdRead(uint8_t bank,uint16_t address,void *data,uint16_t size);
static void ring_read(uint16_t address,void *data,uint8_t size){
    CrowdRead(1,address,data,size);
}
volatile uint8_t po_pause;
static uint8_t po_buffered;
extern uint16_t PO_RingLayout(uint8_t x);
extern void PO_RingGlyph(uint8_t *pixels,uint16_t glyph,uint8_t shift);
extern void PO_MenuInput(uint8_t *groups,uint8_t held);
static void ring_tile(uint16_t cell,uint8_t tile){
    uint8_t slot=ring_cursor++;
    if(ring_last[slot]==tile)return;
    uint8_t x=(cell%32-1)*8;
    uint16_t layout=PO_RingLayout(x);
    uint8_t column=layout,shift=layout>>8,count=3+(shift==2);
    uint16_t address=po_ring_base+(cell/32)*640+column;
#ifdef PO_COMPACT_HUD
    /* The compact framebuffer starts at original HUD pixel row 20. */
    address-=20*80;
#endif
    uint16_t glyph=po_ring_base+6400+(uint16_t)tile*16;
    for(uint8_t row=0;row<8;++row,address+=80,glyph+=2){
        uint8_t pixels[4],colors[2];ring_read(address,pixels,count);ring_read(glyph,colors,2);
        PO_RingGlyph(pixels,((uint16_t)colors[0]<<8)|colors[1],shift);
        uint8_t epoch;do{epoch=po_epoch;SpiRamWriteFrom(1,address,pixels,count);
#ifdef PO_COMPACT_HUD
            if(po_buffered){
                uint16_t to=address-po_ring_base+1280;
                SpiRamWriteFrom(2,to,pixels,count);SpiRamWriteFrom(2,to+16384,pixels,count);
            }
#endif
        }while(epoch!=po_epoch);
    }
    ring_last[slot]=tile;
}
static void ring_digit(uint16_t cell,uint8_t value){
    /* Hearts/stars precede the blue timer and POINTS panels in the tile map. */
    ring_tile(cell,pgm_read_byte(po_ring_digits+value%10+(cell>=122?10:0)));
}
static void hud(void){
    ring_cursor=0;
    ring_digit(3*32+4,core.mac_stars);
    if(core.mac_hearts<10)ring_tile(3*32+7,pgm_read_byte(po_ring_bars));
    else ring_digit(3*32+7,core.mac_hearts/10);
    ring_digit(3*32+8,core.mac_hearts);
    for(uint8_t i=0;i<6;++i){
        int16_t mac=(core.mac_stamina+1)/2-i*8;
        int16_t opp=(core.opponent_stamina+1)/2-i*8;
        ring_tile(3*32+11+i,pgm_read_byte(po_ring_bars+(mac<0?0:mac>8?8:mac)));
        ring_tile(3*32+18+i,pgm_read_byte(po_ring_bars+(opp<0?0:opp>8?8:opp)));
#if !defined(PO_HUD_ROWS) || PO_HUD_ROWS!=16
        ring_digit(4*32+18+i,core.score_digits[i]);
#endif
    }
    uint8_t seconds=core.clock_sec?60-core.clock_sec:0;
    uint8_t minutes=3-core.clock_min-(core.clock_sec!=0);
    ring_digit(3*32+26,minutes);
    ring_digit(3*32+28,seconds/10);ring_digit(3*32+29,seconds);
#if !defined(PO_HUD_ROWS) || PO_HUD_ROWS!=16
    ring_tile(4*32+29,pgm_read_byte(po_ring_rounds+(core.round>0&&core.round<=3?core.round-1:0)));
#endif
}
static void pause_draw(void){
    ring_cursor=0;
    for(uint8_t i=0;i<12;++i)ring_tile(107+i+(i>=6),i==(po_pause-1)*6?44:32+i);
}
static int8_t clamp(int16_t v,int16_t lo,int16_t hi){return v<lo?lo:v>hi?hi:v;}
/* Fatal-hit frame preserves the last displayed pose. Following frames match
 * the observed ROM $50=$10 fall, including its original vertical positions. */
static const uint8_t po_mac_fall[] PROGMEM={
    0,[1 ... 6]=14,[7 ... 9]=15,[10 ... 13]=16,[14 ... 17]=17,
    [18 ... 25]=10,[26 ... 32]=18,[33 ... 38]=19,[39 ... 43]=20,[44]=11
};
/* $0B:$8319 star punch: exclusive end update, pose. The final
 * stance also covers timer zero while waiting for the other script. */
static const uint8_t po_mac_star[] PROGMEM={
 4,25,12,85,16,86,31,85,32,87,33,88,35,89,38,90,
 44,91,63,92,66,8,68,9,69,93,70,94,78,82
};
volatile uint8_t po_mac_color;
#ifdef PO_MAC_STAR_MISS_BASE
static const int8_t po_mac_star_miss_x[] PROGMEM={
 [0 ... 14]=-2,[15]=-1,[16 ... 17]=0,[18 ... 20]=1,
 [21 ... 24]=2,[25 ... 28]=4,[29 ... 32]=6,[33 ... 37]=8
};
#endif
static void position(void){
    if(core.round_flow.phase==PO_ROUND_FLOW_PHASE_BETWEEN_ROUNDS)return;
    uint8_t next,epoch,previous_mac=po_mac;
    do{epoch=po_epoch;next=SpiRamReadU8(0,32768+64+core.fight_graphics.a1);}while(epoch!=po_epoch);
    if(core.fight_graphics.valid && next<poses)po_pose=next;
    po_x=clamp((int16_t)core.fight_graphics.b0-135, xmin,xmax);
    po_y=(int16_t)core.fight_graphics.b1-182;
    /* Keep ROM motion; prepare clips rows above the drawable ring. */
    uint8_t tired=!core.mac_hearts && core.round_flow.phase==PO_ROUND_FLOW_PHASE_FIGHT;
    po_mac_color=tired?134:0;
    po_mac_x=0;po_mac_y=0;po_mac=tired?(po_ticks%23<8?21:22):0;
    switch(core.mac_action){
    case PO_MAC_DODGE_LEFT:po_mac=5;po_mac_x=-18;break;
    case PO_MAC_DODGE_RIGHT:po_mac=6;po_mac_x=18;break;
    case PO_MAC_DUCK:po_mac=7;break;
    case PO_MAC_BLOCK:po_mac=core.mac_action_timer>18?84:core.mac_action_timer>16?82:core.mac_action_timer>14?82:83;break;
    /* ROM $0B:$8319 lead-ins: body 14/15/16 vs 0/20/21;
     * head 18/23/24/25 vs 18/29/30/31. Timer counts down. */
    case PO_MAC_LEFT_BODY:po_mac=core.mac_action_timer>18?12:core.mac_action_timer>15?23:core.mac_action_timer<3?29:1;break;
    case PO_MAC_RIGHT_BODY:po_mac=core.mac_action_timer>20?0:core.mac_action_timer>14?24:core.mac_action_timer<3?30:2;break;
    case PO_MAC_LEFT_HEAD:po_mac=core.mac_action_timer>19?25:core.mac_action_timer>16?13:core.mac_action_timer>14?26:core.mac_action_timer<3?31:3;break;
    case PO_MAC_RIGHT_HEAD:po_mac=core.mac_action_timer>19?25:core.mac_action_timer>16?27:core.mac_action_timer>14?28:core.mac_action_timer<3?32:4;break;
    case PO_MAC_STAR_PUNCH:
#ifdef PO_MAC_STAR_MISS_BASE
        if(core.mac_vm.punch_connected==2){
            po_mac=PO_MAC_STAR_MISS_BASE+core.mac_action_timer;
            po_mac_x=pgm_read_byte(po_mac_star_miss_x+core.mac_action_timer);
        }else
#endif
        {
            uint8_t age=77-core.mac_action_timer;
            const uint8_t *frame=po_mac_star;
            while(age>=pgm_read_byte(frame))frame+=2;
            po_mac=pgm_read_byte(frame+1);
        }
        break;
    case PO_MAC_HITSTUN:
        if((PO_RamRead8(&core,0x50)&127)==8){
            if(PO_RamRead8(&core,0x50)&128)po_mac=previous_mac;
#ifdef PO_MAC_BLOCK_RETURN
            else po_mac=core.mac_action_timer>4?84:PO_MAC_BLOCK_RETURN;
#else
            else po_mac=core.mac_action_timer>4?84:83;
#endif
        }else po_mac=core.mac_action_timer>12?8:9;
        break;
    case PO_MAC_KNOCKDOWN:{
        uint8_t age=core.round_flow.hold_frames;
        if(age>=252){
            /* Count gesture, referee withdrawal, then the original 4-update
             * walk steps. Mac stays below the ring until the opponent F8. */
            uint8_t t=core.round_flow.timer;
            po_mac=age==252?45-(t==2):age==255?33+(t<6?11:(49-t)/4):67;
        }else po_mac=age?pgm_read_byte(po_mac_fall+age):previous_mac;
        break;
    }
    }
    /* Landed-punch branches of the original $0B scripts. The recovery
     * timer starts at contact, independently of the adjustable windup. */
    if(core.mac_vm.punch_connected &&
       core.mac_action>=PO_MAC_LEFT_BODY && core.mac_action<=PO_MAC_RIGHT_HEAD){
        uint8_t t=core.mac_action_timer,combo=!(PO_RamRead8(&core,0x51)&1);
        if(core.mac_action==PO_MAC_LEFT_BODY)po_mac=t>(combo?5:6)?1:t>2?25:95;
        else if(core.mac_action==PO_MAC_RIGHT_BODY)po_mac=t>(combo?4:8)?2:t>(combo?2:4)?25:45;
        else po_mac=t>(combo?9:10)?(core.mac_action==PO_MAC_LEFT_HEAD?3:4):
            t>6?(core.mac_action==PO_MAC_LEFT_HEAD?26:28):t>4?96:t>2?25:
            core.mac_action==PO_MAC_LEFT_HEAD?95:45;
    }
    if(core.round_flow.phase==PO_ROUND_FLOW_PHASE_OPPONENT_COUNT && core.mac_action==PO_MAC_STAR_PUNCH){
        uint8_t t=core.mac_action_timer;
        po_mac=t==33?91:t>=14?92:t>=11?8:t>=9?9:t==8?93:t==7?94:82;
    }
    if(core.round_flow.phase==PO_ROUND_FLOW_PHASE_OPPONENT_COUNT){
        uint8_t age=core.round_flow.hold_frames;
        po_mac_x=0;
        if(core.mac_action>=PO_MAC_LEFT_BODY && core.mac_action<=PO_MAC_STAR_PUNCH){}
        else if(PO_RamRead8(&core,0x50)==0xC1)po_mac=previous_mac;
        else if(age<193){
            uint8_t retreat=age-PO_RamRead8(&core,0x53);
            po_mac=retreat<7?97:retreat<31?45-(retreat-7)/2:33;
        }
        else if(age<235)po_mac=46+(age-193)/2;
        else po_mac=core.round_flow.timer<16 || !core.round_flow.count?67:68+core.round_flow.count;
        if(age==255)po_mac=33+((182-core.fight_graphics.b1)<24?12-(182-core.fight_graphics.b1)/2:0);
    }
    if(core.round_flow.phase==PO_ROUND_FLOW_PHASE_OPPONENT_COUNT &&
       core.round_flow.referee_vm.last_rule==PO_REFEREE_RULE_OPP_COUNT_OUT && core.round_flow.hold_frames>=193){
        /* Keep ROM pose boundaries explicit for future atlas expansion;
         * intermediate referee gestures currently share resident artwork. */
        uint8_t count=core.round_flow.count,t=core.round_flow.timer;
        if(!count){
            uint16_t age=287-t;
            po_mac=age<233?46+(age-193)/2:age<239?66:age<256?66:age<273?66:
                age==273?67:age<286?67:age==286?68:68;
        }else if(count==10)po_mac=t>=2?78:t==1?67:67;
        else po_mac=t>=15?68+count:t==14?67:t>=2?67:t==1?68:68;
    }
    if(core.round_flow.phase==PO_ROUND_FLOW_PHASE_MAC_COUNT && core.round_flow.hold_frames==44){
        uint8_t count=core.round_flow.count;
        if(count)po_mac=core.round_flow.timer<15?67:68+count;
        else if(core.round_flow.timer<=96){
            uint8_t age=232-core.round_flow.timer;
            po_mac=age<176?46+(age-136)/2:67;
        }
    }
    if(core.round_flow.phase==PO_ROUND_FLOW_PHASE_VICTORY){
        uint16_t age=((uint16_t)core.round_flow.timer<<8)|core.round_flow.hold_frames;
        /* ROM $9F3B (F5 05) resets the loop counter at age 295; the
         * one-update counter reset holds pose 87 before the next loop. */
        if(core.round_flow.count==10)
            po_mac=age<70?((age%16)<6?66:67):age<96?33:age<114?34+(age-96)/2:
                age<118?79:age>=368?81:80+((age>=143)&&((age-143-(age>=295))/8%2==0));
        else
        po_mac=age<6?66:age<23?67:age<39?66:age<70?33:age<88?34+(age-70)/2:age<92?79:age>=342?81:80+((age>=117)&&((age-117)/8%2==0));
    }
    /* ROM windup poses lead into contact; lag compensation skips early fields. */
    po_mac_x=clamp(po_mac_x,PO_MAC_XMIN,PO_MAC_XMAX);
}
extern uint8_t PO_DecodePose(uint8_t height,uint8_t epoch);
extern void PO_PublishOpponent(int16_t top,uint8_t height,int8_t x,uint32_t dummy);
extern void PO_PublishMac(int16_t top,uint8_t height,int8_t x,uint8_t hide);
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

static void prepare(void){
    crowd_prepare();
    uint8_t epoch,header[4];
    do{epoch=po_epoch;SpiRamReadInto(0,32768+320+(uint16_t)po_pose*4,header,4);}while(epoch!=po_epoch);
    uint16_t count=word(header+2);uint32_t address=descriptor_base+word(header);
opp_retry:
    epoch=po_epoch;SpiRamReadInto(address>>16,address,po_lines,count);
    /* Assembly expands only SPI fields; retry scratch after a video IRQ. */
    if(!PO_DecodePose(height,epoch))goto opp_retry;
    PO_PublishOpponent((int16_t)ybase+po_y+ymin,height,po_x,dummy);
    /* Referee speech uses the opponent SPI slot below the fallen boxer;
     * Mac retains his independent drawing slot throughout the celebration. */
    if(core.round_flow.phase==PO_ROUND_FLOW_PHASE_VICTORY && (core.round_flow.timer || core.round_flow.hold_frames>=(core.round_flow.count==10?70:39))){
        uint16_t a=19024+(core.round_flow.count==10?1536:0);
        for(uint8_t y=136;y<184;++y,a+=32){
            po_commands[y-81][0]=a;po_commands[y-81][1]=a>>8;po_commands[y-81][2]=120;
        }
    }
    if(core.round_flow.phase==PO_ROUND_FLOW_PHASE_MAC_COUNT && core.round_flow.hold_frames==44 &&
       (core.round_flow.count || core.round_flow.timer<=18) && (po_ticks&16)){
        uint16_t a=22096;
        for(uint8_t y=216;y<224;++y,a+=32){
            po_commands[y-81][0]=a;po_commands[y-81][1]=a>>8;po_commands[y-81][2]=44;
        }
    }
    do{epoch=po_epoch;SpiRamReadInto(0,(uint16_t)po_mac*4,header,4);}while(epoch!=po_epoch);
    uint16_t ma=word(header);uint8_t origin=header[2],mac_height=header[3];
mac_retry:
    epoch=po_epoch;
    for(uint8_t c=0;c<3;++c)SpiRamReadInto(0,ma+(uint16_t)c*PO_MAC_PLANE_SIZE,po_lines+(uint16_t)c*mac_height,mac_height);
    PO_PublishMac(po_mac_y+origin,mac_height,po_mac_x,
        core.round_flow.phase==PO_ROUND_FLOW_PHASE_MAC_COUNT && core.round_flow.hold_frames==44);
    if(epoch!=po_epoch)goto mac_retry;
    /* The video porch clears shared scratch before scanout begins. */
}

/* Screen resources replace SPI contents only while the fight is paused. */
volatile uint8_t po_scene,po_scene_palette,po_scene_bank;
static uint8_t po_spi_banks,po_fast_ready;
volatile uint16_t po_scene_offset;
volatile uint8_t po_mac_fade[4];
static uint8_t po_scrolling,po_transition_clock;
static uint8_t po_buffer_ready;
static uint32_t scene_base(void){return (uint32_t)po_scene_bank<<16;}
static uint8_t po_resume,po_next,po_losses,po_duration,po_wins,po_kos;
static void load_opponent(void);
__uint24 po_anim;
static uint16_t po_anim_due;uint16_t po_anim_start;
uint8_t po_anim_index,po_anim_ahead;
static void anim_rewind(void){
    /* Training displays in bank 1 while retaining its source in bank 0.
     * Bank-2 ring scenes keep both their source and display in bank 2. */
    po_anim=po_anim_start;((uint8_t*)&po_anim)[2]=po_scene_bank&2;
    po_anim_index=po_anim_ahead=0;
}
extern void scene_read(uint32_t address,void *to,uint16_t n);
#ifdef PO_SHARED_SCENE_READ
void scene_payload(uint16_t source,void *to,uint8_t n) __attribute__((used,externally_visible));
#else
static void scene_payload(uint16_t source,void *to,uint8_t n){
    scene_read(((uint32_t)(po_scene_bank&2)<<16)|source,to,n);
}
#endif
/* The scene stream initializes the paused fight workspace, calls the row
 * compositor, updates palette pages and publishes the completed SPI buffer. */
extern uint8_t TrainingRow(void *state);
static void scene_animate(void);

uint8_t anim_raw(void) __attribute__((used,externally_visible));

/* Byte-aligned LZ tokens. Host packer verifies every byte and in-place write. */
/* sector[0..255]: compressed input; sector[256..511]: scene consumer cache
 * or one-block read-ahead during non-windowed fight/common/ring expansion.
 * po_lines[0..255]: decoder output; po_lines[320..447]: framebuffer patch.
 * The history ring uses SPI bank 1 plus the consumed scene header/palette. Fight output begins at 32768.
 */
/* The 64-byte gap between decoder output and patch staging holds scene-only state. */
typedef struct __attribute__((may_alias)) {
    uint8_t po_flags;
    uint8_t po_flag_count;
    uint8_t po_fight_sectors;
    uint16_t po_remaining;
    uint16_t po_distance;
    uint16_t po_output;
    uint16_t po_window;
    uint16_t po_history;
    uint8_t po_bank;
    uint16_t po_fight;
    uint16_t po_stream_left;
    uint8_t po_ready;
    uint8_t po_inflate_index;
    uint8_t entry_clock[5];
} ResidentState;
_Static_assert(sizeof(ResidentState)==25 && __builtin_offsetof(ResidentState,po_window)==9,"resident scene scratch ABI");
_Static_assert(__builtin_offsetof(ResidentState,po_remaining)==3 &&
    __builtin_offsetof(ResidentState,po_output)==7 && __builtin_offsetof(ResidentState,po_history)==11 &&
    __builtin_offsetof(ResidentState,po_bank)==13 && __builtin_offsetof(ResidentState,po_ready)==18 &&
    __builtin_offsetof(ResidentState,po_inflate_index)==19,"assembly inflater initialization ABI");
#define RESIDENT_STATE ((ResidentState *)(po_lines+256))
#define po_flags (RESIDENT_STATE->po_flags)
#define po_flag_count (RESIDENT_STATE->po_flag_count)
#define po_fight_sectors (RESIDENT_STATE->po_fight_sectors)
#define po_remaining (RESIDENT_STATE->po_remaining)
#define po_distance (RESIDENT_STATE->po_distance)
#define po_output (RESIDENT_STATE->po_output)
#define po_window (RESIDENT_STATE->po_window)
#define po_history (RESIDENT_STATE->po_history)
#define po_bank (RESIDENT_STATE->po_bank)
#define po_fight (RESIDENT_STATE->po_fight)
#define po_stream_left (RESIDENT_STATE->po_stream_left)
#define po_ready (RESIDENT_STATE->po_ready)
#define po_inflate_index (RESIDENT_STATE->po_inflate_index)
/* The last five history pages reuse the header/palette, copied before prefetch.
 * Virtual offsets stay contiguous so match distance and wrap arithmetic agree. */
static uint16_t history_address(uint16_t address,uint8_t *bank){
    uint16_t split=po_history+po_window-1280;
    if(address>=split){*bank=po_scene_bank;address-=split;}
    return address;
}
static void inflate_block(void){
    for(uint16_t i=0;i<256;){
        if(!po_remaining){
            if(!po_flag_count){po_flags=anim_raw();po_flag_count=8;}
            uint8_t match=po_flags&1;po_flags>>=1;--po_flag_count;
            if(!match){po_lines[i++]=anim_raw();continue;}
            uint16_t token=anim_raw();token|=(uint16_t)anim_raw()<<8;
            po_distance=(token&16383)+1;po_remaining=(token>>14)+3;
            if(po_remaining==6)po_remaining+=anim_raw();
        }
        uint16_t n=256-i;if(n>po_remaining)n=po_remaining;
        if(po_distance<=256){
            po_remaining-=n;
#ifdef __AVR__
            /* Source wraps within the 256-byte output/history block, even
             * when po_lines is not page-aligned. Destination stays linear.
             * A zero byte counter means exactly 256 copies, never zero. */
            uint8_t *dst=po_lines+i,*src=po_lines+(uint8_t)(i-po_distance);
            uint8_t count=n,value;
            __asm__ __volatile__(
                ".global po_inflate_copy_begin\npo_inflate_copy_begin:\n\t"
                "0: ld %[v],Z+\n\tst X+,%[v]\n\t"
                "cpi r30,lo8(po_lines)\n\tbrne 1f\n\tdec r31\n\t"
                "1: dec %[n]\n\tbrne 0b\n\t"
                ".global po_inflate_copy_end\npo_inflate_copy_end:"
                : [dst] "+&x"(dst),[src] "+&z"(src),[n] "+&d"(count),[v] "=&r"(value),
                  [block] "+m"(*(uint8_t (*)[256])po_lines)
                : : "cc");
            i+=n;
#else
            do{po_lines[i]=po_lines[(uint8_t)(i-po_distance)];++i;}while(--n);
#endif
        }else{
            uint16_t position=po_output+i,address=position-po_distance;uint8_t bank=po_bank;
            if(po_window){if((uint16_t)(position-po_history)<po_distance)address+=po_window;address=history_address(address,&bank);}
            else if(position<po_distance)--bank;
            uint16_t edge=256-(uint8_t)address;if(n>edge)n=edge;
            uint8_t epoch;do{epoch=po_epoch;SpiRamReadInto(bank,address,po_lines+i,n);}while(epoch!=po_epoch);
            po_remaining-=n;i+=n;
        }
    }
    uint8_t bank=po_bank;uint16_t address=po_window?history_address(po_output,&bank):po_output;
    uint8_t epoch;do{epoch=po_epoch;SpiRamWriteFrom(bank,address,po_lines,256);}while(epoch!=po_epoch);
    po_output+=256;
    if(po_window){if(po_output==(uint16_t)(po_history+po_window))po_output=po_history;}
    else if(!po_output)++po_bank;
}
static void intro_prefetch(void){
    if(po_stream_left && po_ready<(po_window>>8)){inflate_block();--po_stream_left;++po_ready;}
}
static uint8_t inflate_byte(void){
    if(!po_inflate_index){
        if(!po_ready)intro_prefetch();--po_ready;
        uint8_t bank=po_scene_bank+1;uint16_t address=history_address(po_anim_start,&bank);
        scene_read(((uint32_t)bank<<16)+address,sector+256,256);
        po_anim_start+=256;if(po_anim_start==(uint16_t)(po_history+po_window))po_anim_start=po_history;
#ifdef PO_SHARED_SCENE_READ
    /* Rotate buffered streams to finish in the five header-history pages.
     * Once only those pages remain unread, every bank-3 history byte is dead.
     * Build the crowd while the remaining native entrance frames still play. */
        if(CW->pad && !po_stream_left && po_ready<6){crowd_init();CW->pad=0;}
#endif
    }
    return sector[256+po_inflate_index++];
}
#ifdef PO_SHARED_SCENE_READ
void inflate_start(uint16_t source,uint16_t history,uint16_t window) __attribute__((used,externally_visible));
#else
static void inflate_start(uint16_t source,uint16_t history,uint16_t window){
    po_anim_ahead=window?0:2;po_anim=source;if(!window)po_anim+=65536UL;po_ready=0;po_anim_start=history;po_inflate_index=po_anim_index=0;po_flag_count=0;po_remaining=0;po_output=po_history=history;po_bank=window?po_scene_bank+1:0;po_window=window;
    if(window)po_anim+=scene_base();
}
#endif
static void inflate_fight(void){
    inflate_start(po_fight,32768,0);po_anim+=scene_base();
    for(uint16_t n=(uint16_t)po_fight_sectors*2;n;--n)inflate_block();
}
static void ring_restore(void);
/* Rendering is disabled while the old common source is repurposed. */
static void ring_init(uint16_t source,uint16_t destination){
    po_ring_base=destination;
    inflate_start(source+4,destination,0);po_bank=1;
    for(uint8_t n=0;n<PO_RING_BLOCKS;++n)inflate_block();
    ring_restore();
}
extern void CrowdRead(uint8_t bank,uint16_t address,void *data,uint16_t size);
extern void CrowdPaletteBody(void),CrowdPaletteShadow(void),CrowdPaletteFill(void);
extern uint8_t po_ring_lookup[];
static void ring_restore(void){
    uint8_t *palette=po_ring_lookup;
    po_ring_palette=(uint16_t)palette>>8;
    CrowdPaletteBody();
    /* The 324 original palette bytes end every crowd fight resource. The
     * fight image resides at SPI address 32768 and its size is in its header.
     * All crowd fight resources place this tail entirely in bank 1. */
    uint16_t size;scene_read(32772,&size,2);
    uint16_t address=size+32768-324;
    CrowdRead(1,address,palette+64,108);
    CrowdRead(1,address+108,palette-192,108);
    CrowdRead(1,address+216,po_palette+64,108);
    CrowdPaletteShadow();
    po_mac_fade[0]=114;po_mac_fade[1]=183;po_mac_fade[2]=23;po_mac_fade[3]=255;
    if(!po_buffered)memset(ring_last,255,25);
}

/* Both first-round and buffered later-round entrances use the same inflater. */
static uint8_t resident_intro(void){return (uint8_t)(po_scene-82)<14?1:po_buffered;}
static uint8_t anim_byte(void){return resident_intro()?inflate_byte():anim_raw();}
static uint16_t anim_word(void){uint16_t value=anim_byte();return value|((uint16_t)anim_byte()<<8);}
/* Copy a prepacked name strip; no font/palette work during scanout. */
static void title_choice(uint8_t line){
    uint16_t from=19968+(uint16_t)(line?14+po_lag_comp:po_opponent)*640;
    uint16_t to=1280+(uint16_t)(line?168:152)*80;
    for(uint16_t n=0;n<640;n+=128){
        scene_read(from+n,sector,128);
        uint8_t epoch;do{epoch=po_epoch;SpiRamWriteFrom(0,to+n,sector,128);}while(epoch!=po_epoch);
    }
}
/* Six prepacked digits update the current run's W-L/KO record. */
static void scene_record(void){
    SpiRamReadInto(po_scene_bank,0,sector,256);
    uint8_t y=sector[13];if(!y)return;
    uint8_t values[3]={po_wins,po_losses,po_kos};
    for(uint8_t i=0;i<6;++i){
        uint8_t value=values[i/2],digit=(i&1)?value%10:(value/10)%10;
        uint16_t to=1280+(uint16_t)y*80+sector[14]+(i/2)*9+(i&1)*3;
        for(uint8_t row=0;row<8;++row)SpiRamWriteFrom(po_scene_bank,to+(uint16_t)row*80,sector+16+digit*24+row*3,3);
    }
}
/* Result patches contain original-ROM pixels, including sprite overlap. */
static void result_patch(uint8_t slot){
    uint8_t command[5];scene_read(272+(uint16_t)slot*2,command,2);
    uint16_t at=word(command);
    for(;;){
        scene_read(at,command,5);at+=5;uint8_t n=command[2];if(!n)return;
        scene_read(word(command+3),po_lines+320,n);
        SpiRamWriteFrom(0,word(command),po_lines+320,n);
    }
}
static void result_record(uint8_t index){
    result_patch(po_opponent);
    if(index==16 || index==18)return;
    uint8_t seconds=180-core.clock_min*60-core.clock_sec;
    uint8_t sub=PO_RamRead8(&core,0x306)>>4;
    result_patch(14+seconds/60);result_patch(24+seconds%60);
    result_patch(84+(sub<7?sub:6));result_patch(91+core.round);
}
static void scene_wait(uint8_t fields){
    while(fields--){uint16_t v=GetVsyncCounter();while(GetVsyncCounter()==v);PO_AudioService();++po_transition_clock;}
}
static void fade_span(uint8_t *p,uint16_t n,uint8_t limit){
    uint8_t *map=core.ram+496;
#ifdef __AVR__
    /* Use an upper-register pair for the count; SBIW would force a saved Y
     * pair here. Both subtracts together retain the 16-bit zero-count guard.
     * Postincrement skips the explicit pointer step for unchanged colors;
     * the write path steps back before storing, then restores the pointer. */
    uint8_t color;
    __asm__ __volatile__(
        "rjmp 2f\n\t"
        "1: ld %[c],X+\n\tmov r30,%[c]\n\tldi r31,0\n\t"
        "subi r30,lo8(-(%[map]))\n\tsbci r31,hi8(-(%[map]))\n\tld %[c],Z\n\t"
        "cp %[c],%[limit]\n\tbrlo 3f\n\t"
        "subi %[c],16\n\tbrcc 4f\n\tldi %[c],15\n\t"
        "4: mov r30,%[c]\n\tldi r31,0\n\t"
        "subi r30,lo8(-(%[map]+256))\n\tsbci r31,hi8(-(%[map]+256))\n\t"
        "ld %[c],Z\n\tst -X,%[c]\n\t"
        "adiw r26,1\n\t3:\n\t2: subi %A[n],1\n\tsbci %B[n],0\n\tbrcc 1b"
        : [p] "+&x"(p),[n] "+&d"(n),[c] "=&d"(color)
        : [map] "i"(map),[limit] "r"(limit)
        : "r30","r31","cc","memory");
#else
    while(n--){uint8_t c=map[*p];if(c>=limit)*p=map[256+(c>=16?c-16:15)];++p;}
#endif
}
static void fade_swap(void){
    uint8_t *vm=core.ram+496,*cache=sector;uint16_t n=320;
    __asm__ __volatile__(
        "1: ld r18,X\n\tld r19,Z\n\tst X+,r19\n\tst Z+,r18\n\t"
        "sbiw %A[n],1\n\tbrne 1b"
        : "+&x"(vm),"+&z"(cache),[n] "+&w"(n)
        : : "r18","r19","cc","memory");
}
static void fade_out(void){
    if(po_scene)fade_swap();
    /* Combat is stopped: reuse the HUD transfer queue and VM workspace. */
    /* Rebuild the sparse inverse map from the 64 NES colors. */
    uint8_t *map=core.ram+496;
    memset(map,15,256);
    for(uint8_t i=63;i!=255;--i){
        uint8_t color=pgm_read_byte(po_fade_map+i);
        map[color]=i;map[256+i]=color;
    }
    map[0]=15;
    __asm__ __volatile__(".global po_fade_map_ready\npo_fade_map_ready:":::"memory");
    uint8_t limit=64;
    do{
        scene_wait(8-(po_transition_clock&7));limit-=16;
        fade_span(po_palette,po_scene?768:256,limit);
        if(!po_scene){
            uint8_t *p=(uint8_t *)((uint16_t)po_ring_palette<<8);
            fade_span(p+64,192,limit);
            fade_span(p-192,192,limit);
            fade_span((uint8_t*)&po_storage+552,42,limit);
            fade_span((uint8_t*)&po_blue,1,limit);memset(po_lines,po_blue,sizeof(po_lines));fade_span((uint8_t*)&po_mac_color,1,limit);fade_span((uint8_t*)po_mac_fade,4,limit);
        }
    }while(limit);
    scene_wait(16);
    if(po_scene)fade_swap();
}
static void show_scene(uint8_t index){
    uint8_t next_profile=(uint8_t)(po_scene-15)<4 && (uint8_t)(index-39)<14;
    uint8_t result_music=!po_scene && (uint8_t)(index-15)<4;
    uint8_t keep_music=result_music || (uint8_t)(po_scene-27)<12 && index==po_scene+1 && index<=38;
    if(keep_music)PO_AudioPause();else PO_AudioStop();
    SetRenderingParameters(16,0);po_enabled=0;po_loading=1;
    resource_open(index);
    if(po_buffered==2){
        uint16_t skip=word(sector+288);if(!skip)fail(7);
        while(skip--)if(FS_Next_Sector(&fs))fail(5);
        if(FS_Read_Sector(&fs))fail(4);++po_sd_reads;
    }
    if(memcmp(sector,"PSC2",4))fail(6);
    po_buffered=sector[260]=='D';po_buffer_ready=0;
#ifdef PO_SHARED_SCENE_READ
    CW->pad=po_buffered;
#endif
    uint32_t bytes=dword(sector+4);
    if(bytes<19968 || bytes>262144UL || (bytes&511))fail(7);
    uint16_t scene_audio=word(sector+8);po_next=sector[10];po_duration=sector[12];
    if((uint8_t)(index-15)<4)po_duration=sector[464+po_opponent];
    if(scene_audio && (scene_audio<19840 || scene_audio+32>=bytes))fail(7);
    po_anim_start=word(sector+256);
    uint16_t history=word(sector+258);po_fight=word(sector+(po_buffered?264:262));uint16_t window=word(sector+266);po_fight_sectors=sector[268];po_stream_left=word(sector+270);
    po_scene_bank=((uint8_t)(index-53)<43 && index!=81 && po_spi_banks>=4)?2:0;
    anim_rewind();
    po_fast_ready=po_buffered;
    resource_load(bytes,scene_base());
    if((uint8_t)(index-82)<14 && po_scene_bank){
        /* Separate banks preserve the intro while the complete fight is prepared. */
        resource_open(po_opponent);resource_load(dword(sector+4),32768);crowd_load();
        SpiRamReadInto(0,32768,sector,512);
        uint16_t ring=word(sector+40),common=word(sector+44);uint8_t blocks=sector[20];
        inflate_start(common,0,0);while(blocks--)inflate_block();
        ring_init(ring,common);crowd_init();po_fast_ready=1;
        SpiRamReadInto(po_scene_bank,256,sector,256);
        po_anim_start=word(sector);anim_rewind();
        po_fight=word(sector+6);po_fight_sectors=sector[12];po_stream_left=word(sector+14);
    }
    if(index==14){po_losses=po_wins=po_kos=0;title_choice(0);title_choice(1);}
    scene_record();
    if((uint8_t)(index-15)<4)result_record(index);
    /* Three scene palette pages reuse the fight palette and first two command pages. */
    uint16_t palette=(uint16_t)po_palette;
    SpiRamReadInto(po_scene_bank,512,(uint8_t*)palette,768);po_scene_palette=palette>>8;
    po_scene=index;po_scene_offset=1280;po_scrolling=0;
    if(po_buffered){
        memset(ring_last,255,25);
        core.mac_hearts=20;core.clock_min=3;core.clock_sec=0;hud();
    }
    if(resident_intro() || po_buffered)scene_read(scene_base()+272,RESIDENT_STATE->entry_clock,5);
    if(resident_intro()){
        inflate_start(po_anim,history,window);
        if(po_buffered)po_anim_start=po_output=po_fight;
        while(po_stream_left && po_ready<(po_window>>8))intro_prefetch();
    }
    if(po_anim)po_anim_due=anim_word();
    if((uint8_t)(index-15)<4)po_anim_due=(uint16_t)po_duration<<6;
    if(result_music){PO_AudioRelocate(scene_audio);scene_wait(35);}
    else if(keep_music)PO_AudioResume();
    else if(scene_audio){PO_AudioInit(scene_base()+scene_audio);PO_AudioTrack(0);}
    if(next_profile)scene_wait(2);
    po_page=index==14?3:po_next==1?4:2;po_age=0;
    uint16_t v=GetVsyncCounter();while(GetVsyncCounter()==v);
    uint8_t compact=resident_intro() || po_buffered;po_loading=0;po_enabled=1;SetRenderingParameters(compact?32:16,compact?192:(uint8_t)(po_scene-22)<2?1:232);
}

/* Scene successors live in SD headers; only game-state decisions need code. */
static void scene_start(void){
    if((uint8_t)(po_scene-39)<14 || po_next==8){
        if(!po_scrolling){po_scrolling=1;po_age=0;po_anim=0;po_scene_offset=1600;return;}
        fade_out();
    }else if((uint8_t)(po_scene-15)<4)fade_out();
    if(po_next==8){po_buffered=2;show_scene(po_scene);return;}
    uint8_t next=po_next;
    if(next<2){
        uint8_t entry[5];
#ifdef PO_COMPACT_HUD
        /* Every shipping fight-entry resource carries a native clock tail. */
        memcpy(entry,RESIDENT_STATE->entry_clock,4);
#else
        entry[4]=0;
        if(resident_intro() || po_buffered)memcpy(entry,RESIDENT_STATE->entry_clock,5);
#endif
        if(resident_intro() && !po_fast_ready)inflate_fight();
        if(next==1){po_resume=1;core.round_flow.timer=0;}
        load_opponent();po_page=1;core.input_now=PO_INPUT_START;
        if(po_buffered){core.input_pressed=0;PO_Frame(&core,0);}
#ifndef PO_COMPACT_HUD
        if(entry[4]==2)
#endif
        {
            uint8_t *clock=core.ram+0x100;
            clock[2]=entry[0];clock[4]=entry[1]/10;clock[5]=entry[1]%10;
            clock[6]=entry[2];clock[7]=entry[3];
            core.clock_min=entry[0];core.clock_sec=entry[1];core.clock_frame=entry[2];
            __asm__ __volatile__(".global po_round_clock_restored\npo_round_clock_restored:":::"memory");
        }
        if(po_buffered){position();hud();prepare();po_enabled=1;po_buffered=0;
            __asm__ __volatile__(".global po_round_handoff_ready\npo_round_handoff_ready:":::"memory");}
        return;
    }
    if(next==2){
        if(po_opponent==2)next=19;
        else if(po_opponent==6)next=20;
        else if(po_opponent==12)next=21;
        else if(po_opponent==13)next=27;
        else {++po_opponent;next=39+po_opponent;}
    }else if(next==3)next=po_losses>=3?26:39+po_opponent;
    else if(next==4)next=39+po_opponent;
    else if(next==5){++po_opponent;next=39+po_opponent;}
    else if(next==6)next=82+po_opponent;
    /* Title cards have command 7 so their profile successor is not routed back. */
    if(next==7)next=39+po_opponent;
    else if(next==41 || next==45 || next==51)next=110+(po_opponent==2?0:po_opponent==6?1:2);
    show_scene(next);
}

/* Reuse sector as a stream cache and po_lines as a span buffer during scenes. */
static void scene_animate(void){
    if(po_buffered){
        if(po_buffer_ready){
            if(po_age<po_anim_due)return;
            if(po_buffer_ready==2){po_buffer_ready=0;scene_start();return;}
            ((uint8_t*)&po_scene_offset)[1]^=64;
            po_buffer_ready=0;po_anim_due=anim_word();
        }
    }else if(po_age<po_anim_due)return;
    uint8_t *pixels=resident_intro()?po_lines+320:sector+384;
    uint16_t previous=0;
    for(;;){
        uint16_t to;uint8_t n;
        if(resident_intro()){
            n=anim_byte();if(n==255){if(po_buffered){
#ifdef PO_SHARED_SCENE_READ
                /* Crowd presentation was prepared in the safe stream tail. */
#endif
                po_buffer_ready=2;
            }else scene_start();return;}
            if(!n){if(po_buffered){po_buffer_ready=1;return;}po_anim_due=anim_word();
                __asm__ __volatile__(".global po_intro_patch_done\npo_intro_patch_done:":::"memory");
                return;}
            to=previous+anim_word();previous=to+n;
            uint8_t i=0;
            while(i<n){
                pixels[i++]=inflate_byte();
                uint8_t take=-po_inflate_index;if(take>n-i)take=n-i;
                memcpy(pixels+i,sector+256+po_inflate_index,take);
                po_inflate_index+=take;i+=take;
            }
        }else{
        to=anim_word();
        if(to==65531 && !po_buffered){
            core.ram[512+19]=po_epoch-1;
            while(TrainingRow(core.ram+512)!=160)PO_AudioService();
            po_anim-=(uint8_t)-po_anim_index;po_anim_index=0;
            ClearVsyncFlag();WaitVsync(1);continue;
        }
        if(to==65532){po_anim=0;return;}
        if(to==65534){scene_start();return;}
        if(to==65533){anim_rewind();po_age=0;po_anim_due=anim_word();return;}
        if(to==65535){po_anim_due=anim_word();return;}
        n=anim_byte();uint16_t from=anim_word();scene_payload(from,pixels,n);
        }
        if(to&32768)memcpy((uint8_t*)((uint16_t)po_scene_palette<<8)+(to&32767),pixels,n);
        else{if(po_buffered)to+=1280;uint8_t epoch;do{epoch=po_epoch;SpiRamWriteFrom(po_scene_bank,to,pixels,n);}while(epoch!=po_epoch);}
    }
}


static void load_opponent(void){
    uint8_t resident=resident_intro();
    uint32_t a,cluster,bytes;uint16_t skip;
    PO_AudioStop();SetRenderingParameters(16,0);po_enabled=0;po_loading=1;
    /* Resource directory occupies sector 121, after the 60 KiB program area.
     * Keep the distribution filename PUNCHOUT.UZE so the running ROM can find it. */
    po_down=po_resume && core.round_flow.phase==PO_ROUND_FLOW_PHASE_OPPONENT_COUNT;
    if(resident)SpiRamReadInto(0,32768,sector,512);else resource_open(po_opponent);
    if(memcmp(sector,"PFA4",4))fail(6);
    bytes=dword(sector+4);poses=word(sector+10);height=sector[12];ymin=sector[13];
    ybase=sector[14];yrange=sector[15];xmin=sector[16];xmax=sector[17];
    dummy=dword(sector+24);descriptor_base=dword(sector+32);
    if(bytes>131072UL || !bytes || bytes%512 || height>151 || !height || !poses || xmin>=xmax)fail(7);
    CrowdPaletteFill();
    uint16_t ring_source=word(sector+40),mac_source=word(sector+44);uint8_t mac_blocks=sector[20];
    if(!resident){resource_load(bytes,32768);crowd_load();}
    if(!po_fast_ready){inflate_start(mac_source,0,0);while(mac_blocks--)inflate_block();}
    po_blue=pgm_read_byte(po_floors+po_opponent);
    PO_AudioInit(24576);PO_TableReset();if(!po_resume){crowd_start_match();SpiRamReadInto(0,32789,core.ram+0x42,2);}po_resume=0;po_scene=0;
    po_age=0;po_ticks=0;po_missed=0;po_page=1;po_pose=0;po_mac=0;
    po_x=0;po_y=0;po_mac_x=0;po_mac_y=0;po_mac_color=0;
    memset(po_lines,po_blue,sizeof(po_lines));if(po_fast_ready)ring_restore();else ring_init(ring_source,mac_source);
    if(!po_fast_ready)crowd_init();
    crowd_cache_reset();po_fast_ready=0;po_scene_bank=0;if(!po_buffered){hud();prepare();}
    /* With zero rendered lines the video-mode VSYNC flag is not set. */
    if(!po_buffered){uint16_t frame=GetVsyncCounter();while(GetVsyncCounter()==frame);}
    po_loading=0;po_enabled=!po_buffered;SetRenderingParameters(31,192);
}
static uint8_t buttons(uint16_t joy){
    uint8_t r=0;
    if(joy&BTN_A)r|=PO_INPUT_A;if(joy&BTN_B)r|=PO_INPUT_B;
    if(joy&BTN_UP)r|=PO_INPUT_UP;if(joy&BTN_DOWN)r|=PO_INPUT_DOWN;
    if(joy&BTN_LEFT)r|=PO_INPUT_LEFT;if(joy&BTN_RIGHT)r|=PO_INPUT_RIGHT;
    if(joy&BTN_SELECT)r|=PO_INPUT_SELECT;
    if(joy&BTN_START)r|=PO_INPUT_START;return r;
}
#include <avr/interrupt.h>
static void mark_stack(void){
    extern uint8_t __heap_start;uint8_t saved=SREG;cli();
    uint8_t *end=(uint8_t*)(SP-32);for(uint8_t *p=&__heap_start;p<end;++p)*p=0xA5;SREG=saved;
}
int main(void){
    uint16_t old=0,last=0;
    mark_stack();SetUserPostVsyncCallback(PO_AudioVsync);
    fs.bufp=sector;{uint8_t error=FS_Init(&fs);if(error)fail(10+error);}po_spi_banks=SpiRamInitGetSize();if(po_spi_banks<4)fail(2);
    WaitVsync(1);show_scene(81);last=GetVsyncCounter();
    for(;;){
        if((po_page!=1 && !resident_intro() && !po_buffered) || po_pause)WaitVsync(1);PO_AudioService();uint16_t now=GetVsyncCounter(),elapsed=now-last;
        if(po_page==1 && elapsed>1)po_missed+=elapsed-1;last=now;
        uint16_t held=ReadJoypad(0),pressed=held&~old;old=held;
        if(po_scene){
            if(po_scene==14 && (pressed&(BTN_LEFT|BTN_RIGHT|BTN_UP|BTN_DOWN))){
                if(pressed&(BTN_UP|BTN_DOWN))po_lag_comp=(po_lag_comp+(pressed&BTN_UP?1:9))%10;
                else po_opponent=(po_opponent+(pressed&BTN_RIGHT?1:13))%14;
                title_choice((pressed&(BTN_UP|BTN_DOWN))!=0);
                last=GetVsyncCounter();continue;
            }
            if(pressed&BTN_SELECT){
                if(po_scene==14)load_opponent();else show_scene(14);
                last=GetVsyncCounter();continue;
            }
            po_age+=elapsed;po_transition_clock+=elapsed;
            if(po_scrolling){
                po_scene_offset=1280+(uint16_t)(po_age<55?po_age+1:56)*320;
                if(po_age>=120){scene_start();last=GetVsyncCounter();}
                continue;
            }
            if(po_anim){scene_animate();if(!po_scene)last=GetVsyncCounter();if(resident_intro()){intro_prefetch();continue;}if(!po_scene)continue;}
            uint8_t result=(uint8_t)(po_scene-15)<4;
            if(!po_buffered && (((pressed&BTN_START) && (!result || po_age>=((uint16_t)po_duration<<6))) || (!result && po_duration && po_age>=(uint16_t)po_duration*60))){scene_start();last=GetVsyncCounter();}
            continue;
        }
        if(po_pause){
            if(pressed&(BTN_LEFT|BTN_RIGHT|BTN_UP|BTN_DOWN)){po_pause=3-po_pause;pause_draw();}
            if(pressed&(BTN_START|BTN_A|BTN_B|BTN_SELECT)){
                uint8_t title=po_pause==2 && (pressed&(BTN_START|BTN_A));po_pause=0;
                if(title)show_scene(14);
                else{memset(ring_last,255,25);hud();PO_AudioResume();core.input_now=buttons(held);PO_MenuInput(core.ram+0xD2,core.input_now);}
                last=GetVsyncCounter();
            }
            continue;
        }
        if((pressed&BTN_SELECT) && core.round_flow.phase!=PO_ROUND_FLOW_PHASE_BETWEEN_ROUNDS){
            po_pause=1;PO_AudioPause();extern volatile uint8_t po_audio_controls[14];
            memset((void*)po_audio_controls,0,14);pause_draw();last=GetVsyncCounter();continue;
        }
        /* Every fight update must reach the display and receive a fresh pad
         * sample. Never skip windups or openings to catch up after rendering. */
        {
            uint8_t action=core.mac_action,phase=core.round_flow.phase,count=core.round_flow.count;
            PO_SetInput(&core,buttons(held));PO_Frame(&core,0);++po_ticks;
            __asm__ __volatile__(".global po_round_update_complete\npo_round_update_complete:":::"memory");
            if(core.sound_id)PO_AudioEffect(0,core.sound_id==0x48?3:19);
            if(core.mac_action!=action){
                if(core.mac_action==PO_MAC_DODGE_LEFT || core.mac_action==PO_MAC_DODGE_RIGHT)PO_AudioEffect(0,17);
                if(core.mac_action==PO_MAC_STAR_PUNCH)PO_AudioEffect(0,22);
            }
            if(core.round_flow.phase!=phase && (core.round_flow.phase==1 || core.round_flow.phase==2)){PO_AudioEffect(0,2);PO_AudioEffect(1,2);}
            if(core.round_flow.count!=count && (core.round_flow.phase==1 || core.round_flow.phase==2))PO_AudioEffect(0,16);
            for(uint8_t ch=0;ch<2;++ch){PO_AudioEffect(ch,PO_RamRead8(&core,0xF0+ch));PO_RamWrite8(&core,0xF0+ch,0);}
        }
        po_action=core.mac_action;
        po_phase=core.round_flow.phase;po_health=core.mac_stamina;po_opp_health=core.opponent_stamina;
        if(core.round_flow.phase==PO_ROUND_FLOW_PHASE_BETWEEN_ROUNDS && !core.round_flow.timer){
            if(core.round>=3)continue;
            show_scene((core.round==1?53:67)+po_opponent);last=GetVsyncCounter();continue;
        }
        if(core.round_flow.phase==PO_ROUND_FLOW_PHASE_FIGHT_OVER){
            uint8_t result=18;
            if(core.round_flow.winner==PO_ROUND_FLOW_WIN_MAC){
                ++po_wins;if(core.round_flow.last_result!=PO_ROUND_FLOW_RESULT_MAC_DECISION)++po_kos;
                result=core.round_flow.last_result==PO_ROUND_FLOW_RESULT_OPPONENT_TKO && core.round_flow.count!=10?15:
                    core.round_flow.last_result==PO_ROUND_FLOW_RESULT_MAC_DECISION?16:17;
            }else ++po_losses;
            po_transition_clock=(uint8_t)core.fight_frame;po_audio_crowd=0;
            PO_AudioTrack(result==18?4:3);fade_out();
            show_scene(result);last=GetVsyncCounter();continue;
        }
        po_down=core.round_flow.phase==PO_ROUND_FLOW_PHASE_OPPONENT_COUNT;
        uint8_t track=0;
        uint16_t victory_age=((uint16_t)core.round_flow.timer<<8)|core.round_flow.hold_frames;
        po_audio_crowd=(core.round_flow.phase==1 && core.round_flow.hold_frames>=56) || (core.round_flow.phase==5 && victory_age<460);
        if(core.round_flow.phase==PO_ROUND_FLOW_PHASE_VICTORY)track=1;
        else if(core.round_flow.phase==PO_ROUND_FLOW_PHASE_MAC_COUNT)track=2;
        else if(core.round_flow.phase==PO_ROUND_FLOW_PHASE_OPPONENT_COUNT)track=1;
        PO_AudioTrack(track);PO_AudioService();
        position();hud();prepare();
        __asm__ __volatile__(".global po_crowd_frame_done\npo_crowd_frame_done:":::"memory");
    }
}
