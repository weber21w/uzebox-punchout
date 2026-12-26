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
static uint32_t descriptor_base,audio_base;
/* The consumed common-asset source becomes the mutable ring framebuffer. */
uint32_t po_ring_base;
uint8_t po_ring_palette;
/* Unused bytes between the two lookup pages also hold the HUD cache.
 * SD/scene use ends before ring_init resets this shared storage. */
#define ring_last ((uint8_t *)((uint16_t)po_ring_palette<<8)+PO_RING_COLORS)
#define ring_cursor (ring_last[25])
static void ring_init(uint32_t source,uint32_t destination);
static void ring_read(uint32_t address,void *data,uint8_t size){
    uint8_t epoch;do{epoch=po_epoch;SpiRamReadInto(address>>16,address,data,size);}while(epoch!=po_epoch);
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
    uint32_t address=po_ring_base+(cell/32)*640+column;
#ifdef PO_COMPACT_HUD
    /* The compact framebuffer starts at original HUD pixel row 20. */
    address-=20*80;
#endif
    uint32_t glyph=po_ring_base+6400+(uint16_t)tile*16;
    for(uint8_t row=0;row<8;++row,address+=80,glyph+=2){
        uint8_t pixels[4],colors[2];ring_read(address,pixels,count);ring_read(glyph,colors,2);
        PO_RingGlyph(pixels,((uint16_t)colors[0]<<8)|colors[1],shift);
        uint8_t epoch;do{epoch=po_epoch;SpiRamWriteFrom(address>>16,address,pixels,count);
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
static void prepare(void){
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
