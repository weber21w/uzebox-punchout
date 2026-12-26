/* Whole-opponent SPI cache with double-buffered ring/Mac animation. */
#include <uzebox.h>
#include <spiram.h>
#include <bootlib.h>
#include <string.h>
#include <avr/pgmspace.h>
#define ASSET_BASE 0x9000UL
#define BUFFER_STRIDE 18432U
#define TILE_COLS 21
#define TILE_ROWS 27
typedef struct { uint8_t x,y,w,h; } Rect;
static sdc_struct_t fs;
static uint8_t sector[512], tile[32], overlay[32];
static uint16_t enemy_new[240],enemy_old[240],mac_new[64],mac_old[64];
static m74_mode4_vram_t left_rows[10];
static uint16_t row_offsets[32];
static uint8_t row_select[]={0,255};
static Rect enemy_rect,mac_rect;
static uint16_t enemy_cells,mac_cells,pose_count;
static uint32_t atlas,base_map,enemy_maps,mac_maps,sequence;
static uint16_t buffer_pose[2];
static uint8_t buffer_mac[2],front,back,building,scan_x,scan_y,mac_count;
static uint16_t target_frame,target_pose;
static uint8_t target_mac,target_ticks,frame_ticks,age;
static int8_t target_x,target_y,buffer_x[2],buffer_y[2];
/* Pixel offsets: one-pixel slides/diagonals followed by a launch and fall. */
static const int8_t motion[][2] PROGMEM={
    {0,0},{-1,0},{-2,0},{-3,0},{-4,0},{-5,0},{-6,0},{-7,0},{-8,0},{-7,0},{-6,0},{-5,0},{-4,0},{-3,0},{-2,0},{-1,0},{0,0},{1,0},{2,0},{3,0},{4,0},{5,0},{6,0},{7,0},{8,0},{7,0},{6,0},{5,0},{4,0},{3,0},{2,0},{1,0},{0,0},{1,-1},{2,-2},{3,-3},{4,-4},{5,-5},{6,-6},{7,-7},{8,-8},{7,-7},{6,-6},{5,-5},{4,-4},{3,-3},{2,-2},{1,-1},{0,0},{0,-24},{0,-23},{0,-21},{0,-18},{0,-14},{0,-9},{0,-3},{0,4},{0,12},{0,16},{0,15},{0,14},{0,13},{0,12},{0,11},{0,10},{0,9},{0,8},{0,7},{0,6},{0,5},{0,4},{0,3},{0,2},{0,1},{0,0}
};
volatile int8_t gallery_x,gallery_y;
volatile uint8_t gallery_motion;
volatile uint8_t gallery_error,gallery_opponent,gallery_mac,gallery_loading;
volatile uint16_t gallery_frame,gallery_count,gallery_pose,gallery_swaps,gallery_sd_reads;
volatile uint32_t gallery_asset_bytes;
static uint16_t get16(const uint8_t *p){return p[0]|((uint16_t)p[1]<<8);}
static uint32_t get32(const uint8_t *p){return get16(p)|((uint32_t)get16(p+2)<<16);}
static void fail(uint8_t error){gallery_error=error;m74_config=0;m74_discol=7;for(;;)WaitVsync(1);}
static void read_sector(void){if(FS_Read_Sector(&fs))fail(4);gallery_sd_reads++;}
static void advance(void){if(FS_Next_Sector(&fs))fail(5);}
static void read_spi(uint32_t address,void *dst,uint16_t length){SpiRamReadInto(address>>16,(uint16_t)address,dst,length);}
static uint16_t read_word(uint32_t address){return SpiRamReadU16(address>>16,(uint16_t)address);}
static void write_tile(uint8_t buffer,uint8_t x,uint8_t y){
    uint16_t address=(uint16_t)buffer*BUFFER_STRIDE+(uint16_t)y*672+(uint16_t)x*4;
    uint8_t row;
    for(row=0;row<8;row++,address+=84)SpiRamWriteFrom(0,address,tile+row*4,4);
}
static uint16_t at(const uint16_t *map,const Rect *r,uint8_t x,uint8_t y,uint16_t outside){
    if(x<r->x || y<r->y || x-r->x>=r->w || y-r->y>=r->h)return outside;
    return map[(uint16_t)(y-r->y)*r->w+x-r->x];
}
static void begin_frame(uint16_t frame){
    uint8_t entry[4];
    back=front^1;target_frame=frame;
    read_spi(sequence+(uint32_t)frame*4,entry,4);
    target_pose=get16(entry);target_ticks=entry[2];
    if(target_pose>=pose_count || !target_ticks || target_ticks>60)fail(7);
    target_mac=gallery_mac+1;if(target_mac>=mac_count)target_mac=0;
    read_spi(enemy_maps+(uint32_t)target_pose*enemy_cells*2,enemy_new,enemy_cells*2);
    if(buffer_pose[back]==65535)memset(enemy_old,255,enemy_cells*2);
    else read_spi(enemy_maps+(uint32_t)buffer_pose[back]*enemy_cells*2,enemy_old,enemy_cells*2);
    read_spi(mac_maps+(uint32_t)target_mac*mac_cells*2,mac_new,mac_cells*2);
    if(buffer_mac[back]==255)memset(mac_old,0,mac_cells*2);
    else read_spi(mac_maps+(uint32_t)buffer_mac[back]*mac_cells*2,mac_old,mac_cells*2);
    {
        uint8_t phase=gallery_swaps%(sizeof(motion)/sizeof(motion[0]));
        target_x=(int8_t)pgm_read_byte(&motion[phase][0]);
        target_y=(int8_t)pgm_read_byte(&motion[phase][1]);
        /* Keep the entire union of poses inside the animated SPI viewport. */
        if((int16_t)enemy_rect.x*8+target_x<8)target_x=8-enemy_rect.x*8;
        if(((int16_t)enemy_rect.x+enemy_rect.w)*8+target_x>160)target_x=160-(enemy_rect.x+enemy_rect.w)*8;
        if((int16_t)enemy_rect.y*8+target_y<16)target_y=16-enemy_rect.y*8;
        if(((int16_t)enemy_rect.y+enemy_rect.h)*8+target_y>216)target_y=216-(enemy_rect.y+enemy_rect.h)*8;
    }
    scan_x=0;scan_y=0;building=1;
}
/* Transparent index zero restores the ring instead of moving it with the boxer. */
static void blend_tile(uint16_t id){
    uint8_t i;
    if(!id)return;
    read_spi(atlas+(uint32_t)id*32,overlay,32);
    for(i=0;i<32;i++){
        uint8_t mask=0;
        if(overlay[i]&0xf0)mask=0xf0;
        if(overlay[i]&0x0f)mask|=0x0f;
        tile[i]=(tile[i]&~mask)|overlay[i];
    }
}
/* A translated destination tile intersects up to four source tiles.
 * Arithmetic right shift on avr-gcc implements floor division for negatives. */
static uint16_t source_tile(const uint16_t *map,int16_t sx,int16_t sy){
    return at(map,&enemy_rect,(uint8_t)(sx>>3),(uint8_t)(sy>>3),0);
}
static uint8_t enemy_changed(uint8_t x,uint8_t y){
    int16_t nx=(int16_t)x*8-target_x,ny=(int16_t)y*8-target_y;
    int16_t ox=(int16_t)x*8-buffer_x[back],oy=(int16_t)y*8-buffer_y[back];
    uint8_t i,j,moved=target_x!=buffer_x[back] || target_y!=buffer_y[back];
    for(j=0;j<2;j++)for(i=0;i<2;i++){
        uint16_t n=0,o=0;
        if((!i || (nx&7)) && (!j || (ny&7)))n=source_tile(enemy_new,nx+i*8,ny+j*8);
        if((!i || (ox&7)) && (!j || (oy&7)))o=source_tile(enemy_old,ox+i*8,oy+j*8);
        if(n!=o || (moved && (n || o)))return 1;
    }
    return 0;
}
static void blend_enemy(uint8_t x,uint8_t y){
    int16_t sx=(int16_t)x*8-target_x,sy=(int16_t)y*8-target_y;
    uint8_t fx=sx&7,fy=sy&7,i,j;
    for(j=0;j<2;j++)for(i=0;i<2;i++){
        uint8_t w=i?fx:8-fx,h=j?fy:8-fy;
        uint8_t src_x=i?0:fx,src_y=j?0:fy;
        uint8_t dst_x=i?8-fx:0,dst_y=j?8-fy:0,px,py;
        uint16_t id;
        if(!w || !h)continue;
        id=source_tile(enemy_new,sx+i*8,sy+j*8);
        if(!id)continue;
        read_spi(atlas+(uint32_t)id*32,overlay,32);
        for(py=0;py<h;py++)for(px=0;px<w;px++){
            uint8_t u=src_x+px,v=dst_x+px;
            uint8_t value=overlay[(src_y+py)*4+(u>>1)];
            uint8_t address=(dst_y+py)*4+(v>>1);
            value=(u&1)?value&15:value>>4;
            if(value){
                if(v&1)tile[address]=(tile[address]&0xf0)|value;
                else tile[address]=(tile[address]&0x0f)|(value<<4);
            }
        }
    }
}
/* Each VBlank changes only the hidden framebuffer. */
static void render_part(void){
    uint8_t changed=0,scanned=0;
    while(scan_y<TILE_ROWS && changed<3 && scanned<16){
        uint8_t x=scan_x,y=scan_y;
        uint16_t mn=at(mac_new,&mac_rect,x,y,0),mo=at(mac_old,&mac_rect,x,y,0);
        if(++scan_x==TILE_COLS){scan_x=0;scan_y++;}scanned++;
        if(!enemy_changed(x,y) && mn==mo)continue;
        {
            uint16_t base=read_word(base_map+((uint16_t)y*TILE_COLS+x)*2UL);
            read_spi(atlas+(uint32_t)base*32,tile,32);
        }
        blend_enemy(x,y);blend_tile(mn);
        write_tile(back,x,y);changed++;
    }
    if(scan_y==TILE_ROWS){
        buffer_pose[back]=target_pose;buffer_mac[back]=target_mac;
        buffer_x[back]=target_x;buffer_y[back]=target_y;
        gallery_x=target_x;gallery_y=target_y;
        gallery_motion=gallery_swaps%(sizeof(motion)/sizeof(motion[0]));
        if(gallery_frame!=target_frame || !gallery_swaps)age=0;
        gallery_frame=target_frame;gallery_pose=target_pose;gallery_mac=target_mac;
        frame_ticks=target_ticks;front=back;
        m74_m4_bank=0;m74_m4_addr=(uint16_t)front*BUFFER_STRIDE;
        gallery_swaps++;building=0;
    }
}
static void load_opponent(void){
    uint32_t cluster,address,left_address;uint8_t x,y,i,left_count;
    uint8_t tens='0'+gallery_opponent/10,ones='0'+gallery_opponent%10;
    gallery_loading=1;m74_config=0;FS_Select_Root(&fs);
    cluster=FS_Find(&fs,0x504f,((uint16_t)tens<<8)|ones,0x2020,0x2020,0x4441,0x5400);
    if(!cluster)fail(3);
    FS_Select_Cluster(&fs,cluster);read_sector();
    if(memcmp(sector,"POR3",4))fail(6);
    gallery_asset_bytes=get32(sector+4);
    if(gallery_asset_bytes<512 || gallery_asset_bytes>131072UL-ASSET_BASE || (gallery_asset_bytes&511))fail(6);
    gallery_count=get16(sector+24);pose_count=get16(sector+26);mac_count=sector[30];
    memcpy(&enemy_rect,sector+32,4);memcpy(&mac_rect,sector+36,4);
    enemy_cells=(uint16_t)enemy_rect.w*enemy_rect.h;mac_cells=(uint16_t)mac_rect.w*mac_rect.h;
    if(!gallery_count || !pose_count || !mac_count || !enemy_cells || enemy_cells>240 || !mac_cells || mac_cells>64)fail(6);
    if(enemy_rect.x+enemy_rect.w>21 || enemy_rect.y+enemy_rect.h>27 || mac_rect.x+mac_rect.w>21 || mac_rect.y+mac_rect.h>27)fail(6);
    atlas=ASSET_BASE+get32(sector+40);base_map=ASSET_BASE+get32(sector+44);
    enemy_maps=ASSET_BASE+get32(sector+48);mac_maps=ASSET_BASE+get32(sector+52);sequence=ASSET_BASE+get32(sector+56);
    for(i=0;i<16;i++)((uint8_t*)m74_paddr)[i]=sector[8+i];
    {
        left_address=ASSET_BASE+get32(sector+96);
        left_count=sector[100];
        if(!left_count || left_count>10)fail(6);
        for(i=0;i<27;i++){
            uint8_t id=sector[101+i];if(id>=left_count)fail(6);
            row_offsets[i]=(uint16_t)&left_rows[id];
        }
    }
    for(address=0;address<gallery_asset_bytes;address+=512){
        uint32_t dst=ASSET_BASE+address;
        if(address)read_sector();
        SpiRamWriteFrom(dst>>16,(uint16_t)dst,sector,512);
        if(address+512<gallery_asset_bytes)advance();
    }
    {
        for(i=0;i<left_count;i++){
            left_rows[i].config=4;read_spi(left_address+(uint16_t)i*96,left_rows[i].data,96);
        }
        for(i=27;i<32;i++)row_offsets[i]=row_offsets[26];
    }
    for(y=0;y<TILE_ROWS;y++)for(x=0;x<TILE_COLS;x++){
        uint16_t id=read_word(base_map+((uint16_t)y*TILE_COLS+x)*2UL);
        read_spi(atlas+(uint32_t)id*32,tile,32);write_tile(0,x,y);write_tile(1,x,y);
    }
    buffer_pose[0]=buffer_pose[1]=65535;buffer_mac[0]=buffer_mac[1]=255;
    gallery_frame=0;gallery_mac=255;gallery_swaps=0;front=0;age=0;
    buffer_x[0]=buffer_x[1]=buffer_y[0]=buffer_y[1]=0;
    begin_frame(0);while(building)render_part();
    WaitVsync(1);m74_config=M74_CFG_ENABLE|M74_CFG_RAM_VADDR|M74_CFG_PAL_SRC_RAM;
    gallery_loading=0;
}
int main(void){
    uint8_t i,paused=0;uint16_t previous=0;
    m74_config=0;SetRenderingParameters(24,216);
    fs.bufp=sector;if(FS_Init(&fs))fail(1);if(!SpiRamInit())fail(2);
    for(i=0;i<32;i++)row_offsets[i]=(uint16_t)&left_rows[0];
    m74_rows=(uint16_t)row_select;m74_vaddr=(uint16_t)row_offsets;load_opponent();
    for(;;){
        uint16_t held,pressed;
        WaitVsync(1);held=ReadJoypad(0);pressed=held&~previous;previous=held;
        if(pressed&BTN_START)paused^=1;
        if(pressed&(BTN_LEFT|BTN_RIGHT|BTN_SELECT)){
            if(pressed&BTN_SELECT)gallery_opponent=0;
            else if(pressed&BTN_LEFT)gallery_opponent=(gallery_opponent+13)%14;
            else gallery_opponent=(gallery_opponent+1)%14;
            load_opponent();
        }else if(!paused){
            if(age<255)age++;
            if(building)render_part();
            else{
                uint16_t next=gallery_frame;if(age>=frame_ticks)next++;
                if(next==gallery_count){gallery_opponent=(gallery_opponent+1)%14;load_opponent();}
                else begin_frame(next);
            }
        }
    }
}


