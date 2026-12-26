#include <string.h>
#include "NativeIndependent.h"
static u8 fail(PO_NativeRowStorage *s){s->error=PO_ROW_STORAGE_FORMAT;return 0;}
u8 PO_NativeIndependent_Read(PO_NativeRowStorage *s,u16 at,u8 *to,u8 n){
    if(!s || !to || !s->cache)return 0;
    if(s->error && s->error!=PO_ROW_STORAGE_INTERRUPTED)return 0;
    if(!n || at>=s->logical_size || n>s->logical_size-at || s->segments!=1 ||
       s->segment_begin || s->segment_end!=s->physical_size ||
       s->physical_size!=(u16)(s->logical_size+20) || !s->logical_size ||
       s->physical_size>=32768 || s->segment_address>=131072UL ||
       s->segment_address+s->physical_size>131072UL ||
       (u32)(u16)s->segment_address+s->physical_size>65536UL)return fail(s);
    u32 physical=s->segment_address+20UL+at;
    if(physical>=131072UL || physical+n>131072UL || (u32)(u16)physical+n>65536UL)return fail(s);
    for(u8 attempt=0;attempt<3;++attempt){
        u8 epoch=PO_NativeRowStorage_Epoch();s->error=0;
        u8 ok=PO_NativeRowStorage_ReadPhysical(physical,to,n);
        if(epoch!=PO_NativeRowStorage_Epoch()){s->cache_valid=0;continue;}
        if(!ok){s->cache_valid=0;s->error=PO_ROW_STORAGE_IO;return 0;}
        return 1;
    }
    s->cache_valid=0;s->error=PO_ROW_STORAGE_INTERRUPTED;return 0;
}
u8 PO_NativeIndependent_Decode(PO_NativeRowStorage *s,u16 at,u8 bytes,u8 count,u8 selected,PO_NativeRowProgram *to){
    if(!s || !to || !bytes || !count || count>8 || selected>=count)return 0;
    if(bytes<=count || at>=s->logical_size || bytes>s->logical_size-at)return fail(s);
    u8 offsets[8];if(!PO_NativeIndependent_Read(s,at,offsets,count))return 0;
    if(offsets[0]!=count)return fail(s);
    for(u8 i=0;i<count;++i)if(offsets[i]<count || offsets[i]>=bytes || (i && offsets[i]<=offsets[i-1]))return fail(s);
    u8 end=selected+1<count?offsets[selected+1]:bytes,n=end-offsets[selected];
    if(!n || n>12)return fail(s);
    u8 raw[12];if(!PO_NativeIndependent_Read(s,at+offsets[selected],raw,n))return 0;
    u8 flags=raw[0],i=1;
    if(flags&192 || ((flags&4) && !(flags&2)) || ((flags&8) && (flags&3)!=3) || ((flags&48) && !(flags&1)))return fail(s);
    u8 needed=1+((flags&1)?3:0)+((flags&32)?2:0)+((flags&2)?3:0)+((flags&4)?3:0);
    if(n!=needed)return fail(s);
    PO_NativeRowProgram value={0};value.flags=flags&31;
    if(flags&1){value.normal=raw[i]|((u16)raw[i+1]<<8);value.sx=raw[i+2];i+=3;
        if(flags&32){value.tired=raw[i]|((u16)raw[i+1]<<8);i+=2;}else value.tired=value.normal;
        if(value.normal>=32768 || value.tired>=32768)return fail(s);
    }
    if(flags&2){value.a=raw[i]|((u16)raw[i+1]<<8);value.ax=raw[i+2];i+=3;if(!value.a || value.a>=16384)return fail(s);}
    if(flags&4){value.b=raw[i]|((u16)raw[i+1]<<8);value.bx=raw[i+2];if(!value.b || value.b>=32768)return fail(s);}
    *to=value;return 1;
}
