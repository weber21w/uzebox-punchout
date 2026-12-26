#define TMI_FLEX_MAP 1
#define FS_Read_Sector FS_Read_Sector_Fast
#define FS_Next_Sector FS_Next_Sector_Fast
#define UI_STORAGE __attribute__((section(".triplet_ui")))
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
extern volatile uint16_t po_missed;
volatile uint8_t po_page UI_STORAGE;volatile uint8_t po_action,po_opp_action,po_phase,po_health,po_opp_health;
/* NES x=8..247: 8 flash + 224 RAM + 8 flash pixels. */
uint8_t po_lines[448] __attribute__((section(".triplet_lines")));uint8_t po_enabled,po_blue;extern uint8_t po_commands[152][6];
uint16_t po_sides;

#define fs (*(sdc_struct_t *)(po_lines+384))
union { uint8_t sector[512];uint8_t ring_scratch[620]; } po_storage __attribute__((section(".triplet_storage")));
#define sector po_storage.sector
volatile uint8_t po_epoch;
volatile uint16_t po_ticks;volatile uint16_t po_age UI_STORAGE;extern volatile uint16_t po_sd_reads;
volatile uint8_t po_pose,po_mac,po_error,po_opponent;volatile uint8_t po_loading UI_STORAGE;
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
extern volatile uint8_t po_buffered;
static void movie_preserve(uint16_t,uint16_t,uint16_t);
extern void PO_AudioBuffer(void);
static void __attribute__((noinline)) load_begin(void){SetRenderingParameters(16,0);po_enabled=0;po_loading=1;}
static void __attribute__((noinline)) sd_next(void){if(FS_Next_Sector(&fs))fail(5);}
static void __attribute__((noinline)) sd_read(void){if(FS_Read_Sector(&fs))fail(4);++po_sd_reads;}
static void __attribute__((noinline)) sd_skip(uint16_t n){while(n--){sd_next();PO_AudioService();}}
static void resource_open(uint8_t index){
    FS_Select_Root(&fs);uint32_t cluster=FS_Find(&fs,0x5055,0x4e43,0x484f,0x5554,0x555a,0x4500);
    if(!cluster)fail(3);FS_Select_Cluster(&fs,cluster);
    sd_skip(121);sd_read();
    if(dword(sector)!=0x31424650UL)fail(8);
    uint16_t skip=word(sector+8+(uint16_t)index*4);
    if(skip<122)fail(8);
    sd_skip(skip-121);sd_read();
}
static void resource_load(uint32_t bytes,uint32_t offset){
    /* All resource sizes/destinations are sector-aligned; headers limit
     * each transfer to 128 KiB. The caller has already read its first sector. */
    uint16_t to=offset,left=(uint16_t)(bytes>>8)>>1;
    uint8_t bank=offset>>16;
    while(left){
        if(po_buffered==1 && bank==1){movie_preserve(to,0,1280);movie_preserve(to,0xe000,6272);movie_preserve(to,0xfc80,448);}
        SpiRamWriteFrom(bank,to,sector,512);
        PO_AudioService();
        to+=512;if(!to)++bank;
        if(!--left)break;
        sd_next();sd_read();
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
extern void CrowdWrite(uint8_t bank,uint16_t address,const void *data,uint8_t size);
static void ring_read(uint16_t address,void *data,uint8_t size){
    CrowdRead(1,address,data,size);
}
volatile uint8_t po_pause UI_STORAGE;
volatile uint8_t po_buffered UI_STORAGE;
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
        CrowdWrite(1,address,pixels,count);
    }
    ring_last[slot]=tile;
}
static void ring_digit(uint16_t cell,uint8_t value){
    /* Hearts/stars precede the blue timer and POINTS panels in the tile map. */
    ring_tile(cell,value==255?pgm_read_byte(po_ring_bars):pgm_read_byte(po_ring_digits+value%10+(cell>=122?10:0)));
}
static void hud(void){
    ring_cursor=0;
    ring_digit(3*32+4,core.mac_stars);
    ring_digit(3*32+7,core.mac_hearts<10?255:core.mac_hearts/10);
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
    uint8_t cs=core.clock_sec,hide=core.round_flow.phase==PO_ROUND_FLOW_PHASE_BETWEEN_ROUNDS && (core.round_flow.timer&8);
    uint8_t seconds=cs?60-cs:0,minutes=3-core.clock_min-(cs!=0);
    ring_digit(3*32+26,hide?255:minutes);
    ring_digit(3*32+28,hide?255:seconds/10);ring_digit(3*32+29,hide?255:seconds);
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
static uint8_t po_opp_hi_guard;
#ifdef PO_MAC_STAR_MISS_BASE
/* High nibble = pose - 99 (0..8), low nibble = x + 2 (0..10). */
static const uint8_t po_mac_star_miss[38] PROGMEM={
 [0 ... 8]=0x00,[9 ... 12]=0x10,[13]=0x20,[14]=0x30,[15]=0x41,
 [16 ... 17]=0x52,[18 ... 20]=0x63,[21 ... 24]=0x74,[25 ... 28]=0x76,
 [29 ... 32]=0x78,[33 ... 36]=0x7A,[37]=0x8A
};
#endif
/* Authentic NES Bank $0B cmd=5 (left) & cmd=3 (right) lateral dodge curves.
 * Packed byte = (pose_idx << 5) | abs_x (abs_x in 0..23, pose_idx in 0..6).
 * [0..35]=left normal (right shifts -1 for mt>=8, mt=27..28 adjust -2,-1),
 * [36..41]=left early-cancel (right cancel reuses [0..5], [7]=45, [10]=176). */
static const uint8_t po_dodge_pose[14] PROGMEM={0,25,108,5,109,0,21,0,25,82,6,110,111,21};
static const uint8_t po_dodge_tbl[42] PROGMEM={
 64,64,64,37,40,42,44,45,46,46,176,176,176,151,151,151,151,151,151,151,151,151,
 115,115,78,78,41,38,36,35,35,1,1,0,0,0,
 64,64,64,38,44,176
};
static void position(void){
    uint8_t rf_p=core.round_flow.phase;
    if(rf_p==PO_ROUND_FLOW_PHASE_BETWEEN_ROUNDS)return;
    uint8_t next,epoch,previous_mac=po_mac;
    uint8_t a1=core.fight_graphics.a1;
    uint8_t hi=po_opp_hi_guard,b6=core.ram[0xB6]&8,b8=core.ram[0xB8]&8;
    if(b6!=b8)hi=b6;
    else if(a1==8 || a1==128)hi=1;
    else if((a1&253)==0 || a1==10 || a1==130)hi=0;
    po_opp_hi_guard=hi;
    if(hi && (uint8_t)(a1-192)<5)a1|=1;
    for(;;){
        do{epoch=po_epoch;next=SpiRamReadU8(0,32768+64+a1);}while(epoch!=po_epoch);
        if(next<poses || !(a1&1))break;
        a1&=254;
    }
    if(core.fight_graphics.valid && next<poses)po_pose=next;
    po_x=clamp((int16_t)core.fight_graphics.b0-135, xmin,xmax);
    po_y=(int16_t)core.fight_graphics.b1-182;
    /* Keep ROM motion; prepare clips rows above the drawable ring. */
    uint8_t tired=!core.mac_hearts && rf_p==PO_ROUND_FLOW_PHASE_FIGHT;
    po_mac_color=tired?134:0;
    po_mac_x=0;po_mac_y=0;po_mac=tired?(po_ticks%23<8?21:22):0;
    uint8_t ma=core.mac_action,mt=core.mac_action_timer;
    uint8_t rf_h=core.round_flow.hold_frames,rf_t=core.round_flow.timer,rf_c=core.round_flow.count;
    switch(ma){
    case PO_MAC_DODGE_LEFT:
    case PO_MAC_DODGE_RIGHT:{
        uint8_t right=(ma==PO_MAC_DODGE_RIGHT),idx,adj=0;
        if(core.ram[0x53]==(uint8_t)(97-right) && mt<=(uint8_t)(5+2*right)){
            idx=right?(mt==7?10:mt==6?7:mt):(uint8_t)(36+mt);
        }else{
            uint8_t lim=35+right;
            if(mt>lim)mt=lim;
            idx=mt;
            if(right){
                if(idx>=8)--idx;
                if(mt==27 || mt==28)adj=29-mt;
            }
        }
        uint8_t d=pgm_read_byte(po_dodge_tbl+idx)-adj;
        uint8_t pidx=d>>5;
        if(!pidx && tired)pidx=6;
        if(right)pidx+=7;
        po_mac=pgm_read_byte(po_dodge_pose+pidx);
        int8_t dx=(int8_t)(d&31);
        po_mac_x=right?dx:-dx;
        break;
    }
    case PO_MAC_DUCK:po_mac=7;break;
    case PO_MAC_BLOCK:po_mac=mt>18?84:mt>14?82:83;break;
    /* ROM $0B:$8319 lead-ins: body 14/15/16 vs 0/20/21;
     * head 18/23/24/25 vs 18/29/30/31. Timer counts down. */
    case PO_MAC_LEFT_BODY:po_mac=mt>18?12:mt>15?23:mt<3?29:1;break;
    case PO_MAC_RIGHT_BODY:po_mac=mt>20?0:mt>14?24:mt<3?30:2;break;
    case PO_MAC_LEFT_HEAD:po_mac=mt>19?25:mt>16?13:mt>14?26:mt<3?31:3;break;
    case PO_MAC_RIGHT_HEAD:po_mac=mt>19?25:mt>16?27:mt>14?28:mt<3?32:4;break;
    case PO_MAC_STAR_PUNCH:
#ifdef PO_MAC_STAR_MISS_BASE
        if(core.mac_vm.punch_connected==2){
            uint8_t sm=pgm_read_byte(po_mac_star_miss+mt);
            po_mac=99+(sm>>4);
            po_mac_x=(int8_t)(sm&15)-2;
        }else
#endif
        {
            uint8_t age=77-mt;
            const uint8_t *frame=po_mac_star;
            while(age>=pgm_read_byte(frame))frame+=2;
            po_mac=pgm_read_byte(frame+1);
        }
        break;
    case PO_MAC_HITSTUN:
        if((core.ram[0x50]&127)==8){
            if(core.ram[0x50]&128)po_mac=previous_mac;
#ifdef PO_MAC_BLOCK_RETURN
            else po_mac=mt>4?84:PO_MAC_BLOCK_RETURN;
#else
            else po_mac=mt>4?84:83;
#endif
        }else po_mac=mt>12?8:9;
        break;
    case PO_MAC_KNOCKDOWN:
        if(rf_h>=252){
            /* Count gesture, referee withdrawal, then the original 4-update
             * walk steps. Mac stays below the ring until the opponent F8. */
            po_mac=rf_h==252?45-(rf_t==2):rf_h==255?33+(rf_t<6?11:(49-rf_t)/4):67;
        }else po_mac=rf_h?pgm_read_byte(po_mac_fall+rf_h):previous_mac;
        break;
    }
    /* Landed-punch branches of the original $0B scripts. The recovery
     * timer starts at contact, independently of the adjustable windup. */
    if(core.mac_vm.punch_connected &&
       ma>=PO_MAC_LEFT_BODY && ma<=PO_MAC_RIGHT_HEAD){
        uint8_t combo=!(core.ram[0x51]&1);
        if(ma==PO_MAC_LEFT_BODY)po_mac=mt>(combo?5:6)?1:mt>2?25:95;
        else if(ma==PO_MAC_RIGHT_BODY)po_mac=mt>(combo?4:8)?2:mt>(combo?2:4)?25:45;
        else po_mac=mt>(combo?9:10)?(ma==PO_MAC_LEFT_HEAD?3:4):
            mt>6?(ma==PO_MAC_LEFT_HEAD?26:28):mt>4?96:mt>2?25:
            ma==PO_MAC_LEFT_HEAD?95:45;
    }
    if(rf_p==PO_ROUND_FLOW_PHASE_OPPONENT_COUNT){
        if(ma==PO_MAC_STAR_PUNCH){
            po_mac=mt==33?91:mt>=14?92:mt>=11?8:mt>=9?9:mt==8?93:mt==7?94:82;
        }
        po_mac_x=0;
        if(ma>=PO_MAC_LEFT_BODY && ma<=PO_MAC_STAR_PUNCH){}
        else if(core.ram[0x50]==0xC1)po_mac=previous_mac;
        else if(rf_h<193){
            uint8_t retreat=rf_h-core.ram[0x53];
            po_mac=retreat<7?97:retreat<31?45-(retreat-7)/2:33;
        }
        else if(rf_h<235)po_mac=46+(rf_h-193)/2;
        else po_mac=rf_t<16 || !rf_c?67:68+rf_c;
        if(rf_h==255)po_mac=33+((182-core.fight_graphics.b1)<24?12-(182-core.fight_graphics.b1)/2:0);
        if(core.round_flow.referee_vm.last_rule==PO_REFEREE_RULE_OPP_COUNT_OUT && rf_h>=193){
            if(!rf_c){
                uint16_t age=287-rf_t;
                po_mac=age<233?46+(age-193)/2:age<273?66:age<286?67:68;
            }else if(rf_c==10)po_mac=rf_t>=2?78:67;
            else po_mac=rf_t>=15?68+rf_c:rf_t>=2?67:68;
        }
    }
    if(rf_p==PO_ROUND_FLOW_PHASE_MAC_COUNT && rf_h==44){
        if(rf_c)po_mac=rf_t<15?67:68+rf_c;
        else if(rf_t<=96){
            uint8_t age=232-rf_t;
            po_mac=age<176?46+(age-136)/2:67;
        }
    }
    if(rf_p==PO_ROUND_FLOW_PHASE_VICTORY){
        uint16_t age=((uint16_t)rf_t<<8)|rf_h;
        /* ROM $9F3B (F5 05) resets the loop counter at age 295; the
         * one-update counter reset holds pose 87 before the next loop. */
        if(rf_c==10)
            po_mac=age<70?((age%16)<6?66:67):age<96?33:age<114?34+(age-96)/2:
                age<118?79:age>=368?81:80+((age>=143)&&((age-143-(age>=295))/8%2==0));
        else
        po_mac=age<6?66:age<23?67:age<39?66:age<70?33:age<88?34+(age-70)/2:age<92?79:age>=342?81:80+((age>=117)&&((age-117)/8%2==0));
    }
    /* ROM windup poses lead into contact; lag compensation skips early fields.
     * Authentic NES dodge glide reaches +/-23 px (verified inside po_lines[0..223]). */
    po_mac_x=clamp(po_mac_x,-23,23);
}
extern uint8_t PO_DecodePose(uint8_t height,uint8_t epoch);
extern void PO_PublishOpponent(int16_t top,uint8_t height,int8_t x,uint32_t dummy);
extern void PO_PublishMac(int16_t top,uint8_t height,int8_t x,uint8_t hide);
#include "TripletCrowd.inc"
#include "TripletPrepare60.inc"
/* Screen resources replace SPI contents only while the fight is paused. */
volatile uint8_t po_scene,po_scene_palette,po_scene_bank;
static uint8_t po_spi_banks UI_STORAGE;
volatile uint16_t po_scene_offset;
volatile uint8_t po_mac_fade[4];
static uint8_t po_scrolling UI_STORAGE,po_transition_clock UI_STORAGE;
static uint8_t po_buffer_ready UI_STORAGE;
static uint32_t scene_base(void){return (uint32_t)po_scene_bank<<16;}
static uint8_t po_resume UI_STORAGE,po_next UI_STORAGE,po_losses UI_STORAGE,po_duration UI_STORAGE,po_wins UI_STORAGE,po_kos UI_STORAGE,po_rematch UI_STORAGE;
/* NES $A10D demotion table: bits 0..3=demote target (14=Game Over), bit 6=champion, bit 7=circuit floor. */
static const uint8_t po_demote[14] PROGMEM={0x80,0x00,0x41,0x83,0x03,0x04,0x45,0x87,0x07,0x08,0x09,0x0A,0x4A,0x4E};
static void load_opponent(void);
__uint24 po_anim UI_STORAGE;
static uint16_t po_anim_due UI_STORAGE;uint16_t po_anim_start UI_STORAGE;
uint8_t po_anim_index UI_STORAGE,po_anim_ahead UI_STORAGE;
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
static uint8_t scene_animate(uint16_t last);

uint8_t anim_raw(void) __attribute__((used,externally_visible));

static uint8_t resident_intro(void){return po_buffered==3;}
static uint8_t anim_byte(void){return anim_raw();}
static uint16_t anim_word(void){uint16_t v=anim_byte();return v|((uint16_t)anim_byte()<<8);}
/* Copy a prepacked name strip; no font/palette work during scanout. */
static void title_choice(uint8_t line){
    uint16_t from=19968+(uint16_t)(line?14+po_lag_comp:po_opponent)*640;
    uint16_t to=1280+(uint16_t)(line?168:152)*80;
    for(uint16_t n=0;n<640;n+=128){
        scene_read(from+n,sector,128);
        CrowdWrite(0,to+n,sector,128);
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
    uint8_t sub=core.ram[0x306-0x200]>>4;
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
    fade_swap();
    /* Preserve core.ram[496..815] across both scene and end-of-round fades. */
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
        fade_span(po_palette,768,limit);
        if(!po_scene){
            uint8_t *p=(uint8_t *)((uint16_t)po_ring_palette<<8);
            fade_span(p+64,192,limit);
            fade_span(p-192,192,limit);
            fade_span((uint8_t*)&po_storage+552,42,limit);
            fade_span((uint8_t*)&po_blue,1,limit);memset(po_lines,po_blue,sizeof(po_lines));fade_span((uint8_t*)&po_mac_color,1,limit);fade_span((uint8_t*)po_mac_fade,4,limit);
        }
    }while(limit);
    scene_wait(16);
    fade_swap();
}
#define tmi_error po_error
static void movie_load(uint8_t) __attribute__((noinline));
static void movie_step(void) __attribute__((noinline));
static void movie_fs_init(void);
extern volatile uint8_t sync_phase,sync_pulse;
static uint16_t tm_maps UI_STORAGE,tm_fifo UI_STORAGE,tm_left UI_STORAGE,tm_head UI_STORAGE,tm_have UI_STORAGE,tm_size UI_STORAGE,tm_due UI_STORAGE,tm_start UI_STORAGE,tm_cache_left UI_STORAGE;
static uint8_t tm_cache_at UI_STORAGE,tm_maps_bank UI_STORAGE,tm_fifo_bank UI_STORAGE,tm_state UI_STORAGE,tm_front UI_STORAGE,tm_next_ready UI_STORAGE,tm_batch UI_STORAGE;
volatile uint8_t po_movie_late UI_STORAGE;
#define tm_fail fail
#define tm_read CrowdRead
extern void tm_write(uint8_t,uint16_t,const void *,uint16_t) __asm__("MovieWriteEpoch");
static void tm_cache(uint16_t n){
    if(tm_cache_left<n){
        uint16_t take=tm_have<256?tm_have:256,first=tm_size-tm_head;if(first>take)first=take;
        tm_read(tm_fifo_bank,tm_fifo+tm_head,sector,first);
        if(first<take)tm_read(tm_fifo_bank,tm_fifo,sector+first,take-first);
        tm_cache_at=0;tm_cache_left=take;
    }
}
static void tm_peek(void *out,uint16_t n){tm_cache(n);memcpy(out,sector+tm_cache_at,n);}
static void tm_consume(uint8_t n){
    tm_head=(tm_head+n)&(tm_size-1);tm_have-=n;tm_cache_at+=n;tm_cache_left-=n;
}
static void tm_map(void){
#ifdef TMI_SINGLE_MAP
    tm_read(tm_maps_bank,tm_maps,po_lines,384);
#elif defined(TMI_FLEX_MAP)
    tm_read(tm_maps_bank,tm_maps+(uint16_t)(tm_front&1)*384,po_lines,384);
#else
    tm_read(tm_maps_bank,tm_maps+(uint16_t)tm_front*384,po_lines,384);
#endif
    uint16_t pointer=word(po_lines);po_scene_bank=pointer>>15;po_scene_offset=pointer<<1;
}
static uint8_t tm_sd_window(void){
    uint8_t phase=sync_phase,pulse=sync_pulse;
    return !phase || pulse<=30 || pulse>=251;
}
static void tm_prefetch(void){
    if(!tm_left || tm_size-tm_have<512 || !tm_sd_window())return;
    if(tm_state>=2 && (int16_t)(tm_due-(GetVsyncCounter()-tm_start))<=0)return;
    /* Finish the hidden frame first when its bytes are already resident.
     * Eagerly topping up a nearly full FIFO steals its decode deadline. */
    if(tm_state<2 && tm_have>=512)return;
    /* The whole 192-row raster is an IRQ. Read SD only in its trailing
     * blank interval, with the card deselected before the next raster. */
    uint8_t epoch=po_epoch;
    __asm__ __volatile__(".global tmi_sd_begin\ntmi_sd_begin:":::"memory");
    if(!tm_next_ready){
        /* Ordinary sector increments are cheap. Cluster rollover performs
         * a bootloader FAT read, so reserve the longer trailing interval. */
        if((uint8_t)(fs.csec+1)==fs.csize){
            if(sync_phase!=1 || sync_pulse<20 || sync_pulse>30)return;
            tm_cache_left=0;
        }
        if(FS_Next_Sector(&fs))tm_fail(5);tm_next_ready=1;
        if(epoch!=po_epoch)tm_fail(43);
    }
    /* FAT rollover may itself read a sector. Give payload I/O a fresh
     * interval when that operation consumed most of this one. */
    if(!tm_sd_window()){return;}
    __asm__ __volatile__(".global tmi_sd_payload_begin\ntmi_sd_payload_begin:":::"memory");
    tm_cache_left=0;if(FS_Read_Sector(&fs))tm_fail(4);
    if(epoch!=po_epoch)tm_fail(40);
    uint16_t tail=(tm_head+tm_have)&(tm_size-1);
    tm_cache_left=0;tm_write(tm_fifo_bank,tm_fifo+tail,sector,512);
    if(epoch!=po_epoch)tm_fail(41);
    tm_have+=512;--tm_left;tm_next_ready=0;
    __asm__ __volatile__(".global tmi_sd_done\ntmi_sd_done:":::"memory");
}
#include "TripletMovieDecode.inc"
static void show_scene(uint8_t index){
    uint8_t ps=po_scene,is_res=(uint8_t)(index-15)<4;
    uint8_t next_profile=(uint8_t)(ps-15)<4 && (uint8_t)(index-39)<14;
    uint8_t result_music=!ps && is_res;
    uint8_t keep_music=result_music || ((uint8_t)(ps-27)<12 && index==ps+1 && index<=38);
    load_begin();
    if((uint8_t)(index-82)<14 || po_buffered==2){movie_load(index);return;}
    if(keep_music)PO_AudioBuffer();else PO_AudioStop();
    movie_fs_init();PO_AudioService();resource_open(index);
    if(dword(sector)!=0x32435350UL)fail(6);
    po_buffered=0;
#ifdef PO_SHARED_SCENE_READ
    CW->pad=po_buffered;
#endif
    uint32_t bytes=dword(sector+4);if(sector[10]==8 && word(sector+288))bytes=(uint32_t)word(sector+288)*512;
    if(bytes<19968 || bytes>262144UL || (bytes&511))fail(7);
    uint16_t scene_audio=word(sector+8);po_next=sector[10];po_duration=is_res?sector[464+po_opponent]:sector[12];
    if(scene_audio && (scene_audio<19840 || scene_audio+32>=bytes))fail(7);
    po_anim_start=word(sector+256);
    po_scene_bank=0;anim_rewind();
    resource_load(bytes,scene_base());
    if(index==14){po_losses=po_wins=po_kos=po_rematch=0;title_choice(0);title_choice(1);}
    scene_record();
    if(is_res)result_record(index);
    /* Detach SRAM music buffer before reloading scene palette into po_palette. */
    if(result_music)PO_AudioRelocate(scene_audio);
    else if(keep_music)PO_AudioResume();
    else if(scene_audio){PO_AudioInit(scene_audio);PO_AudioTrack(0);}
    PO_AudioService();
    /* Three scene palette pages reuse the fight palette and first two command pages. */
    uint16_t palette=(uint16_t)po_palette;
    SpiRamReadInto(po_scene_bank,512,(uint8_t*)palette,768);po_scene_palette=palette>>8;
    po_scene=index;po_scene_offset=1280;po_scrolling=0;
    if(po_anim)po_anim_due=anim_word();
    if(is_res)po_anim_due=(uint16_t)po_duration<<6;
    if(next_profile)scene_wait(2);
    po_page=index==14?3:po_next==1?4:2;po_age=0;
    scene_wait(1);
    po_loading=0;po_enabled=1;SetRenderingParameters(16,(uint8_t)(index-22)<2?1:232);
    __asm__ __volatile__(".global po_ui_scene_loaded\npo_ui_scene_loaded:":::"memory");
}

/* Scene successors live in SD headers; only game-state decisions need code. */
static void scene_start(void){
    uint8_t ps=po_scene;
    if((uint8_t)(ps-39)<14 || po_next==8){
        if(!po_scrolling){po_scrolling=1;po_age=0;po_anim=0;po_scene_offset=1600;return;}
        fade_out();
    }else if((uint8_t)(ps-15)<12 || (uint8_t)(ps-110)<3)fade_out();
    if(po_next==8){po_buffered=2;show_scene(ps);return;}
    uint8_t next=po_next,rematch=po_rematch;
    po_rematch=0;
    if(next<2){load_opponent();return;}
    if(next==2){
        if(po_opponent==2)next=19;
        else if(po_opponent==6)next=20;
        else if(po_opponent==12)next=21;
        else if(po_opponent==13)next=27;
        else {++po_opponent;next=39+po_opponent;}
    }else if(next==3){
        uint8_t d=pgm_read_byte(po_demote+po_opponent);
        if((d&15)==14 || po_losses>=3)next=26;
        else{
            if((d&0x40) || (rematch && !(d&0x80)))po_opponent=d&15;
            else po_rematch=1;
            next=39+po_opponent;
        }
    }
    else if(next==4)next=39+po_opponent;
    else if(next==5){++po_opponent;next=39+po_opponent;}
    else if(next==6)next=82+po_opponent;
    /* Title cards have command 7 so their profile successor is not routed back. */
    if(next==7)next=39+po_opponent;
    else if(next==41 || next==45 || next==51)next=110+(po_opponent==2?0:po_opponent==6?1:2);
    show_scene(next);
}

/* Reuse sector as a stream cache and po_lines as a span buffer during scenes. */
static uint8_t scene_animate(uint16_t last){
    if(po_age<po_anim_due)return 0;
    uint8_t *pixels=sector+384,tr=0;
    for(;;){
        uint16_t to=anim_word();
        if(to==65530 || to==65531){
            uint8_t end=core.ram[512+16],r;
            while((r=TrainingRow(core.ram+512))!=end)if(!(r&7))PO_AudioService();
            po_anim-=(uint8_t)-po_anim_index;po_anim_index=0;
            if(to==65531){
                do{ClearVsyncFlag();WaitVsync(1);PO_AudioService();}
                while((uint16_t)(GetVsyncCounter()-last)<4);
                tr=1;
            }
            continue;
        }
        if(to==65532){po_anim=0;return tr;}
        if(to==65534){scene_start();return 0;}
        if(to==65533){anim_rewind();po_age=0;po_anim_due=anim_word();return 0;}
        if(to==65535){po_anim_due=anim_word();return tr;}
        uint8_t n=anim_byte();uint16_t from=anim_word();scene_payload(from,pixels,n);
        if(to&32768)memcpy(po_palette+(to&32767),pixels,n);
        else CrowdWrite(po_scene_bank,to,pixels,n);
    }
}

#include "TripletMovieFightLoad.inc"
#include "TripletMovieUi.inc"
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
    uint16_t old=0,last=0;uint8_t skip=0,sel_hold=0;
 extern uint8_t __triplet_ui_start,__triplet_ui_end;
 memset(&__triplet_ui_start,0,(uint16_t)&__triplet_ui_end-(uint16_t)&__triplet_ui_start);
    mark_stack();SetUserPostVsyncCallback(PO_AudioVsync);
    PORTD|=_BV(PD6);po_spi_banks=SpiRamInitGetSize();if(po_spi_banks<2)fail(2);
    __asm__ __volatile__(".global po_ui_started\npo_ui_started:":::"memory");
    WaitVsync(1);show_scene(81);last=GetVsyncCounter();
    for(;;){
        if(!skip && ((po_page!=1 && !po_buffered) || po_pause))WaitVsync(1);
        skip=0;
        if(po_page==1)ClearVsyncFlag();PO_AudioService();uint16_t now=GetVsyncCounter(),elapsed=now-last;
        
        if(po_page==1 && elapsed>1)po_missed+=elapsed-1;last=now;
#if CONTROLLERS_VSYNC_READ == 0
        ReadControllers();
#endif
        uint16_t held=ReadJoypad(0),pressed=held&~old;old=held;
        if(held&BTN_SELECT){if(sel_hold<3)++sel_hold;}else sel_hold=0;
        uint8_t ps=po_scene;
        if(ps){
            if(ps==14 && (pressed&(BTN_LEFT|BTN_RIGHT|BTN_UP|BTN_DOWN))){
                if(pressed&(BTN_UP|BTN_DOWN))po_lag_comp=(po_lag_comp+(pressed&BTN_UP?1:4))%5;
                else po_opponent=(po_opponent+(pressed&BTN_RIGHT?1:13))%14;
                title_choice((pressed&(BTN_UP|BTN_DOWN))!=0);
                goto sync_last;
            }
            uint8_t corner=(uint8_t)(ps-53)<28;
            if(pressed&BTN_SELECT){
                if(ps==14)load_opponent();
                else if(corner){
                    if(!core.ram[0x3D8-0x200])core.ram[0x3D8-0x200]=0x81;
                }else show_scene(14);
                goto sync_last;
            }
            po_age+=elapsed;
            if(corner && core.ram[0x3D8-0x200]==0x81)po_age+=elapsed<<1;
            po_transition_clock+=elapsed;
            if(po_scrolling){
                po_scene_offset=1280+(uint16_t)(po_age<55?po_age+1:56)*320;
                if(po_age>=120){scene_start();goto sync_last;}
                continue;
            }
            if(po_anim){skip=scene_animate(last);if(!po_scene)goto sync_last;}
            uint8_t result=(uint8_t)(ps-15)<4;
            if(!po_buffered && (((pressed&BTN_START) && (!result || po_age>=((uint16_t)po_duration<<6))) || (!result && po_duration && po_age>=(uint16_t)po_duration*60))){scene_start();goto sync_last;}
            continue;
        }
        if(po_pause){
            if(pressed&(BTN_LEFT|BTN_RIGHT|BTN_UP|BTN_DOWN)){po_pause=3-po_pause;pause_draw();}
            if(pressed&(BTN_START|BTN_A|BTN_B|BTN_SELECT)){
                uint8_t title=po_pause==2 && (pressed&(BTN_START|BTN_A));po_pause=0;
                if(title)show_scene(14);
                else{memset(ring_last,255,25);hud();PO_AudioResume();core.input_now=buttons(held);PO_MenuInput(core.ram+0xD2,core.input_now);}
                goto sync_last;
            }
            continue;
        }
        if(sel_hold==3 && core.round_flow.phase!=PO_ROUND_FLOW_PHASE_BETWEEN_ROUNDS){
            sel_hold=4;po_pause=1;PO_AudioPause();extern volatile uint8_t po_audio_controls[14];
            memset((void*)po_audio_controls,0,14);pause_draw();goto sync_last;
        }
        /* Every fight update must reach the display and receive a fresh pad
         * sample. Never skip windups or openings to catch up after rendering. */
        uint8_t rp;
        {
            uint8_t action=core.mac_action,phase=core.round_flow.phase,count=core.round_flow.count;
            PO_SetInput(&core,buttons(held));PO_Frame(&core,0);++po_ticks;
            __asm__ __volatile__(".global po_round_update_complete\npo_round_update_complete:":::"memory");
            rp=core.round_flow.phase;
            uint8_t ma=core.mac_action;
            if(core.sound_id)PO_AudioEffect(0,core.sound_id==0x48?3:19);
            if(ma!=action){
                if(ma==PO_MAC_DODGE_LEFT || ma==PO_MAC_DODGE_RIGHT)PO_AudioEffect(0,17);
                if(ma==PO_MAC_STAR_PUNCH)PO_AudioEffect(0,22);
            }
            if(rp==1 || rp==2){
                if(rp!=phase){PO_AudioEffect(0,2);PO_AudioEffect(1,2);}
                if(core.round_flow.count!=count)PO_AudioEffect(0,16);
            }
            for(uint8_t ch=0;ch<2;++ch){PO_AudioEffect(ch,core.ram[0xF0+ch]);core.ram[0xF0+ch]=0;}
            po_action=ma;
        }
        po_phase=rp;po_health=core.mac_stamina;po_opp_health=core.opponent_stamina;
        if(rp==PO_ROUND_FLOW_PHASE_BETWEEN_ROUNDS && !core.round_flow.timer){
            if(core.round>=3)continue;
            fade_out();show_scene((core.round==1?53:67)+po_opponent);goto sync_last;
        }
        if(rp==PO_ROUND_FLOW_PHASE_FIGHT_OVER){
            uint8_t result=18;
            if(core.round_flow.winner==PO_ROUND_FLOW_WIN_MAC){
                ++po_wins;if(core.round_flow.last_result!=PO_ROUND_FLOW_RESULT_MAC_DECISION)++po_kos;
                result=core.round_flow.last_result==PO_ROUND_FLOW_RESULT_OPPONENT_TKO && core.round_flow.count!=10?15:
                    core.round_flow.last_result==PO_ROUND_FLOW_RESULT_MAC_DECISION?16:17;
            }else ++po_losses;
            po_transition_clock=(uint8_t)core.fight_frame;po_audio_crowd=0;
            PO_AudioTrack(result==18?4:3);fade_out();
            show_scene(result);
        sync_last:
            skip=0;if(held&BTN_SELECT)sel_hold=4;last=GetVsyncCounter();continue;
        }
        po_down=rp==PO_ROUND_FLOW_PHASE_OPPONENT_COUNT;
        uint8_t track=0;
        uint16_t victory_age=((uint16_t)core.round_flow.timer<<8)|core.round_flow.hold_frames;
        po_audio_crowd=(rp==1 && core.round_flow.hold_frames>=56) || (rp==5 && victory_age<460);
        if(rp==PO_ROUND_FLOW_PHASE_VICTORY || rp==PO_ROUND_FLOW_PHASE_OPPONENT_COUNT)track=1;
        else if(rp==PO_ROUND_FLOW_PHASE_MAC_COUNT)track=2;
        PO_AudioTrack(track);PO_AudioService();
        position();hud();prepare();
        __asm__ __volatile__(".global po_crowd_frame_done\npo_crowd_frame_done:":::"memory");
    }
}
