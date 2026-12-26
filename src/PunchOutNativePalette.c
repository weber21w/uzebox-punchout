#include "PunchOutNativePalette.h"
#include <avr/pgmspace.h>

static const u16 bit[16] PROGMEM={
    1,2,4,8,16,32,64,128,256,512,1024,2048,4096,8192,16384,32768U
};
static u16 word(const u8 *p){return p[0]|((u16)p[1]<<8);}

u8 PO_NativePalette_Init(PO_NativePalette *to,const u8 *table,u16 bytes,
                         const u8 *rgb,u8 tired){
    if(!to || !table || !rgb || bytes!=PO_NATIVE_PALETTE_BYTES || tired>1 ||
       table[0]!='P' || table[1]!='H' || table[2]!='4' || table[3]!='8' ||
       !table[8] || table[8]>16 || table[9] || table[10] || table[11])return 0;
    u16 multiplier=word(table+4),flags=word(table+6);
    if(!(multiplier&1) || multiplier>4095 || (table[8]<16 && flags>>table[8]))return 0;
    PO_NativePalette value={table,rgb,tired};*to=value;return 1;
}

static inline __attribute__((always_inline))
u16 find(const u8 *table,const u8 *rgb,const u8 *colors,u16 flags,u8 count,
         u16 key,u8 a,u8 b,u8 c){
    if(a>=count || b>=count || c>=count)return PO_NATIVE_PALETTE_BAD;
    u16 mixed=(key*word(table+4))&4095;
    u8 bucket=((u8)mixed>>6)|((u8)(mixed>>8)<<2);
    u8 code=(u8)mixed+table[12+bucket];
    if(code==240 || code==241)return PO_NATIVE_PALETTE_BAD;
    if(flags){
        u8 mask=pgm_read_byte((const u8 *)bit+((code&7)<<1)),index=code>>3;
        if(!!(table[76+index]&mask)!=!!(flags&pgm_read_word(bit+a)) ||
           !!(table[108+index]&mask)!=!!(flags&pgm_read_word(bit+b)) ||
           !!(table[140+index]&mask)!=!!(flags&pgm_read_word(bit+c)))
            return PO_NATIVE_PALETTE_BAD;
    }
    if(rgb[code]!=colors[a] || rgb[256+code]!=colors[b] || rgb[512+code]!=colors[c])
        return PO_NATIVE_PALETTE_BAD;
    return code;
}

u16 PO_NativePalette_Find(const PO_NativePalette *s,u16 key){
    if(!s || !s->table || !s->rgb || s->tired>1 || key>4095)return PO_NATIVE_PALETTE_BAD;
    return find(s->table,s->rgb,s->table+172+(s->tired<<4),word(s->table+6),s->table[8],
                key,(u8)key&15,(u8)key>>4,(u8)(key>>8));
}

u8 PO_NativePalette_EncodeSpan(const PO_NativePalette *s,const u8 *pixels,
                              u8 triplets,PO_NativePaletteSlots *slots,u8 *output){
    if(!s || !s->table || !s->rgb || s->tired>1 || !slots || triplets>80 ||
       slots->count>2 || (triplets && (!pixels || !output)))return 0;
    const u8 *table=s->table,*rgb=s->rgb,*colors=table+172+(s->tired<<4);
    u8 count=table[8];u16 flags=word(table+6);
    PO_NativePaletteSlots next=*slots;
    for(u8 i=0;i<next.count;++i){
        u16 key=next.key[i];
        if(key>4095 || (key&15)>=count || ((key>>4)&15)>=count || (key>>8)>=count)return 0;
    }
    while(triplets){
        u8 a=*pixels++,b=*pixels++,c=*pixels++;
        if(a>=count || b>=count || c>=count)return 0;
        u16 key=a|((u16)b<<4)|((u16)c<<8);
        u16 code=find(table,rgb,colors,flags,count,key,a,b,c);
        if(code==PO_NATIVE_PALETTE_BAD){
            u8 slot=0;
            while(slot<next.count && next.key[slot]!=key)++slot;
            if(slot==next.count){
                if(slot==2)return 0;
                next.key[slot]=key;++next.count;
            }
            code=240+slot;
        }
        *output++=(u8)code;--triplets;
        /* Compare the next source pixels directly. Uniform runs need no key
         * packing, hash, palette reads or private-slot search. The first
         * triplet's validated IDs also validate every equal continuation.
         */
        while(triplets && pixels[0]==a && pixels[1]==b && pixels[2]==c){
            pixels+=3;*output++=(u8)code;--triplets;
        }
    }
    *slots=next;return 1;
}
