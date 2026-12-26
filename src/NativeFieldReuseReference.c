/* Portable completed-field/paired-source transaction specification. */
#include <string.h>
#include "NativeFieldReuse.h"
extern u8 PO_NativeSourceCache_IsOpen(void),PO_NativeSourceCache_Epoch(void),PO_NativeSourcePair_Front(void);
extern u8 PO_NativeSourceCache_Read(u32,u8*,u8),PO_NativeSourceCache_Write(u32,const u8*,u8);
static u16 word(const u8 *p){return p[0]|((u16)p[1]<<8);}
static u32 triple(const u8 *p){return word(p)|((u32)p[2]<<16);}
static u16 sum(const u8 *p,u16 n){u16 total=0;while(n--)total+=*p++;return total;}
static u16 crc(const u8 *p,u8 n){u16 value=65535;while(n--){value^=(u16)*p++<<8;for(u8 i=0;i<8;++i)value=value&32768?(value<<1)^0x1021:value<<1;}return value;}
static u8 fail(PO_NativeFieldReuseState *s,u8 why){s->phase=0;s->error=why;return 0;}
static u8 active(PO_NativeFieldReuseState *s){return PO_NativeSourceCache_IsOpen() && s->epoch==PO_NativeSourceCache_Epoch() && s->owner<2 && PO_NativeSourcePair_Front()==s->owner;}
static u8 range(u32 a,u16 n){return n && a<131072UL && a+n<=131072UL && (u32)(u16)a+n<=65536UL;}
static u8 overlap(u32 a,u16 n,u32 b,u16 m){return a<b+m && b<a+n;}
static u8 io(PO_NativeFieldReuseState *s,u32 a,u8 *p,u8 n,u8 write){
    if(!range(a,n))return fail(s,PO_FIELD_REUSE_FORMAT);
    if(!active(s))return fail(s,PO_FIELD_REUSE_WINDOW);
    u8 ok=write?PO_NativeSourceCache_Write(a,p,n):PO_NativeSourceCache_Read(a,p,n);
    if(!active(s))return fail(s,PO_FIELD_REUSE_WINDOW);
    return ok?1:fail(s,PO_FIELD_REUSE_IO);
}
static u32 slot(PO_NativeFieldReuseState *s){return s->base+(u16)s->buffer*832;}
static u8 valid(PO_NativeFieldReuseState *s,const u8 *c){
    if(c[0]!=s->match || word(c+7)!=s->generation || (c[1]!=8 && c[1]!=16) || c[2]>=32 || c[3]>=4 || c[6]>1 || c[9]>1 || c[11]>1 || c[10]>(c[11]?64:48) || !word(c+23) || word(c+23)>=32768 || word(c+25)>=word(c+23) || !word(c+27) || word(c+27)>=16384)return 0;
    u32 at[5]={65536UL+word(c+12),triple(c+14),triple(c+17),triple(c+20),triple(c+29)};
    const u16 bytes[5]={1520,3168,288,1,22};
    for(u8 i=0;i<5;++i){
        if(!range(at[i],bytes[i]) || overlap(at[i],bytes[i],s->base,1664) || overlap(at[i],bytes[i],PO_FIELD_REUSE_DIRECTORY,24))return 0;
        for(u8 j=0;j<i;++j)if(overlap(at[i],bytes[i],at[j],bytes[j]))return 0;
    }
    return 1;
}
static u8 start(PO_NativeFieldReuseState *s,const u8 *c){
    u8 previous=s->error;s->error=0;s->phase=0;s->epoch=PO_NativeSourceCache_Epoch();s->buffer=c[9];s->owner=c[9]^1;
    if(!valid(s,c))return fail(s,PO_FIELD_REUSE_FORMAT);
    if(!active(s))return fail(s,PO_FIELD_REUSE_WINDOW);
    return previous?2:1;
}
u8 PO_NativeFieldReuseReference_Init(PO_NativeFieldReuseState *to,u8 match,u16 generation){
    if(!to || match>13)return 0;
    PO_NativeFieldReuseState s={0};s.match=match;s.generation=generation;s.epoch=PO_NativeSourceCache_Epoch();s.owner=PO_NativeSourcePair_Front();u8 raw[24];
    if(!io(&s,PO_FIELD_REUSE_DIRECTORY,raw,24,0))return 0;
    if(memcmp(raw,"CF01",4) || raw[4]!=match || raw[5]!=2 || raw[6]!=1 || raw[7] || word(raw+11)!=1664 || word(raw+13)!=832 || raw[15]!=1 || word(raw+19)!=(1664U^65535U) || word(raw+21)!=crc(raw,21) || raw[23])return 0;
    for(u8 i=0;i<3;++i)if((u8)(raw[8+i]^raw[16+i])!=255)return 0;
    s.base=triple(raw+8);
    if(!range(s.base,1664) || overlap(s.base,1664,PO_FIELD_REUSE_DIRECTORY,24))return 0;
    u8 reset[5]={'C','F','0','1',0};
    if(!io(&s,s.base,reset,5,1) || !io(&s,s.base+832,reset,5,1))return 0;
    *to=s;return 1;
}
u8 PO_NativeFieldReuseReference_Probe(PO_NativeFieldReuseState *s,const u8 *c,const u8 *oam,u8 *w,u8 *to){
    if(!s || !c || !oam || !w || !to)return 0;
    u8 status=start(s,c);if(!status)return 0;if(status==2)return PO_FIELD_REUSE_MISS;
    u32 base=slot(s);u8 header[37];
    if(!io(s,base,header,37,0))return 0;
    if(memcmp(header,"CF01",4) || header[4]>1)return fail(s,PO_FIELD_REUSE_FORMAT);
    if(!header[4] || memcmp(header+5,c,32))return PO_FIELD_REUSE_MISS;
    u16 keys=sum(header+5,32);
    if(!io(s,base+37,w,128,0) || !io(s,base+165,w+128,128,0))return 0;
    if(memcmp(w,oam,256))return PO_FIELD_REUSE_MISS;keys+=sum(w,256);
    if(!io(s,base+293,w,211,0) || !io(s,7962,w+211,211,0))return 0;
    if(memcmp(w,w+211,211))return PO_FIELD_REUSE_MISS;keys+=sum(w,211);
    u8 meta[8];if(!io(s,base+504,meta,8,0))return 0;
    if(keys!=word(meta) || word(meta+2)!=word(c+12) || meta[5]!=(c[11]?176-c[10]:0) || word(meta+6)!=(sum(meta+2,4)^0xa751U))return fail(s,PO_FIELD_REUSE_FORMAT);
    u8 dirty;if(!io(s,triple(c+20),&dirty,1,0))return 0;
    if(dirty>1)return fail(s,PO_FIELD_REUSE_FORMAT);if(dirty)return PO_FIELD_REUSE_MISS;
    for(u16 i=0;i<288;){u8 n=288-i>128?128:288-i;if(!io(s,triple(c+17)+i,w+i,n,0))return 0;i+=n;}
    for(u16 i=0;i<288;i+=2){u16 id=word(w+i);if(id!=65535 && id>=word(c+23))return fail(s,PO_FIELD_REUSE_FORMAT);}
    for(u16 i=0;i<288;){u8 n=288-i>128?128:288-i;if(!io(s,base+512+i,w+288,n,0))return 0;if(memcmp(w+i,w+288,n))return PO_FIELD_REUSE_MISS;i+=n;}
    u8 tag_sum[2];if(!io(s,base+800,tag_sum,2,0))return 0;
    if(sum(w,288)!=word(tag_sum))return fail(s,PO_FIELD_REUSE_FORMAT);
    if(!active(s))return fail(s,PO_FIELD_REUSE_WINDOW);
    memcpy(to,meta+2,4);s->phase=1;return PO_FIELD_REUSE_HIT;
}
u8 PO_NativeFieldReuseReference_Prepare(PO_NativeFieldReuseState *s,const u8 *c,const u8 *oam,u8 *w){
    if(!s || !c || !oam || !w)return 0;if(!start(s,c))return 0;
    u32 base=slot(s);u8 reset[5]={'C','F','0','1',0};if(!io(s,base,reset,5,1))return 0;
    if(!io(s,base+5,(u8*)c,32,1) || !io(s,base+37,(u8*)oam,128,1) || !io(s,base+165,(u8*)oam+128,128,1) || !io(s,7962,w,211,0) || !io(s,base+293,w,211,1))return 0;
    u16 value=sum(c,32)+sum(oam,256)+sum(w,211);u8 raw[2]={value,value>>8};
    if(!io(s,base+504,raw,2,1))return 0;s->phase=2;return 1;
}
u8 PO_NativeFieldReuseReference_Commit(PO_NativeFieldReuseState *s,const u8 *c,const u8 *field,u8 *w){
    if(!s || !c || !field || !w)return 0;
    if(s->phase!=2 || c[9]!=s->buffer)return fail(s,PO_FIELD_REUSE_PHASE);
    if(!valid(s,c) || word(field)!=word(c+12) || field[3]!=(c[11]?176-c[10]:0))return fail(s,PO_FIELD_REUSE_FORMAT);
    u32 base=slot(s);if(!io(s,base+5,w,32,0))return 0;if(memcmp(w,c,32))return fail(s,PO_FIELD_REUSE_FORMAT);
    u8 dirty;if(!io(s,triple(c+20),&dirty,1,0))return 0;if(dirty)return fail(s,PO_FIELD_REUSE_FORMAT);
    for(u16 i=0;i<288;){u8 n=288-i>128?128:288-i;if(!io(s,triple(c+17)+i,w+i,n,0))return 0;i+=n;}
    for(u16 i=0;i<288;i+=2){u16 id=word(w+i);if(id!=65535 && id>=word(c+23))return fail(s,PO_FIELD_REUSE_FORMAT);}
    u16 value=sum(w,288);u8 raw[2]={value,value>>8};
    for(u16 i=0;i<288;){u8 n=288-i>128?128:288-i;if(!io(s,base+512+i,w+i,n,1))return 0;i+=n;}
    if(!io(s,base+800,raw,2,1) || !io(s,base+506,(u8*)field,4,1))return 0;
    value=sum(field,4)^0xa751U;raw[0]=value;raw[1]=value>>8;
    if(!io(s,base+510,raw,2,1))return 0;u8 ready=1;if(!io(s,base+4,&ready,1,1))return 0;
    s->phase=3;return 1;
}
