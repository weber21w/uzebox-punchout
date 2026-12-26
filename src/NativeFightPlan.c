#include <stdint.h>
#include "NativeFightPlan.h"
#include "TripletAssets.h"

static u16 word(const u8 *p){return p[0]|((u16)p[1]<<8);}
static u32 triple(const u8 *p){return word(p)|((u32)p[2]<<16);}
static u8 alias(const void *a,u16 n,const void *b,u16 m){
    uintptr_t x=(uintptr_t)a,y=(uintptr_t)b;
    return x<=y?y-x<n:x-y<m;
}
static u8 active(u8 epoch){
    __asm__ __volatile__("":::"memory");
    return PO_NativeSourceCache_IsOpen() && PO_NativeSourceCache_Epoch()==epoch;
}
static u8 fail(PO_NativeFightPlan *s,u8 error){s->error=error;s->phase=0;return 0;}
static u8 io(PO_NativeFightPlan *s,u32 at,u8 *data,u8 n,u8 write){
    if(!active(s->epoch))return fail(s,PO_FIGHT_PLAN_WINDOW);
    u8 ok=write?PO_NativeSourceCache_Write(at,data,n):PO_NativeSourceCache_Read(at,data,n);
    if(!active(s->epoch))return fail(s,PO_FIGHT_PLAN_WINDOW);
    return ok?1:fail(s,PO_FIGHT_PLAN_IO);
}

u8 PO_NativeFightPlan_Init(PO_NativeFightPlan *to,PO_NativeDirectCommands *commands,
    const PO_NativeForegroundRows *foreground,u8 buffer){
    if(!to || !commands || !commands->cache || !commands->cache->records ||
       !commands->cache->work || !commands->batch || !foreground || buffer>1 ||
       commands->capacity<10 || commands->capacity>250 || commands->capacity%10 ||
       commands->error || (commands->phase!=0 && commands->phase!=2 && commands->phase!=3) ||
       !PO_NativeForegroundRows_Ready(foreground))return 0;
    PO_NativeSourceCache *cache=commands->cache;
    if(alias(to,sizeof(*to),commands,sizeof(*commands)) ||
       alias(to,sizeof(*to),cache,sizeof(*cache)) ||
       alias(to,sizeof(*to),cache->records,sizeof(*cache->records)) ||
       alias(to,sizeof(*to),cache->work,448) ||
       alias(to,sizeof(*to),commands->batch,commands->capacity) ||
       alias(to,sizeof(*to),foreground,sizeof(*foreground)) ||
       alias(foreground,sizeof(*foreground),commands,sizeof(*commands)) ||
       alias(foreground,sizeof(*foreground),cache,sizeof(*cache)) ||
       alias(foreground,sizeof(*foreground),cache->records,sizeof(*cache->records)) ||
       alias(foreground,sizeof(*foreground),cache->work,448) ||
       alias(foreground,sizeof(*foreground),commands->batch,commands->capacity))return 0;
    PO_NativeFightPlan s={commands,foreground,buffer?commands->back:commands->front,
        PO_NativeSourceCache_Epoch(),0,0,0,0,commands->capacity-commands->capacity%9,buffer};
    u8 raw[30];
    if(!io(&s,PO_T3_EXTRA,raw,30,0))return 0;
    if(word(raw)!=0x4353 || word(raw+2)!=0x3735 || raw[4]!=cache->records->match ||
       raw[5]!=144 || raw[6]!=10 || raw[7] || word(raw+26)!=cache->records->rows ||
       raw[28]>1 || raw[29] || triple(raw+8)!=cache->pixels || triple(raw+11)!=cache->tags ||
       triple(raw+14)!=cache->zero || triple(raw+17)!=65536UL+commands->front ||
       triple(raw+20)!=65536UL+commands->back || triple(raw+23)!=foreground->address ||
       foreground->epoch!=s.epoch || !active(s.epoch))return 0;
    *to=s;return 1;
}

static u8 flush(PO_NativeFightPlan *s){
    if(!s->used)return 1;
    u16 end=(u16)s->rows*9;
    if(s->used>end || s->used%9 || end>PO_FIGHT_PLAN_BYTES)return fail(s,PO_FIGHT_PLAN_FORMAT);
    if(!io(s,65536UL+s->command+PO_FIGHT_PLAN_OFFSET+end-s->used,
           s->commands->batch,s->used,1))return 0;
    s->used=0;return 1;
}

static u8 visit(void *context,u8 y,u8 phase,PO_NativeDirectRow *row){
    PO_NativeFightPlan *s=context;
    if(s->phase!=3 || s->error || y!=(u8)(80+s->rows))return fail(s,PO_FIGHT_PLAN_PHASE);
    if(!phase){
        u8 raw[3];
        if(!io(s,s->foreground->address+(u16)s->rows*3,raw,3,0))return 0;
        row->id=word(raw);row->x=raw[2];return 1;
    }
    if(row->id>=s->commands->cache->records->rows || !row->a || row->a>=16384 || !row->b || row->b>=32768 ||
       row->x<16 || row->x>143)return fail(s,PO_FIGHT_PLAN_ROW);
    u8 *p=s->commands->batch+s->used;
    p[0]=row->id;p[1]=row->id>>8;p[2]=row->a;p[3]=row->a>>8;
    p[4]=row->b;p[5]=row->b>>8;p[6]=row->x;p[7]=row->ax;p[8]=row->bx;
    s->used+=9;++s->rows;
    return s->used==s->limit?flush(s):1;
}

u8 PO_NativeFightPlan_Stage(PO_NativeFightPlan *s,PO_NativeRowStorage *reader,
    const PO_NativeRowSource *source,u8 top,u8 tired,u8 *work,u16 capacity){
    if(!s)return 0;
    if(s->phase || s->error)return fail(s,PO_FIGHT_PLAN_PHASE);
    if(!reader || !source || !source->oam || !s->commands || !s->foreground ||
       !work || capacity<448 || work!=s->commands->cache->work ||
       s->limit!=s->commands->capacity-s->commands->capacity%9 || s->limit<9 ||
       reader->match!=source->match || source->match!=s->commands->cache->records->match ||
       alias(s,sizeof(*s),reader,sizeof(*reader)) || alias(s,sizeof(*s),source,sizeof(*source)) ||
       alias(s,sizeof(*s),source->oam,256) || alias(s,sizeof(*s),reader->cache,16) ||
       alias(source,sizeof(*source),work,448) || alias(source->oam,256,work,448) ||
       alias(s->commands->batch,s->commands->capacity,reader,sizeof(*reader)) ||
       alias(s->commands->batch,s->commands->capacity,reader->cache,16) ||
       alias(s->commands->batch,s->commands->capacity,source,sizeof(*source)) ||
       alias(s->commands->batch,s->commands->capacity,source->oam,256))return fail(s,PO_FIGHT_PLAN_FORMAT);
    if(!active(s->epoch) || !PO_NativeForegroundRows_Ready(s->foreground))return fail(s,PO_FIGHT_PLAN_WINDOW);
    s->phase=3;s->rows=0;s->used=0;
    if(!PO_NativeFightRows_Visit(reader,source,top,tired,work,capacity,visit,s)){
        return fail(s,s->error?s->error:active(s->epoch)?PO_FIGHT_PLAN_ROW:PO_FIGHT_PLAN_WINDOW);
    }
    if(s->rows!=144 || !flush(s) || !active(s->epoch))return fail(s,s->error?s->error:PO_FIGHT_PLAN_WINDOW);
    /* SourceCache_Begin will overwrite the sixteen cached metadata bytes at
     * work432..447. A later same-epoch field must not reuse their old tag. */
    reader->cache_valid=0;
    s->phase=1;return 1;
}

u8 PO_NativeFightPlan_Consume(PO_NativeFightPlan *s,u8 start,u8 wide,PO_NativeDirectField *to){
    if(!s || !to)return 0;
    if(s->phase!=1 || s->error || s->rows!=144 || s->used)return fail(s,PO_FIGHT_PLAN_PHASE);
    PO_NativeDirectCommands *commands=s->commands;
    if(alias(to,sizeof(*to),s,sizeof(*s)) || alias(to,sizeof(*to),commands,sizeof(*commands)) ||
       alias(to,sizeof(*to),commands->cache,sizeof(*commands->cache)) ||
       alias(to,sizeof(*to),commands->cache->records,sizeof(*commands->cache->records)) ||
       alias(to,sizeof(*to),commands->cache->work,448) ||
       alias(to,sizeof(*to),commands->batch,commands->capacity))return fail(s,PO_FIGHT_PLAN_FORMAT);
    if(!active(s->epoch))return fail(s,PO_FIGHT_PLAN_WINDOW);
    s->phase=0; /* A partial conversion may never be consumed a second time. */
    if(!PO_NativeDirectCommands_Begin(commands,s->buffer,start,wide) ||
       commands->command!=s->command || !active(s->epoch))return fail(s,PO_FIGHT_PLAN_COMMAND);
    for(u8 i=0;i<144;++i){
        u8 raw[9];PO_NativeDirectRow row;
        if(!io(s,65536UL+s->command+PO_FIGHT_PLAN_OFFSET+(u16)i*9,raw,9,0))return 0;
        row.id=word(raw);row.a=word(raw+2);row.b=word(raw+4);
        row.x=raw[6];row.ax=raw[7];row.bx=raw[8];
        if(!PO_NativeDirectCommands_Push(commands,&row) || !active(s->epoch))return fail(s,PO_FIGHT_PLAN_COMMAND);
    }
    PO_NativeDirectField field;
    if(!PO_NativeDirectCommands_Finish(commands,&field) || !active(s->epoch))return fail(s,PO_FIGHT_PLAN_COMMAND);
    *to=field;s->phase=2;return 1;
}
