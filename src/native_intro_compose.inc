/* Reference compositor for measuring native intro viability on AVR.
 * sector+512: header and registers; sector+256: a scanline (consumer cache).
 * po_lines: OAM; decoder output and consumer caches are restored on return.
 */
#define NI_WORD(offset) word(sector+512+(offset))
#define NI_PATTERN (po_lines+286)
#define NI_RGB (po_lines+302)
#define NI_LOOK (po_lines+334)
#define NI_KEY (po_lines+338)
#define NI_FLAGS (po_lines+340)
#define NI_REG (sector+576)
#define NI_LINE (sector+256)
static uint8_t ni_reverse(uint8_t v){
    v=(v>>4)|(v<<4);v=((v&0xcc)>>2)|((v&0x33)<<2);
    return ((v&0xaa)>>1)|((v&0x55)<<1);
}
static uint16_t ni_pattern(uint8_t bank,uint8_t tile,uint8_t row){
    uint16_t key=((uint16_t)(bank&31)<<8)|tile;
    if(word(NI_KEY)!=key){
        uint16_t lo=0,hi=NI_WORD(50);
        while(lo<hi){
            uint16_t mid=(lo+hi)>>1;
            scene_read(NI_WORD(8)+mid*4,NI_LOOK,4);
            if(word(NI_LOOK)<key)lo=mid+1;else hi=mid;
        }
        scene_read(NI_WORD(8)+lo*4,NI_LOOK,4);
        uint16_t entry=word(NI_LOOK+2);
        NI_KEY[0]=key;NI_KEY[1]=key>>8;
        NI_FLAGS[0]=entry>>14;
        scene_read(NI_WORD(4)+(entry&16383)*16,NI_PATTERN,16);
    }
    if(NI_FLAGS[0]&2)row^=7;
    uint8_t a=NI_PATTERN[row],b=NI_PATTERN[row+8];
    if(NI_FLAGS[0]&1){a=ni_reverse(a);b=ni_reverse(b);}
    return a|((uint16_t)b<<8);
}
static uint8_t ni_triplet(uint8_t *rgb){
    uint8_t lo=0,hi=255;uint8_t *pal=(uint8_t*)0x100;
    while(lo<hi){
        uint8_t mid=lo+((hi-lo)>>1),a=pal[mid],b=pal[256+mid],c=pal[512+mid];
        if(a<rgb[0] || (a==rgb[0] && (b<rgb[1] || (b==rgb[1] && c<rgb[2]))))lo=mid+1;
        else hi=mid;
    }
    return lo;
}
static void native_compose(void){
    scene_read(0,sector+512,64);
    uint16_t base=NI_WORD(24),destination=NI_WORD(32);
    scene_read(base+2048,po_lines,256);
    scene_read(base+2336,NI_REG,9);
    scene_read(base+2304,sector+585,32);
    for(uint8_t i=0;i<32;++i)NI_RGB[i]=pgm_read_byte(ni_colors+(sector[585+i]&63));
    for(uint8_t i=0;i<16;i+=4)NI_RGB[i]=NI_RGB[i+16];
    NI_KEY[0]=NI_KEY[1]=255;
    uint8_t high=0;
    for(uint8_t y=0;y<232;++y){
        uint16_t scroll=word(NI_REG+((y>po_lines[0] && !NI_REG[5])?2:0));
        uint16_t wy=(uint16_t)y+NI_REG[4];
        memset(NI_LINE,0,240);
        for(uint8_t col=0;col<33;++col){
            uint16_t wx=(scroll>>3)+col,nt=base+((wx&32)?1024:0);
            scene_read(nt+(wy>>3)*32+(wx&31),po_lines+342,1);
            uint8_t tile=po_lines[342];
            scene_read(nt+960+(wy>>5)*8+((wx&31)>>2),po_lines+343,1);
            uint8_t pal=(po_lines[343]>>(((wy>>2)&4)|(wx&2)))&3;
            uint16_t bits=ni_pattern(high?NI_REG[6]:0,tile,wy&7);
            for(uint8_t dx=0;dx<8;++dx){
                uint8_t x=col*8+dx-(scroll&7)-8;
                uint8_t mask=128>>dx,v=((bits&mask)?1:0)|((bits&((uint16_t)mask<<8))?2:0);
                if(x<240)NI_LINE[x]=v?(128|pal*4|v):0;
            }
            if(tile==253 || tile==254)high=tile-253;
        }
        uint8_t height=NI_REG[8];
        for(uint8_t off=252;off>=12;off-=4){
            uint16_t sy=(uint16_t)po_lines[off]+1;
            if(y<sy || y>=sy+height)continue;
            uint8_t tile=po_lines[off+1],attr=po_lines[off+2],row=y-sy;
            if(attr&128)row=height-1-row;
            uint8_t bank=(height==16 && (tile&1))?NI_REG[6]:NI_REG[7];
            uint16_t bits=ni_pattern(bank,(height==16?(tile&254):tile)+(row>>3),row&7);
            for(uint8_t dx=0;dx<8;++dx){
                uint8_t x=po_lines[off+3]+dx-8;
                uint8_t mask=(attr&64)?(1<<dx):(128>>dx);
                uint8_t v=((bits&mask)?1:0)|((bits&((uint16_t)mask<<8))?2:0);
                if(x<240 && v && !((attr&32) && (NI_LINE[x]&128)))
                    NI_LINE[x]=(NI_LINE[x]&128)|16|(attr&3)*4|v;
            }
        }
        for(uint8_t x=0;x<240;++x)NI_LINE[x]=NI_RGB[NI_LINE[x]&31];
        uint8_t color=NI_LINE[0],lo=0,hi=240;
        while(lo<hi && NI_LINE[lo]==color && NI_LINE[lo+1]==color && NI_LINE[lo+2]==color)lo+=3;
        while(hi>lo && NI_LINE[hi-3]==color && NI_LINE[hi-2]==color && NI_LINE[hi-1]==color)hi-=3;
        if(lo==hi){lo=0;hi=3;}
        uint8_t count=(hi-lo)/3;
        for(uint8_t x=lo,i=0;x<hi;x+=3)NI_LINE[i++]=ni_triplet(NI_LINE+x);
        uint8_t epoch;do{epoch=po_epoch;SpiRamWriteFrom(0,destination,NI_LINE,count);}while(epoch!=po_epoch);
        uint8_t *command=(uint8_t*)&core+(uint16_t)y*5,saved=SREG;
        cli();command[0]=destination;command[1]=destination>>8;command[2]=lo/3;command[3]=count;command[4]=color;SREG=saved;
        destination+=count;
    }
    scene_read(po_output==po_history?po_history+po_window-256:po_output-256,po_lines,256);
    scene_read(po_anim_start==po_history?po_history+po_window-256:po_anim_start-256,sector+256,256);
    po_scene=250;
}
