/* Fast two-bank fight preparation v2:
 * - Zero-cost front-buffer reuse when neither opponent nor Mac changed.
 * - Hoists crowd_seed lookup before opponent decode so po_lines stays hot into crowd_build.
 * - Skips redundant PO_T3_POSE_CACHE write & read on tall unseeded cold poses.
 * - On-the-fly opponent X shift inside PO_TripletStreamWrite SPI waits.
 */
#include "TripletAssets.h"
#ifndef PO_PROFILE_EARLY_PULSE
#define PO_PROFILE_EARLY_PULSE 231
#endif
extern uint8_t PO_TripletDecode(uint32_t,uint16_t,uint8_t,uint8_t);
extern uint8_t PO_TripletStreamWrite(uint16_t,const uint8_t *,uint8_t,uint8_t,uint8_t,int8_t,uint8_t);
extern uint8_t PO_TripletReadMac(uint16_t,uint8_t,int8_t,uint8_t);
extern volatile uint16_t po_command_front;
extern const uint8_t po_mac_row_0[];

typedef struct {
    uint8_t valid,pose,font_mode;
    int8_t x;
    int16_t top;
} PO_OppBufKey;

typedef struct {
    uint8_t valid,mac,hide;
    int8_t x,y;
} PO_MacBufKey;

static PO_OppBufKey po_opp_buf_key[2] UI_STORAGE;
static PO_MacBufKey po_mac_buf_key[2] UI_STORAGE;

static void triplet_buf_cache_reset(void){
    po_opp_buf_key[0].valid=po_opp_buf_key[1].valid=0;
    po_mac_buf_key[0].valid=po_mac_buf_key[1].valid=0;
}

static __attribute__((noinline)) uint8_t triplet_publish_fast(
        uint16_t back,int16_t top,uint8_t h,int8_t x,uint32_t blank,uint8_t mode,uint8_t epoch){
    uint8_t mac=mode&1,total=mac?152:151,limit=mode&2?109:total;
    po_ring_lookup[0]=blank;po_ring_lookup[1]=blank>>8;
    po_ring_lookup[2]=mac?88:(64|((blank>>9)&128));
    int16_t source=81-top,destination=top-81;
    if(source<0)source=0;
    if(destination<0)destination=0;
    uint8_t n=0;
    if(source<h && destination<limit){
        n=h-source;
        if(n>limit-destination)n=limit-destination;
    }else destination=0;
    if(!PO_TripletStreamWrite(back,po_lines+(uint16_t)source*3,(uint8_t)destination,n,total-(uint8_t)destination-n,mac?0:x,epoch))
        return 0;
    if(!mac){
        int16_t row=80-top;
        uint8_t *p=po_ring_lookup;
        if(row>=0 && row<h){
            const uint8_t *s=po_lines+(uint16_t)row*3;
            p[0]=s[0];p[1]=s[1];p[2]=(s[2]&128)|((s[2]+x)&127);
        }
        if(po_epoch!=epoch)return 0;
        SpiRamWriteFrom(1,back+453,p,3);
    }
    return po_epoch==epoch;
}

static __attribute__((noinline)) uint8_t triplet_pose(void){
    uint8_t epoch;
    if(cached_pose!=po_pose){
        uint8_t header[4];
        do{
            epoch=po_epoch;
            crowd_read(0,(uint16_t)PO_T3_HEADER+320+(uint16_t)po_pose*4,header,4);
            if(epoch!=po_epoch)continue;
            if(!PO_TripletDecode(descriptor_base+word(header),word(header+2),height,epoch))continue;
            SpiRamWriteFrom(1,(uint16_t)PO_T3_POSE_CACHE,po_lines,(uint16_t)height*3);
            if(epoch==po_epoch){cached_pose=po_pose;return epoch;}
        }while(1);
    }
    do{
        epoch=po_epoch;
        crowd_read(1,(uint16_t)PO_T3_POSE_CACHE,po_lines,(uint16_t)height*3);
    }while(epoch!=po_epoch);
    return epoch;
}

static void triplet_font(uint16_t back,uint8_t screen_row,uint8_t first,uint8_t count){
    uint8_t epoch;
    do{
        epoch=po_epoch;
        crowd_read(0,(uint16_t)PO_T3_EXTRA+(uint16_t)first*3,po_lines,(uint16_t)count*3);
        if(epoch!=po_epoch)continue;
        crowd_write(1,back+(uint16_t)(screen_row-81)*3,po_lines,(uint16_t)count*3);
    }while(epoch!=po_epoch);
}

static void prepare(void){
    int16_t opp_top=(int16_t)ybase+po_y+ymin;
    uint8_t font_mode=0,rp=core.round_flow.phase,rh=core.round_flow.hold_frames,rc=core.round_flow.count;
    uint8_t opp_win=rp==PO_ROUND_FLOW_PHASE_VICTORY && core.round_flow.winner==PO_ROUND_FLOW_WIN_OPPONENT;
    if(rp==PO_ROUND_FLOW_PHASE_VICTORY && !opp_win &&
       (core.round_flow.timer || rh>=(rc==10?70:39)))
        font_mode=(rc==10)?2:1;
    uint8_t mac_rise=opp_win?22:0;
    if(rp==PO_ROUND_FLOW_PHASE_MAC_COUNT && rh==44){
        uint8_t gp=core.round_flow.referee_vm.getup_health;
        mac_rise=gp==0x3A?20:(uint8_t)(gp-0x44)<4?(uint8_t)(16-(gp-0x44)*4):22;
        if((core.round_flow.referee_vm.decision_score_hi || core.round_flow.referee_vm.getup_gesture_timer<=4) && (po_ticks&16))
            font_mode|=4;
    }

    uint8_t pose=po_pose;int8_t px=po_x;
    crowd_read(0,(uint16_t)PO_T3_CROWD_NATIVE+64+(uint16_t)pose*2,CW_OUT,2);
    uint8_t pb0=CW_OUT[0],pb1=CW_OUT[1];
    if(po_down){if(pb0<pb1 && opp_top+pb0<48)opp_top=48-pb0;}
    else if(opp_top<0)opp_top=0;

    PO_OppBufKey cur_opp={1,pose,font_mode,px,opp_top};
    PO_MacBufKey cur_mac={1,po_mac,mac_rise,po_mac_x,po_mac_y};

    uint8_t front_slot=(po_command_front==(uint16_t)PO_T3_COMMAND_FRONT)?0:1;
    uint8_t slot=front_slot,opp_hit,mac_hit;
    for(;;){
        opp_hit=!memcmp(&po_opp_buf_key[slot],&cur_opp,sizeof(cur_opp));
        mac_hit=!memcmp(&po_mac_buf_key[slot],&cur_mac,sizeof(cur_mac));
        if((opp_hit && mac_hit) || slot!=front_slot)break;
        slot^=1;
    }
    uint16_t back=slot?(uint16_t)PO_T3_COMMAND_BACK:(uint16_t)PO_T3_COMMAND_FRONT;

    int16_t cfirst=opp_top+pb0,clast=opp_top+pb1;
    uint8_t c_state=0; /* 0=none, 1=same front, 2=miss/dyn, 3=static seed in CW_OUT[16..18] */
    if(cfirst<clast && cfirst<80 && clast>48){
        CW->first=cfirst>48?cfirst:48;
        CW->count=(clast<80?clast:80)-CW->first;
        if(CW->front!=CW_CLEAN && CW->pose==pose && CW->x==px && CW->top==opp_top)
            c_state=1;
        else{
            uint32_t seed=crowd_seed(opp_top);
            if(seed){CW_OUT[16]=seed;CW_OUT[17]=seed>>8;CW_OUT[18]=seed>>16;c_state=3;}
            else c_state=2;
        }
    }

    uint8_t ptr_epoch=po_epoch-1;
    if(!opp_hit){
        PO_OppBufKey *ok=&po_opp_buf_key[slot];
        ok->valid=0;
        uint8_t epoch;
        do{
            epoch=triplet_pose();
        }while(!triplet_publish_fast(back,opp_top,height,px,dummy,0,epoch));
        ptr_epoch=epoch;
        if(font_mode&3){triplet_font(back,136,(font_mode&2)?48:0,48);ptr_epoch=po_epoch-1;}
        if(font_mode&4){triplet_font(back,192,96,8);ptr_epoch=po_epoch-1;}
        *ok=cur_opp;
    }
    __asm__ __volatile__(".global po_prepare_pose_ready\npo_prepare_pose_ready:":::"memory");
    __asm__ __volatile__(".global po_prepare_opponent_done\npo_prepare_opponent_done:":::"memory");
    uint8_t profile;uint16_t crowd_front=crowd_prepare(&profile,c_state,opp_top,ptr_epoch);
    __asm__ __volatile__(".global po_prepare_crowd_done\npo_prepare_crowd_done:":::"memory");

    if(!mac_hit){
        PO_MacBufKey *mk=&po_mac_buf_key[slot];
        mk->valid=0;
        uint8_t header[4],epoch;
        crowd_read(0,(uint16_t)po_mac*4,header,4);
        uint16_t address=word(header);uint8_t origin=header[2],mac_height=header[3];
        uint8_t pub_height=(mac_height==66)?88:mac_height;
        uint8_t mac_hide=(mac_rise==22)?2:0;
        do{
            epoch=po_epoch;
            if(!PO_TripletReadMac(address,mac_height,po_mac_x+16,epoch))continue;
            if(mac_height==66 && mac_rise && !mac_hide){
                uint8_t shift=(uint8_t)(mac_rise*3),keep=(uint8_t)(66-shift);
                for(uint8_t i=keep;i--;)po_lines[198+shift+i]=po_lines[198+i];
                uint16_t blank=(uint16_t)po_mac_row_0>>1;
                uint8_t *dst=po_lines+198;
                for(uint8_t k=mac_rise;k--;dst+=3){dst[0]=blank;dst[1]=blank>>8;dst[2]=88;}
            }
        }while(!triplet_publish_fast(back+512,po_mac_y+origin,pub_height,0,
                   (uint16_t)po_mac_row_0>>1,1|mac_hide,epoch));
        *mk=cur_mac;
    }

    __asm__ __volatile__(".global po_prepare_mac_done\npo_prepare_mac_done:":::"memory");
    extern volatile uint8_t sync_phase,sync_pulse;
    if(po_enabled){
        if(opp_hit || mac_hit)crowd_animate();
        if(profile!=CW->profile){
            uint8_t phase=sync_phase,pulse=sync_pulse;
            if(phase && pulse>=30 && pulse<PO_PROFILE_EARLY_PULSE)ClearVsyncFlag();
        }
        WaitVsync(1);
    }
    __asm__ __volatile__(".global po_prepare_profile_begin\npo_prepare_profile_begin:":::"memory");
    crowd_publish_profile(profile);
    __asm__ __volatile__(".global po_prepare_profile_done\npo_prepare_profile_done:":::"memory");
    uint8_t saved=SREG;__asm__ __volatile__("cli":::"memory");
    CW->front=crowd_front;po_command_front=back;SREG=saved;
    CW->profile=profile;CW->pose=po_pose;CW->x=po_x;CW->top=opp_top;
    __asm__ __volatile__(".global po_prepare_published\npo_prepare_published:":::"memory");
}
