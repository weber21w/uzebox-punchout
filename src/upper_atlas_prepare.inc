/* Isolated upper-80-row composition benchmark. The host supplies resolved
 * atlas addresses, original x positions, priority masks, and clean background.
 * No scene/pose scheduling or restoration is included in this measurement.
 * SPI 8192: 80 records [address16,flags8,x16,priority64], FB at 10240.
 * Flags: bank bit0, byte-count-minus-one bits1..5, priority mode bits6..7.
 * Mode0/1: uniformly front/back for opaque visible pixels; mode2: per-pixel.
 * Palette at SRAM 0x100 (three pages); compact boxer palette at storage+600.
 * SRAM 0x400: original indexed4 byte to compact-color pair (256 bytes).
 * storage+64: triplet-to-packed-nibbles (512 bytes); lines+128: bucket offsets (64);
 * lines+192: triplet lookup (256). Only the native raster may run while these
 * buffers are borrowed. Normal fight scanout overwrites po_lines.
 */
static inline __attribute__((always_inline)) uint8_t upper_triplet(const uint8_t *rgb){
    uint8_t a,b,c;
    /* All working colors are nibbles. Keep lookup arithmetic byte-sized;
     * C integer promotion otherwise adds multiply and wide pointer work. */
    __asm__ volatile(
        "ld %0,X+\n\tld %1,X+\n\tld %2,X\n\t"
        "swap %1\n\tor %1,%0\n\t"
        "lsr %0\n\tlsr %0\n\tlsl %2\n\tlsl %2\n\tor %2,%0\n\t"
        "mov r30,%2\n\tldi r31,0\n\t"
        "subi r30,lo8(-(po_lines+128))\n\tsbci r31,hi8(-(po_lines+128))\n\t"
        "ld %0,Z\n\tadd %1,%0\n\tmov r30,%1\n\tldi r31,0\n\t"
        "subi r30,lo8(-(po_lines+192))\n\tsbci r31,hi8(-(po_lines+192))\n\t"
        "ld %0,Z"
        : "=&r"(a),"=&r"(b),"=&r"(c),"+x"(rgb) : : "r30","r31","memory");
    return a;
}
static inline __attribute__((always_inline)) void upper_pixel(uint8_t **out,uint8_t opaque,uint8_t value,uint8_t behind,uint8_t floor){
    if(opaque && (!behind || **out==floor))**out=value;
    ++*out;
}
static void shared_intro_prepare(void){
    for(uint8_t y=0;y<80;++y){
        scene_read(8192+(uint16_t)y*13,sector,13);
        uint8_t flags=sector[2],bytes=((flags>>1)&31)+1;
        uint32_t source=(uint32_t)word(sector)|((uint32_t)(flags&1)<<16);
        if(!source)continue;
        int16_t x=(int16_t)word(sector+3),end=x+bytes*2;
        if(end<=0 || x>=240)continue;
        /* Clipped coordinates are 0..242: reciprocal division is exact here. */
        uint8_t clipped_left=x<0?0:x,clipped_right=(end>240?240:end)+2;
        uint8_t left=((uint16_t)clipped_left*171)>>9,right=((uint16_t)clipped_right*171)>>9;
        uint8_t count=right-left;
        uint16_t destination=10240+(uint16_t)y*80+left;
        scene_read(destination,sector+32,count);
        uint8_t *decoded=po_lines;
        for(uint8_t i=0;i<count;++i){
            uint16_t packed=word((const uint8_t*)&po_storage+64+(uint16_t)sector[32+i]*2);
            *decoded++=packed&15;*decoded++=(uint8_t)packed>>4;*decoded++=packed>>8;
        }
        scene_read(source,po_lines+96,bytes);
        uint8_t first=x<0?-x:0,last=end>240?240-x:bytes*2;
        uint8_t mode=flags>>6;
        if(mode<2){
            const uint8_t *input=po_lines+96+(first>>1),*pairs=(const uint8_t*)0x400;
            uint8_t *out=po_lines+(x+first-left*3),n=last-first,floor=po_blue;
            if(first&1){
                uint8_t raw=*input++,value=pairs[raw];
                upper_pixel(&out,raw&15,value&15,mode,floor);--n;
            }
            while(n>=2){
                uint8_t raw=*input++,value=pairs[raw];
                upper_pixel(&out,raw&240,value>>4,mode,floor);
                upper_pixel(&out,raw&15,value&15,mode,floor);n-=2;
            }
            if(n){uint8_t raw=*input,value=pairs[raw];upper_pixel(&out,raw&240,value>>4,mode,floor);}
        }else{
        uint8_t offset=x+first-left*3,bit=128>>(first&7);
        const uint8_t *priority=sector+5+(first>>3);
        for(uint8_t dx=first;dx<last;++dx){
            uint8_t index=po_lines[96+(dx>>1)];index=(dx&1)?(index&15):(index>>4);
            if(index && (!(*priority&bit) || po_lines[offset]==po_blue))
                po_lines[offset]=((const uint8_t*)&po_storage)[600+index];
            ++offset;bit>>=1;
            if(!bit){bit=128;++priority;}
        }
        }
        decoded=po_lines;
        for(uint8_t i=0;i<count;++i){sector[32+i]=upper_triplet(decoded);decoded+=3;}
        uint8_t epoch;
        do{epoch=po_epoch;SpiRamWriteFrom(0,destination,sector+32,count);}while(epoch!=po_epoch);
    }
    po_loading=0;
}
