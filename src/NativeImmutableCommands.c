#include <stddef.h>
#include <stdint.h>
#include "NativeImmutableCommands.h"
#include "PunchOutNativeSourcePair.h"
static u8 fail(PO_NativeImmutableCommands *s,u8 e){s->error=e;s->phase=0;return 0;}
u8 PO_NativeImmutableCommands_Admitted(PO_NativeImmutableCommands *s){
    __asm__ __volatile__("":::"memory");
    if(!PO_NativeSourceCache_IsOpen() || s->epoch!=PO_NativeSourceCache_Epoch() ||
       s->owner>1 || s->buffer!=(s->owner^1) || s->owner!=PO_NativeSourcePair_Front() ||
       s->command!=(s->buffer?s->back:s->front))return fail(s,PO_DIRECT_COMMAND_WINDOW);
    __asm__ __volatile__("":::"memory");return 1;
}
static u8 aliases(const void *a,u16 n,const void *b,u16 m){
    uintptr_t x=(uintptr_t)a,y=(uintptr_t)b;return x<=y?y-x<n:x-y<m;
}
static void drawing(u8 *p,u16 pc,u8 x){p[0]=pc;p[1]=pc>>8;p[2]=x;}
static void op(u8 *p,u32 at,u8 x){p[0]=at;p[1]=at>>8;p[2]=(x-16)|((at>>9)&128);}
static u8 io(PO_NativeImmutableCommands *s,u16 offset,const u8 *data,u8 n){
    if(offset>=1520 || !n || n>1520-offset)return fail(s,PO_DIRECT_COMMAND_FORMAT);
    if(!PO_NativeImmutableCommands_Admitted(s))return 0;
    u8 ok=PO_NativeSourceCache_Write(65536UL+s->command+offset,data,n);
    if(!PO_NativeImmutableCommands_Admitted(s))return 0;
    return ok?1:fail(s,PO_DIRECT_COMMAND_IO);
}
u8 PO_NativeImmutableCommands_Init(PO_NativeImmutableCommands *to,PO_NativeImmutableSources *sources,u16 blank,u8 *batch,u8 capacity){
    if(!to || !sources || sources->ready!=1 || !batch || !blank || blank>=16384 ||
       capacity<10 || capacity>250 || capacity%10 || aliases(to,sizeof(*to),sources,sizeof(*sources)) ||
       aliases(to,sizeof(*to),batch,capacity) || aliases(sources,sizeof(*sources),batch,capacity))return 0;
    PO_NativeImmutableCommands s={0};s.sources=sources;s.batch=batch;s.blank=blank;s.capacity=capacity;
    s.front=sources->command[0];s.back=sources->command[1];s.zero_id=sources->zero_id;*to=s;return 1;
}
u8 PO_NativeImmutableCommands_Begin(PO_NativeImmutableCommands *s,u8 buffer,u8 start,u8 wide){
    if(!s || !s->sources || !s->batch)return 0;
    s->phase=0;s->error=0;s->epoch=PO_NativeSourceCache_Epoch();
    if(s->sources->ready!=1 || buffer>1 || wide>1 || (wide?start>64:start>48))return fail(s,PO_DIRECT_COMMAND_FORMAT);
    s->owner=PO_NativeSourcePair_Front();s->buffer=buffer;s->command=buffer?s->back:s->front;
    if(!PO_NativeImmutableCommands_Admitted(s))return 0;
    s->rows=0;s->used=0;s->initial_trim=21;s->erase_start=start;s->wide=wide;
    drawing(s->previous,s->blank,88);drawing(s->previous+3,s->blank,88);
    s->phase=1;return 1;
}
u8 PO_NativeImmutableCommands_Flush(PO_NativeImmutableCommands *s,u16 index){
    if(!io(s,(index+1)*10-s->used,s->batch,s->used))return 0;s->used=0;return 1;
}
#if defined(__AVR__) && !defined(PO_IMMUTABLE_C_REFERENCE)
extern u8 PO_NativeImmutableCommands_Emit(PO_NativeImmutableCommands*,const u8*,u8,u16);
#define emit PO_NativeImmutableCommands_Emit
#else
static u8 emit(PO_NativeImmutableCommands *s,const u8 *source,u8 code,u16 index){
    u8 *to=s->batch+s->used;
    for(u8 i=0;i<3;++i)to[i]=source[i];
    for(u8 i=0;i<6;++i)to[3+i]=s->previous[i];
    to[9]=code;s->used+=10;
    return s->used!=s->capacity || PO_NativeImmutableCommands_Flush(s,index);
}
#endif
u8 PO_NativeImmutableCommands_Push(PO_NativeImmutableCommands *s,const PO_NativeDirectRow *row){
    if(!s || !row)return 0;
    if(s->error || s->phase!=1)return fail(s,PO_DIRECT_COMMAND_PHASE);
    if(!s->sources || !s->batch || s->rows>=144 || row->x<16 || row->x>143 ||
       !row->a || row->a>=16384 || !row->b || row->b>=32768)return fail(s,PO_DIRECT_COMMAND_FORMAT);
    if(!PO_NativeImmutableCommands_Admitted(s))return 0;
    u32 at;if(!PO_NativeImmutableSources_Address(s->sources,row->id,&at))return fail(s,PO_DIRECT_COMMAND_FORMAT);
    u8 encoded[3];op(encoded,at,row->x);
    if(!s->rows){for(u8 i=0;i<3;++i)s->seed[i]=encoded[i];}
    else if(!emit(s,encoded,21,s->rows-1))return 0;
    drawing(s->previous,row->a,row->ax);drawing(s->previous+3,row->b,row->bx);
    ++s->rows;return PO_NativeImmutableCommands_Admitted(s);
}
u8 PO_NativeImmutableCommands_Finish(PO_NativeImmutableCommands *s,PO_NativeDirectField *field){
    if(!s || !field)return 0;
    if(s->error || s->phase!=1 || s->rows!=144)return fail(s,PO_DIRECT_COMMAND_PHASE);
    if(!PO_NativeImmutableCommands_Admitted(s))return 0;
    u8 encoded[3];op(encoded,s->sources->zero,88);
    for(u8 i=0;i<8;++i){
        if(!emit(s,encoded,21,143+i))return 0;
        drawing(s->previous,s->blank,88);drawing(s->previous+3,s->blank,88);
    }
    if(!emit(s,s->seed,21,151))return 0;
    if(s->used && !io(s,1520-s->used,s->batch,s->used))return 0;
    s->used=0;
    if(!PO_NativeImmutableCommands_Admitted(s))return 0;
    PO_NativeDirectField result={s->command,21,s->wide?176-s->erase_start:0};
    *field=result;s->phase=2;return 1;
}
#ifdef __AVR__
_Static_assert(sizeof(PO_NativeImmutableCommands)==50 && sizeof(PO_NativeDirectRow)==11,"immutable command ABI");
_Static_assert(offsetof(PO_NativeImmutableCommands,owner)==23 && offsetof(PO_NativeImmutableCommands,epoch)==41 &&
    offsetof(PO_NativeImmutableCommands,previous)==17 && offsetof(PO_NativeImmutableCommands,used)==45,"immutable emitter ABI");
#endif
