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
        uint16_t directory=NI_WORD(8),at=directory+1;
        do{scene_read(at,NI_LOOK,3);at+=3;}while(NI_LOOK[0]!=(bank&31));
        uint16_t page=directory+word(NI_LOOK+1);
        scene_read(page+(tile>>4)*3,NI_LOOK,3);
        uint8_t index=NI_LOOK[0];uint16_t mask=word(NI_LOOK+1);
        for(uint8_t n=tile&15;n;--n){index+=mask&1;mask>>=1;}
        scene_read(page+48+(uint16_t)index*2,NI_LOOK,2);
        uint16_t entry=word(NI_LOOK);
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
    uint16_t base=NI_WORD(24);
    scene_read(base+2048,po_lines,256);
    scene_read(base+2336,NI_REG,9);
    scene_read(base+2304,sector+585,32);
    for(uint8_t i=0;i<32;++i)NI_RGB[i]=pgm_read_byte(ni_colors+(sector[585+i]&63));
    for(uint8_t i=0;i<16;i+=4)NI_RGB[i]=NI_RGB[i+16];
    NI_KEY[0]=NI_KEY[1]=255;
    uint8_t high=0;
    for(uint8_t y=0;y<232;++y){
        scene_read(dword(sector+552)+(uint16_t)y*2,po_lines+344,2);
        uint8_t left=po_lines[344]&127,right=po_lines[345];
        if(left==right)continue;
        high=po_lines[344]>>7;
        uint16_t scroll=word(NI_REG+((y>po_lines[0] && !NI_REG[5])?2:0));
        /* PNI2 packer verifies zero vertical scroll for every captured state. */
        uint8_t wy=y;
        for(uint8_t col=((uint16_t)left*3+(scroll&7)+8)>>3;
            col<((uint16_t)right*3+(scroll&7)+15)>>3;++col){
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
            if(y<=po_lines[off] || (uint8_t)(y-po_lines[off]-1)>=height)continue;
            if((uint16_t)po_lines[off+3]+7<(uint16_t)left*3+8 || po_lines[off+3]>=(uint16_t)right*3+8)continue;
            uint8_t tile=po_lines[off+1],attr=po_lines[off+2],row=y-po_lines[off]-1;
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
        for(uint8_t x=left*3;x<right*3;++x)NI_LINE[x]=NI_RGB[NI_LINE[x]&31];
        uint8_t *command=(uint8_t*)&core+(uint16_t)y*5;
        uint16_t destination=word(command)+left-command[2];
        uint8_t count=right-left;
        for(uint8_t x=left*3,i=0;i<count;++i,x+=3)NI_LINE[i]=ni_triplet(NI_LINE+x);
        uint8_t epoch;do{epoch=po_epoch;SpiRamWriteFrom(0,destination,NI_LINE,count);}while(epoch!=po_epoch);
    }
    scene_read(po_output==po_history?po_history+po_window-256:po_output-256,po_lines,256);
    scene_read(po_anim_start==po_history?po_history+po_window-256:po_anim_start-256,sector+256,256);
    po_scene=250;
}
