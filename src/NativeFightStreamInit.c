/* Generated checked initializer only; no Stage or Consume linked. */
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

