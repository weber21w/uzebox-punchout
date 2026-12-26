#include <uzebox.h>
#include <spiram.h>
#include <bootlib.h>
#include <string.h>
#include "assets.h"
#include "wide_assets.h"
/* NES x=8..247: 8 flash + 224 RAM + 8 flash pixels. */
uint8_t po_lines[448],po_commands[152][9],po_enabled,po_blue;
uint16_t po_sides;
uint8_t po_short,po_discard[8];
static sdc_struct_t fs;
union { uint8_t sector[512];uint16_t top[321]; } po_storage;
#define sector po_storage.sector
static uint8_t pose_rows[151*3];
volatile uint16_t po_ticks,po_age,po_sd_reads;
volatile uint8_t po_pose,po_mac,po_error,po_opponent,po_loading;
volatile int8_t po_x,po_y,po_mac_x,po_mac_y;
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
static void prepare(void){
    uint16_t row;
    if(cached_pose!=po_pose){
        uint32_t a=512UL+(uint16_t)po_pose*height*3;
        SpiRamReadInto(a>>16,a,pose_rows,(uint16_t)height*3);cached_pose=po_pose;
    }
    memset(po_lines,po_blue,sizeof(po_lines)); /* First row is empty floor at Y=80. */
    for(row=81;row<=232;row++){
        int16_t sy=(int16_t)row-ybase-po_y-ymin;
        int16_t my=(int16_t)row-po_mac_y-136;
        uint32_t a=dummy;uint8_t x=64,mx=72;
        uint16_t mp=pgm_read_word(po_mac_functions+PO_MAC_BLANK);
        uint8_t *cmd=po_commands[row-81];
        if(sy>=0 && sy<height){
            uint8_t *p=pose_rows+sy*3;a=(uint32_t)word(p)<<3;x=p[2]+po_x;
        }
        if(my>=0 && my<80){
            uint16_t at=(uint16_t)po_mac*80+my;
            mp=pgm_read_word(po_mac_functions+pgm_read_word(po_mac_rows+at));
            mx=pgm_read_byte(po_mac_xs+at)+po_mac_x;
        }
        cmd[0]=a;cmd[1]=a>>8;cmd[2]=a>>16;cmd[3]=x+16;cmd[4]=mp;cmd[5]=mp>>8;cmd[6]=mx+16;
        {uint16_t side=(uint16_t)po_side_pixels+8+pgm_read_word((const uint16_t*)po_sides+row-81);
         cmd[7]=side;cmd[8]=side>>8;}
    }
}
static void position(void){
    po_x=triangle(po_ticks,xmin,xmax);
    po_y=triangle(po_ticks/2,-yrange,151-height-yrange);
    po_mac_x=triangle(po_ticks,PO_MAC_XMIN,PO_MAC_XMAX);
    po_mac_y=triangle(po_ticks/2,-55,16);
    po_mac=(po_ticks/6)%9;po_pose=(uint32_t)po_age*poses/360;
}
static void load_opponent(void){
    uint32_t a,cluster,bytes;uint16_t skip;
    SetRenderingParameters(16,0);po_enabled=0;po_loading=1;
    /* Resource directory occupies sector 121, after the 60 KiB program area.
     * Keep the distribution filename PUNCHOUT.UZE so the running ROM can find it. */
    FS_Select_Root(&fs);cluster=FS_Find(&fs,0x5055,0x4e43,0x484f,0x5554,0x555a,0x4500);
    if(!cluster)fail(3);
    FS_Select_Cluster(&fs,cluster);
    for(skip=0;skip<121;skip++)if(FS_Next_Sector(&fs))fail(5);
    if(FS_Read_Sector(&fs))fail(4);
    po_sd_reads++;
    if(memcmp(sector,"PRB1",4)||sector[4]!=PO_OPPONENTS)fail(8);
    skip=word(sector+8+po_opponent*4);
    if(skip<122)fail(8);
    for(skip-=121;skip;skip--)if(FS_Next_Sector(&fs))fail(5);
    if(FS_Read_Sector(&fs))fail(4);
    po_sd_reads++;
    if(memcmp(sector,"PRT2",4))fail(6);
    bytes=dword(sector+4);poses=word(sector+10);height=sector[12];ymin=sector[13];
    ybase=sector[14];yrange=sector[15];xmin=sector[16];xmax=sector[17];po_short=(sector[18]==56);
    dummy=dword(sector+24);
    if(bytes>131072UL || !bytes || bytes%512 || height>151 || !height || !poses || xmin>=xmax)fail(7);
    for(a=0;a<bytes;a+=512){
        if(a){if(FS_Next_Sector(&fs))fail(5);if(FS_Read_Sector(&fs))fail(4);po_sd_reads++;}
        SpiRamWriteFrom(a>>16,a,sector,512);
    }
    po_blue=pgm_read_byte(po_floors+po_opponent);
    po_sides=(uint16_t)(po_side_rows+(uint16_t)po_opponent*152);
    {uint16_t i;const uint16_t *map=po_bg_maps+(uint16_t)pgm_read_byte(po_bg_map_ids+po_opponent)*320;
     for(i=0;i<320;i++)po_storage.top[i]=(uint16_t)(po_bg_tiles+(uint16_t)pgm_read_word(map+i)*64);
     po_storage.top[320]=po_storage.top[0];}
    po_age=0;cached_pose=255;position();prepare();
    /* With zero rendered lines the video-mode VSYNC flag is not set. */
    {uint16_t frame=GetVsyncCounter();while(GetVsyncCounter()==frame);}
    po_loading=0;po_enabled=1;SetRenderingParameters(16,232);
}
int main(void){
    uint8_t pause=0;uint16_t old=0;
    fs.bufp=sector;{uint8_t error=FS_Init(&fs);if(error)fail(10+error);}if(!SpiRamInit())fail(2);
    WaitVsync(1);load_opponent();
    for(;;){
        uint16_t held,pressed;WaitVsync(1);held=ReadJoypad(0);pressed=held&~old;old=held;
        if(pressed&BTN_START)pause^=1;
        if(pressed&BTN_SELECT){po_opponent=0;po_ticks=0;load_opponent();continue;}
        if(!pause){
            po_ticks++;
            if(++po_age==360){if(++po_opponent==PO_OPPONENTS)po_opponent=0;load_opponent();continue;}
        }
        position();prepare();
    }
}
