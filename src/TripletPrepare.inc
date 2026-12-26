/* Two-bank fight preparation. Include after TripletCrowd.inc in the game
 * translation unit. The caller initializes cached_pose=255 and the front
 * pointer whenever it loads a different resident fight image. Clear the
 * VSYNC flag before starting the core/HUD/preparation update, so a raster
 * completed during foreground work remains an eligible publication point. */
#include "TripletAssets.h"
#ifndef PO_PROFILE_EARLY_PULSE
#define PO_PROFILE_EARLY_PULSE 231
#endif
extern uint8_t PO_TripletDecode(uint32_t,uint16_t,uint8_t,uint8_t);
extern uint8_t PO_TripletPublish(uint16_t,int16_t,uint8_t,int8_t,uint32_t,uint8_t,uint8_t);
extern volatile uint16_t po_command_front;
extern const uint8_t po_mac_row_0[];

static void triplet_pose(void){
    uint8_t epoch;
    if(cached_pose!=po_pose){
        uint8_t header[4];
        do{
            epoch=po_epoch;
            crowd_read(0,(uint16_t)PO_T3_HEADER+320+(uint16_t)po_pose*4,header,4);
            if(epoch!=po_epoch)continue;
            if(!PO_TripletDecode(descriptor_base+word(header),word(header+2),height,epoch))continue;
            SpiRamWriteFrom(1,(uint16_t)PO_T3_POSE_CACHE,po_lines,(uint16_t)height*3);
            if(epoch==po_epoch){cached_pose=po_pose;return;}
        }while(1);
    }
    do{
        epoch=po_epoch;
        crowd_read(1,(uint16_t)PO_T3_POSE_CACHE,po_lines,(uint16_t)height*3);
    }while(epoch!=po_epoch);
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
    uint16_t back=po_command_front==(uint16_t)PO_T3_COMMAND_FRONT?
        (uint16_t)PO_T3_COMMAND_BACK:(uint16_t)PO_T3_COMMAND_FRONT;
    uint8_t epoch;
    do{
        triplet_pose();epoch=po_epoch;
        __asm__ __volatile__(".global po_prepare_pose_ready\npo_prepare_pose_ready:":::"memory");
    }while(!PO_TripletPublish(back,(int16_t)ybase+po_y+ymin,height,po_x,dummy,0,epoch));
    if(core.round_flow.phase==PO_ROUND_FLOW_PHASE_VICTORY &&
       (core.round_flow.timer || core.round_flow.hold_frames>=(core.round_flow.count==10?70:39)))
        triplet_font(back,136,core.round_flow.count==10?48:0,48);
    if(core.round_flow.phase==PO_ROUND_FLOW_PHASE_MAC_COUNT && core.round_flow.hold_frames==44 &&
       (core.round_flow.count || core.round_flow.timer<=18) && (po_ticks&16))
        triplet_font(back,216,96,8);

    __asm__ __volatile__(".global po_prepare_opponent_done\npo_prepare_opponent_done:":::"memory");
    uint8_t profile;uint16_t crowd_front=crowd_prepare(&profile);
    __asm__ __volatile__(".global po_prepare_crowd_done\npo_prepare_crowd_done:":::"memory");
    uint8_t header[4],mac_height,origin;
    uint16_t address;
    do{epoch=po_epoch;crowd_read(0,(uint16_t)po_mac*4,header,4);}while(epoch!=po_epoch);
    address=word(header);origin=header[2];mac_height=header[3];
    do{
        epoch=po_epoch;
        for(uint8_t channel=0;channel<3;++channel){
            for(uint8_t at=0;at<mac_height;){
                uint8_t n=mac_height-at;if(n>64)n=64;
                crowd_read(0,address+(uint16_t)channel*PO_MAC_PLANE_SIZE+at,CW_BG,n);
                for(uint8_t i=0;i<n;++i)po_lines[(uint16_t)(at+i)*3+channel]=CW_BG[i];
                at+=n;
            }
        }
    }while(epoch!=po_epoch || !PO_TripletPublish(back+512,po_mac_y+origin,mac_height,po_mac_x+16,
        (uint16_t)po_mac_row_0>>1,1|((core.round_flow.phase==PO_ROUND_FLOW_PHASE_MAC_COUNT &&
        core.round_flow.hold_frames==44)?2:0),epoch));

    /* Consume an already completed field. A palette change may also use the
     * early blank interval before the next render. Pulse 231 leaves at
     * least nine full lines (16,380 clocks) before pulse 221 starts scanout.
     * The linked palette copy plus IRQ/caller bounds fit that window; see
     * test_triplet_palette_window.py. The post-render tail (pulse < 30)
     * and vertical sync also have ample time. */
    __asm__ __volatile__(".global po_prepare_mac_done\npo_prepare_mac_done:":::"memory");
    extern volatile uint8_t sync_phase,sync_pulse;
    if(po_enabled){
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
    CW->profile=profile;CW->pose=po_pose;CW->x=po_x;CW->top=(int16_t)ybase+po_y+ymin;
    __asm__ __volatile__(".global po_prepare_published\npo_prepare_published:":::"memory");
}
