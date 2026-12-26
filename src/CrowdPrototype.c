/* Isolated crowd-compositor experiment; not the playable game. */
#include <uzebox.h>
#include <spiram.h>
#include <avr/interrupt.h>
#include <avr/pgmspace.h>
#include <string.h>
#include "prototype_assets.h"
#define CLEAN 0x2600
#define INV 0x8000
#define PALETTE 0x9000
#define SPRITES 0x9400
#define CACHE 0xa000
extern uint8_t prototype_palette[];
extern const uint8_t prototype_data[] PROGMEM;
volatile uint8_t po_enabled,po_epoch,po_scene_bank,po_scene_palette;
volatile uint16_t po_scene_offset;
volatile uint8_t crowd_error,crowd_pose,crowd_x,crowd_auto=1,crowd_build_fields;
volatile uint8_t crowd_presented_pose,crowd_presented_x,crowd_presented_fields;
volatile uint16_t crowd_presentations;
volatile uint32_t crowd_spi_bytes;
/* These buffers can share the fight renderer's 448-byte staging allocation;
 * the isolated demo keeps them separate for interrupt-safe measurements. */
static uint8_t row[100],sprite[48];
extern void CrowdBlend(uint8_t *dst,const uint8_t *src,uint8_t bytes,uint8_t odd);
#define width CROWD_WIDTH
#define height CROWD_HEIGHT
static void fail(uint8_t error){crowd_error=error;for(;;);}
static void read_spi(uint16_t address,void *out,uint8_t n){
    uint8_t epoch;do{epoch=po_epoch;SpiRamReadInto(0,address,out,n);crowd_spi_bytes+=n;}while(epoch!=po_epoch);
}
static void write_spi(uint16_t address,const void *data,uint8_t n){
    uint8_t epoch;do{epoch=po_epoch;SpiRamWriteFrom(CROWD_RENDER_BANK,address,(void*)data,n);crowd_spi_bytes+=n;}while(epoch!=po_epoch);
}
/* Host-built XOR displacement hash. Metadata occupies unused entries in the
 * three display lookup pages, so this consumes no extra SRAM or SPI reads.
 * The high-nibble tag rejects non-members, including hash collisions. */
uint8_t __attribute__((noinline,used,externally_visible)) CrowdLookup(uint16_t key){
    if(key>4095)return 255;
    uint8_t high=key>>8,h=(uint8_t)key^prototype_palette[CROWD_DISP_OFFSET+high];
    uint8_t code;
    if(h<CROWD_LOOKUP_FREE)code=prototype_palette[CROWD_CODEBOOK_COUNT+h];
    else if((uint16_t)h<CROWD_LOOKUP_FREE*2)code=prototype_palette[256+CROWD_CODEBOOK_COUNT+h-CROWD_LOOKUP_FREE];
    else code=prototype_palette[512+CROWD_CODEBOOK_COUNT+h-CROWD_LOOKUP_FREE*2];
    if(code>=CROWD_CODEBOOK_COUNT)return 255;
    uint8_t tag=prototype_palette[CROWD_TAG_OFFSET+code/2];
    tag=(code&1)?tag&15:tag>>4;
    return tag==high?code:255;
}
static void compose(uint16_t back){
    uint16_t start=GetVsyncCounter();
    /* The union of both buffers' old/new positions is bounded here by the
     * experiment's three adjacent X positions. A game version needs each
     * back buffer's actual previous bounds, as in SFA2. */
    uint8_t dirty_first=80/3,dirty_count=(82+width+2)/3-dirty_first;
    for(uint8_t y=48;y<80;++y){
        uint16_t offset=(uint16_t)y*80;
        /* Rebuild the complete old/new union from indexed background pixels.
         * Every output triplet is assigned, including the transparent edges:
         * no separate restore read or framebuffer write is necessary. */
        uint8_t n=dirty_count*3;
        read_spi((uint16_t)y*120+39,row,(n+1)/2);
        if(y<48+height){
            read_spi(SPRITES+((uint16_t)crowd_pose*height+y-48)*(width/2),sprite,width/2);
            uint8_t shift=2+crowd_x;
            CrowdBlend(row+shift/2,sprite,width/2,shift&1);
        }
        uint8_t source=0,half=0;
        for(uint8_t i=0;i<dirty_count;++i){
            uint8_t a=row[source],b=row[source+1];uint16_t key;
            if(!half){key=((uint16_t)a<<4)|(b>>4);++source;half=1;}
            else{key=((uint16_t)(a&15)<<8)|b;source+=2;half=0;}
            uint8_t code=CrowdLookup(key);if(code==255)fail(20);
            row[64+i]=code;
        }
        write_spi(back+offset+dirty_first,row+64,dirty_count);
    }
    crowd_build_fields=GetVsyncCounter()-start;
}
#if CROWD_PREPARED_ROWS
/* Six pose/alignment keys, generated on the AVR before display starts. */
static void prepare_rows(uint16_t scratch){
    uint8_t first=80/3,count=(82+width+2)/3-first;
    uint16_t address=CACHE;
    for(crowd_pose=0;crowd_pose<2;++crowd_pose){
        for(crowd_x=0;crowd_x<3;++crowd_x){
            compose(scratch);
            for(uint8_t y=48;y<80;++y){
                SpiRamReadInto(CROWD_RENDER_BANK,scratch+(uint16_t)y*80+first,row,count);
                SpiRamWriteFrom(0,address,row,count);address+=count;
            }
        }
    }
    crowd_pose=crowd_x=0;
}
static void compose_prepared(uint16_t back){
    uint16_t start=GetVsyncCounter();
    uint8_t first=80/3,count=(82+width+2)/3-first;
    uint16_t address=CACHE+(uint16_t)(crowd_pose*3+crowd_x)*32*count;
    for(uint8_t y=48;y<80;++y){
        read_spi(address,row,count);address+=count;
        write_spi(back+(uint16_t)y*80+first,row,count);
    }
    crowd_build_fields=GetVsyncCounter()-start;
}
#define render_crowd compose_prepared
#else
#define render_crowd compose
#endif
int main(void){
    SetRenderingParameters(16,0);
    if(SpiRamInitGetSize()<2)fail(2);
    /* Embed fixtures only in this isolated experiment, so its timing and
     * correctness do not depend on an SD card or initialization model. */
    for(uint16_t at=0;at<CROWD_ASSET_BYTES;at+=64){
        uint8_t n=CROWD_ASSET_BYTES-at>64?64:CROWD_ASSET_BYTES-at;
        memcpy_P(row,prototype_data+at,n);SpiRamWriteFrom(0,at,row,n);
    }
    SpiRamReadInto(0,PALETTE,prototype_palette,768);
    po_scene_palette=(uint16_t)prototype_palette>>8;
    uint16_t front=CROWD_FRONT_ADDRESS,back=CROWD_BACK_ADDRESS,old=0,last=GetVsyncCounter();
    for(uint8_t y=0;y<CROWD_RENDER_LINES;++y){
        if(y<80)read_spi(CLEAN+(uint16_t)y*80,row,80);else memset(row,CROWD_FLOOR_CODE,80);
        write_spi(front+(uint16_t)y*80,row,80);write_spi(back+(uint16_t)y*80,row,80);
    }
#if CROWD_PREPARED_ROWS
    prepare_rows(front);
#endif
    render_crowd(front);po_scene_bank=CROWD_RENDER_BANK;po_scene_offset=front;crowd_presented_fields=crowd_build_fields;po_enabled=1;SetRenderingParameters(16,CROWD_RENDER_LINES);
    for(;;){
        WaitVsync(1);uint16_t now=GetVsyncCounter(),held=ReadJoypad(0),pressed=held&~old;old=held;
        uint8_t update=0;
        if(pressed&BTN_SELECT)crowd_auto^=1;
        if(pressed&(BTN_A|BTN_B)){crowd_pose^=1;update=1;}
        if(pressed&(BTN_LEFT|BTN_RIGHT)){crowd_x=(crowd_x+(pressed&BTN_RIGHT?1:2))%3;update=1;}
        if(crowd_auto && (uint16_t)(now-last)>=CROWD_AUTO_INTERVAL){crowd_x=(crowd_x+1)%3;if(!crowd_x)crowd_pose^=1;last=now;update=1;}
        if(!update)continue;
        render_crowd(back);
        /* Scene scanout latches its source once on IRQ entry and owns the CPU
         * through all visible lines. Foreground code cannot swap mid-raster;
         * the short atomic store also protects a new IRQ starting right here. */
        uint8_t saved=SREG;cli();po_scene_offset=back;
        crowd_presented_pose=crowd_pose;crowd_presented_x=crowd_x;crowd_presented_fields=crowd_build_fields;
        SREG=saved;
        uint16_t swap=front;front=back;back=swap;++crowd_presentations;
    }
}
