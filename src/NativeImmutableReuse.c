#include <string.h>
#include <stddef.h>
#include "NativeImmutableReuse.h"
#include "NativeRowMemo.h"
extern u8 PO_NativeSourceCache_IsOpen(void),PO_NativeSourceCache_Epoch(void),PO_NativeSourcePair_Front(void);
static u16 word(const u8 *p){return p[0]|((u16)p[1]<<8);}
static u32 triple(const u8 *p){return word(p)|((u32)p[2]<<16);}
static u16 sum(const u8 *p,u16 n){u16 s=0;while(n--)s+=*p++;return s;}
static u16 crc(const u8 *p,u8 n){u16 c=65535;while(n--){c^=(u16)*p++<<8;for(u8 i=0;i<8;++i)c=c&32768?(c<<1)^0x1021:c<<1;}return c;}
static u8 fail(PO_NativeImmutableReuse *s,u8 why){s->phase=0;s->error=why;return 0;}
static u8 active(PO_NativeImmutableReuse *s){
    __asm__ __volatile__("":::"memory");
    return PO_NativeSourceCache_IsOpen() && s->epoch==PO_NativeSourceCache_Epoch() && s->owner<2 && s->owner==PO_NativeSourcePair_Front();
}
static u8 io(PO_NativeImmutableReuse *s,u32 at,u8 *p,u8 n,u8 write){
    if(!n || at>=131072UL || at+n>131072UL || (u32)(u16)at+n>65536UL ||
       (write && (s->base!=PO_NativeImmutableReuse_Base(s->match) || at<s->base || at+n>s->base+1664)))return fail(s,1);
    if(!active(s))return fail(s,3);
    u8 ok=write?PO_NativeSourceCache_Write(at,p,n):PO_NativeSourceCache_Read(at,p,n);
    if(!active(s))return fail(s,3);return ok?1:fail(s,2);
}
static u32 slot(const PO_NativeImmutableReuse *s){return s->base+(u16)s->buffer*832;}
static u8 valid(PO_NativeImmutableReuse *s,const u8 *c){
    const PO_NativeImmutableSources *a=s->catalog;
    return a && a->ready==1 && a->match==s->match && s->match<14 && s->base==PO_NativeImmutableReuse_Base(s->match) &&
        c[0]==s->match && (c[1]==8 || c[1]==16) && c[2]<32 && c[3]<4 && c[6]<2 && word(c+7)==s->generation &&
        c[9]<2 && c[11]<2 && c[10]<=(c[11]?64:48) && word(c+12)==a->command[c[9]] &&
        word(c+14)==a->rows && word(c+16)==a->zero_id && word(c+18) && word(c+18)<16384 &&
        triple(c+20)==a->metadata && word(c+23)==a->metadata_bytes && triple(c+25)==a->zero &&
        c[28]==1 && !c[29] && !c[30] && !c[31];
}
u8 PO_NativeImmutableReuse_Init(PO_NativeImmutableReuse *to,const PO_NativeImmutableSources *a,u16 generation){
    if(!to || !a || a->ready!=1 || a->match>13 || !a->rows || a->rows>=32768 || a->zero_id>=a->rows)return 0;
    PO_NativeImmutableReuse s={0};s.catalog=a;s.match=a->match;s.generation=generation;s.epoch=PO_NativeSourceCache_Epoch();s.owner=PO_NativeSourcePair_Front();
    u8 raw[24];
    if(!io(&s,32768,raw,4,0) || word(raw)!=0x4e50 || word(raw+2)!=0x3435 || !io(&s,PO_IMMUTABLE_REUSE_DIRECTORY,raw,24,0))return 0;
    if(word(raw)!=0x4649 || word(raw+2)!=0x3130 || raw[4]!=s.match || raw[5]!=2 || raw[6]!=1 || raw[7] ||
       word(raw+11)!=1664 || word(raw+13)!=832 || raw[15]!=1 || word(raw+19)!=(1664U^65535U) || word(raw+21)!=crc(raw,21) || raw[23])return 0;
    for(u8 i=0;i<3;++i)if((u8)(raw[8+i]^raw[16+i])!=255)return 0;
    s.base=triple(raw+8);if(s.base!=PO_NativeImmutableReuse_Base(s.match))return 0;
    u8 reset[5]={'I','F','0','1',0};
    if(!io(&s,s.base,reset,5,1) || !io(&s,s.base+832,reset,5,1))return 0;
    *to=s;return 1;
}
u8 PO_NativeImmutableReuse_Probe(PO_NativeImmutableReuse *s,const u8 *c,const u8 *oam,u8 *w,PO_NativeDirectField *to){
    if(!s || !c || !oam || !w || !to)return 0;
    u8 prior=s->error;s->error=0;s->phase=0;s->ready=0;s->mode=PO_IMMUTABLE_REUSE_COLD;
    s->epoch=PO_NativeSourceCache_Epoch();s->owner=PO_NativeSourcePair_Front();s->buffer=c[9];
    memset(s->mask,255,18);
    if(!valid(s,c))return fail(s,1);
    if(s->owner>1 || s->buffer!=(s->owner^1) || !active(s))return fail(s,3);
    u8 h[37];u32 base=slot(s);
    if(!io(s,base,h,37,0))return 0;
    if(word(h)!=0x4649 || word(h+2)!=0x3130 || h[4]>1)return fail(s,1);
    s->phase=1;
    if(!h[4] || prior)return PO_IMMUTABLE_REUSE_COLD;
    for(u8 i=0;i<32;++i)if(i!=4 && i!=5 && h[5+i]!=c[i])return PO_IMMUTABLE_REUSE_COLD;
    s->ready=1;memset(s->mask,0,18);u8 changed=memcmp(h+5,c,32)!=0;
    u16 total=sum(h+5,32);
    if(!io(s,base+37,w,128,0) || !io(s,base+165,w+128,128,0))return 0;
    total+=sum(w,256);if(memcmp(w,oam,256))changed=1;
    PO_NativeRowMemo_MarkOAM(w,oam,c[1],s->mask);
    PO_NativeRowMemo_MarkView(w[0],h[9],h[10],oam[0],c[4],c[5],s->mask);
    if(!io(s,base+293,w,211,0) || !io(s,7962,w+211,211,0))return 0;
    total+=sum(w,211);if(memcmp(w,w+211,211))changed=1;
    PO_NativeRowMemo_MarkShadow(w,w+211,s->mask);
    if(!io(s,base+512,w,30,0))return 0;total+=sum(w,30);
    u8 meta[8];if(!io(s,base+504,meta,8,0))return 0;
    if(total!=word(meta) || word(meta+2)!=word(c+12) || meta[4]!=21 || meta[5]!=(c[11]?176-c[10]:0) ||
       word(meta+6)!=(sum(meta+2,4)^0xa751U))return fail(s,1);
    if(!active(s))return fail(s,3);
    if(!changed){memcpy(to,meta+2,4);s->mode=PO_IMMUTABLE_REUSE_HIT;return PO_IMMUTABLE_REUSE_HIT;}
    s->mode=PO_IMMUTABLE_REUSE_PARTIAL;return PO_IMMUTABLE_REUSE_PARTIAL;
}
u8 PO_NativeImmutableReuse_Latch(PO_NativeImmutableReuse *s,const u8 *current,u8 *w){
    if(!s || !current || !w)return 0;
    if(s->phase!=1 || s->mode!=PO_IMMUTABLE_REUSE_PARTIAL || !s->ready)return fail(s,4);
    if(!io(s,slot(s)+512,w,30,0))return 0;
    PO_NativeRowMemo_MarkLatch(w,current,s->mask);return active(s)?1:fail(s,3);
}
u8 PO_NativeImmutableReuse_Invalidate(PO_NativeImmutableReuse *s){
    if(!s)return 0;if(s->phase!=1)return fail(s,4);
    u8 invalid=0;if(!io(s,slot(s)+4,&invalid,1,1))return 0;s->phase=2;return 1;
}
u8 PO_NativeImmutableReuse_Commit(PO_NativeImmutableReuse *s,const u8 *c,const u8 *oam,const u8 *latch,
    const PO_NativeDirectField *f,u8 *w){
    if(!s || !c || !oam || !latch || !f || !w)return 0;
    if(s->phase!=2 || c[9]!=s->buffer)return fail(s,4);
    if(!valid(s,c) || f->command!=word(c+12) || f->initial_trim!=21 || f->erase_gap!=(c[11]?176-c[10]:0))return fail(s,1);
    u16 total=sum(c,32)+sum(oam,256)+sum(latch,30);u32 base=slot(s);
    if(!io(s,base+512,(u8*)latch,30,1) || !io(s,base+5,(u8*)c,32,1) ||
       !io(s,base+37,(u8*)oam,128,1) || !io(s,base+165,(u8*)oam+128,128,1) ||
       !io(s,7962,w,211,0))return 0;
    total+=sum(w,211);if(!io(s,base+293,w,211,1))return 0;
    u8 raw[8]={total,total>>8,f->command,f->command>>8,21,f->erase_gap,0,0};
    u16 check=sum(raw+2,4)^0xa751U;raw[6]=check;raw[7]=check>>8;
    if(!io(s,base+504,raw,8,1))return 0;
    u8 ready=1;if(!io(s,base+4,&ready,1,1))return 0;
    s->phase=3;return 1;
}
u8 PO_NativeImmutableReuse_Count(const PO_NativeImmutableReuse *s){
    u8 count=0;for(u8 i=0;i<18;++i){u8 b=s->mask[i];while(b){count+=b&1;b>>=1;}}return count;
}
#ifdef __AVR__
_Static_assert(sizeof(PO_NativeImmutableReuse)==34 && offsetof(PO_NativeImmutableReuse,mask)==16,"IF01 state ABI");
#endif
