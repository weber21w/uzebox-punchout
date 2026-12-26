/* Pair-specific coordinator; same50-byte command ABI/assembly Push. */
#include <stdint.h>
#include <stddef.h>
#include "PunchOutNativeDirectCommands.h"
#include "PunchOutNativeDirectRaster.h"
#include "PunchOutNativeSourcePair.h"
#include "TripletAssets.h"

static u16 word(const u8 *p){return p[0]|((u16)p[1]<<8);}
static u32 triple(const u8 *p){return word(p)|((u32)p[2]<<16);}
static u8 fail(PO_NativeDirectCommands *s,u8 error){s->error=error;s->phase=0;return 0;}
static u8 admitted(PO_NativeDirectCommands *s){
    __asm__ __volatile__("":::"memory");
    if(!PO_NativeSourceCache_IsOpen() || s->epoch!=PO_NativeSourceCache_Epoch() || !PO_NativeSourcePair_IsCurrent((const PO_NativeSourcePair*)s->cache))
        return fail(s,PO_DIRECT_COMMAND_WINDOW);
    __asm__ __volatile__("":::"memory");return 1;
}
static u8 io(PO_NativeDirectCommands *s,u16 offset,u8 *data,u8 n,u8 write){
    if(offset>=1520 || !n || n>1520-offset)return fail(s,PO_DIRECT_COMMAND_FORMAT);
    if(!admitted(s))return 0;
    u32 at=65536UL+s->command+offset;
    u8 ok=write?PO_NativeSourceCache_Write(at,data,n):PO_NativeSourceCache_Read(at,data,n);
    if(!admitted(s))return 0;
    return ok?1:fail(s,PO_DIRECT_COMMAND_IO);
}
static void drawing(u8 *to,u16 pc,u8 x){to[0]=pc;to[1]=pc>>8;to[2]=x;}
static void op(u8 *to,u32 at,u8 x){to[0]=at;to[1]=at>>8;to[2]=(x-16)|((at>>9)&128);}
static u8 aliases(const void *a,u16 n,const void *b,u16 m){
    uintptr_t x=(uintptr_t)a,y=(uintptr_t)b;
    return x<=y?y-x<n:x-y<m;
}
static u8 overlap(u32 a,u16 n,u32 b,u16 m){return a<b+m && b<a+n;}

u8 PO_NativeDirectCommands_Row(const PO_NativeRowProgram *row,
    const PO_NativeRowView *view,u32 fallback_id,u8 fallback_x,PO_NativeDirectRow *to){
    if(!row || !view || !to || !view->blank || view->blank>=16384 ||
       view->origin>32 || view->tired>1 || (row->flags&224) ||
       ((row->flags&PO_ROW_B) && !(row->flags&PO_ROW_A)) ||
       ((row->flags&PO_ROW_KO) && (row->flags&(PO_ROW_SPI|PO_ROW_A))!=(PO_ROW_SPI|PO_ROW_A)) ||
       ((row->flags&PO_ROW_SCROLL) && !(row->flags&PO_ROW_SPI)))return 0;
    PO_NativeDirectRow value={fallback_id,view->blank,view->blank,fallback_x,88,88};
    if(row->flags&PO_ROW_SPI){
        s16 x=(u8)(view->origin*8+row->sx);
        if(row->flags&PO_ROW_SCROLL)x+=(s16)176-view->scroll;
        if(x<24 || x>151)return 0;
        value.id=view->tired?row->tired:row->normal;value.x=x-8;
    }
    if(value.x<16 || value.x>143 || value.id>=32768)return 0;
    if(row->flags&PO_ROW_A){
        s16 x=(u8)(view->origin*8+row->ax)+(s16)176-view->scroll;
        if(!row->a || row->a>=16384 || x<0 || x>255)return 0;
        value.a=row->a;value.ax=x;
    }
    if(row->flags&PO_ROW_B){
        s16 x=(u8)(view->origin*8+row->bx)+(s16)176-view->scroll;
        if(!row->b || row->b>=32768 || x<0 || x>255)return 0;
        value.b=row->b;value.bx=x;
    }
    *to=value;return 1;
}

u8 PO_NativeDirectCommands_Init(PO_NativeDirectCommands *to,
    PO_NativeSourceCache *cache,u16 blank,u8 *batch,u8 capacity){
    if(!to || !cache || !cache->records || !cache->work || !batch || !blank || blank>=16384 ||
       capacity<10 || capacity>250 || capacity%10 ||
       aliases(to,sizeof(*to),batch,capacity) || aliases(cache,sizeof(PO_NativeSourcePair),batch,capacity) ||
       aliases(cache->records,sizeof(*cache->records),batch,capacity) ||
       aliases(cache->work,448,batch,capacity) || aliases(to,sizeof(*to),cache->work,448) ||
       aliases(to,sizeof(*to),cache,sizeof(PO_NativeSourcePair)) || aliases(to,sizeof(*to),cache->records,sizeof(*cache->records)))return 0;
    PO_NativeDirectCommands s={0};s.cache=cache;s.batch=batch;s.blank=blank;s.capacity=capacity;
    s.epoch=PO_NativeSourceCache_Epoch();
    u8 raw[6];
    if(!admitted(&s) || !PO_NativeSourceCache_Read(PO_T3_EXTRA+17,raw,6) || !admitted(&s))return 0;
    u32 front=triple(raw),back=triple(raw+3);
    if(front<65536UL || front>131072UL-1520 || back<65536UL || back>131072UL-1520 ||
       overlap(front,1520,back,1520) || overlap(front,1520,cache->pixels,3168) ||
       overlap(back,1520,cache->pixels,3168) || overlap(front,1520,cache->tags,288) ||
       overlap(back,1520,cache->tags,288))return 0;
    s.front=front;s.back=back;
    PO_NativeDirectSpan source;
    if(!PO_NativeSourceCache_Read(PO_T3_HEADER+24,raw,4) || !admitted(&s))return 0;
    u32 zero=triple(raw)|((u32)raw[3]<<24);
    if(zero>=cache->records->rows || !PO_NativeDirectRecords_Describe(cache->records,zero,&source) ||
       source.length || !admitted(&s))return 0;
    s.zero_id=zero;
    *to=s;return 1;
}
u8 PO_NativeDirectCommands_Begin(PO_NativeDirectCommands *s,u8 buffer,u8 start,u8 wide){
    if(!s || !s->cache || !s->batch)return 0;
    s->phase=0;s->error=0;s->epoch=PO_NativeSourceCache_Epoch();
    if(buffer>1 || wide>1 || (wide?start>64:start>48))return fail(s,PO_DIRECT_COMMAND_FORMAT);
    if(!PO_NativeSourceCache_IsOpen() || s->epoch!=PO_NativeSourceCache_Epoch() ||
       PO_NativeSourcePair_Front()>1 || buffer!=(PO_NativeSourcePair_Front()^1))return fail(s,PO_DIRECT_COMMAND_WINDOW);
    if(!PO_NativeSourceCache_Begin(s->cache) || !admitted(s) ||
       buffer!=((const PO_NativeSourcePair*)s->cache)->back)return fail(s,PO_DIRECT_COMMAND_CACHE);
    s->command=buffer?s->back:s->front;s->erase_start=start;s->wide=wide;
    s->rows=0;s->used=0;s->initial_trim=21;
    for(u8 i=0;i<18;++i)s->pending[i]=0;
    drawing(s->previous,s->blank,88);drawing(s->previous+3,s->blank,88);
    s->phase=1;return 1;
}
#ifdef __AVR__
_Static_assert(sizeof(PO_NativeDirectCommands)==50,"direct command state ABI");
_Static_assert(offsetof(PO_NativeDirectCommands,batch)==2 &&
    offsetof(PO_NativeDirectCommands,previous)==17 &&
    offsetof(PO_NativeDirectCommands,used)==45 &&
    offsetof(PO_NativeDirectCommands,capacity)==46,"assembly emitter offsets");
_Static_assert(sizeof(PO_NativeSourceCache)==20 &&
    offsetof(PO_NativeSourceCache,work)==2 && offsetof(PO_NativeSourceCache,pixels)==4 &&
    offsetof(PO_NativeSourceCache,epoch)==16 && offsetof(PO_NativeSourceCache,error)==17 &&
    offsetof(PO_NativeSourceCache,phase)==18 && offsetof(PO_NativeDirectRecords,rows)==10,
    "assembly retained-source probe offsets");
extern u8 PO_NativeDirectCommands_Emit(PO_NativeDirectCommands *,const u8 *,u8,u16);
extern u8 PO_NativeSourceCache_ProbeAsm(PO_NativeSourceCache *,u32,u32 *);
u8 PO_NativeDirectCommands_Flush(PO_NativeDirectCommands *s,u16 index){
    if(!io(s,(index+1)*10-s->used,s->batch,s->used,1))return 0;
    s->used=0;return 1;
}
#define emit PO_NativeDirectCommands_Emit
#define probe PO_NativeSourceCache_ProbeAsm
#else
#define probe PO_NativeSourceCache_Probe
/* Portable reference for differential tests. The AVR hot path is assembly. */
static u8 emit(PO_NativeDirectCommands *s,const u8 *source,u8 code,u16 index){
    u8 *to=s->batch+s->used;
    to[0]=source[0];to[1]=source[1];to[2]=source[2];
    to[3]=s->previous[0];to[4]=s->previous[1];to[5]=s->previous[2];
    to[6]=s->previous[3];to[7]=s->previous[4];to[8]=s->previous[5];
    to[9]=code;s->used+=10;
    if(s->used==s->capacity){
        if(!io(s,(index+1)*10-s->used,s->batch,s->used,1))return 0;
        s->used=0;
    }
    return 1;
}
#endif
/* Keep literal-planning temporaries out of the retained-source Push frame. */
static __attribute__((noinline)) u8 describe(PO_NativeDirectCommands *s,
    const PO_NativeDirectRow *row,u32 *at,u8 *code){
    PO_NativeDirectSpan source;PO_NativeDirectRasterPlan plan;
    if(!PO_NativeDirectRecords_Describe(s->cache->records,row->id,&source) || !admitted(s))return fail(s,PO_DIRECT_COMMAND_CACHE);
    if(!PO_NativeDirectRaster_Plan(&source,row->x,s->erase_start,s->wide,&plan))return fail(s,PO_DIRECT_COMMAND_FORMAT);
    if(plan.kind==PO_DIRECT_RASTER_EXPAND || (!s->rows && plan.kind==PO_DIRECT_RASTER_MASKED))return 2;
    if(plan.kind!=PO_DIRECT_RASTER_ZERO){*at=plan.address;*code=plan.code;}
    return 1;
}
u8 PO_NativeDirectCommands_Push(PO_NativeDirectCommands *s,const PO_NativeDirectRow *row){
    if(!s || !row)return 0;
    if(s->error || s->phase!=1)return fail(s,PO_DIRECT_COMMAND_PHASE);
    if(s->rows>=144 || row->id>=s->cache->records->rows || row->x<16 || row->x>143 ||
       !row->a || row->a>=16384 || !row->b || row->b>=32768)return fail(s,PO_DIRECT_COMMAND_FORMAT);
    if(!admitted(s))return 0;
    u32 at=s->cache->zero;u8 code=21,unresolved=0;
    if(row->id!=s->zero_id){
        u8 found=probe(s->cache,row->id,&at);
        if(!found)return fail(s,PO_DIRECT_COMMAND_CACHE);
        if(found==PO_SOURCE_CACHE_MISS){
            u8 result=describe(s,row,&at,&code);if(!result)return 0;
            unresolved=result==2;
        }
    }
    u8 encoded[3];op(encoded,at,row->x);
    if(unresolved){
        encoded[0]=row->id;encoded[1]=row->id>>8;encoded[2]=row->x-16;
        s->pending[s->rows>>3]|=1<<(s->rows&7);
    }
    if(!s->rows){for(u8 i=0;i<3;++i)s->seed[i]=encoded[i];}
    else{
        if(!emit(s,encoded,code,s->rows-1))return 0;
        if(s->rows==1)s->initial_trim=unresolved?21:code;
    }
    drawing(s->previous,row->a,row->ax);drawing(s->previous+3,row->b,row->bx);
    ++s->rows;return admitted(s);
}
u8 PO_NativeDirectCommands_Finish(PO_NativeDirectCommands *s,PO_NativeDirectField *field){
    if(!s || !field)return 0;
    if(s->error || s->phase!=1 || s->rows!=144)return fail(s,PO_DIRECT_COMMAND_PHASE);
    if(!admitted(s))return 0;
    u8 encoded[3];op(encoded,s->cache->zero,88);
    for(u8 index=0;index<8;++index){
        if(!emit(s,encoded,21,143+index))return 0;
        drawing(s->previous,s->blank,88);drawing(s->previous+3,s->blank,88);
    }
    if(!emit(s,s->seed,21,151))return 0;
    if(s->used && !io(s,1520-s->used,s->batch,s->used,1))return 0;
    s->used=0;
    if(!PO_NativeSourceCache_Seal(s->cache))return fail(s,PO_DIRECT_COMMAND_CACHE);
    for(u8 row=0;row<144;++row){
        if(!(s->pending[row>>3]&(1<<(row&7))))continue;
        u16 offset=(row?(u16)(row-1):151)*10;u8 record[3];u32 physical;
        if(!io(s,offset,record,3,0))return 0;
        u16 id=word(record);u8 x=(record[2]&127)+16;
        if(!PO_NativeSourceCache_Get(s->cache,id,&physical))return fail(s,PO_DIRECT_COMMAND_CACHE);
        op(record,physical,x);
        if(!io(s,offset,record,3,1))return 0;
    }
    if(!PO_NativeSourceCache_Ready(s->cache))return fail(s,PO_DIRECT_COMMAND_CACHE);
    if(!admitted(s))return 0;
    PO_NativeDirectField result={s->command,s->initial_trim,s->wide?176-s->erase_start:0};
    *field=result;s->phase=2;return 1;
}
