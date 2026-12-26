#include "NativeImmutableBatchPatch.h"
#include "PunchOutNativeSourcePair.h"
extern u8 PO_NativeImmutableCommands_Admitted(PO_NativeImmutableCommands*);
extern u8 PO_NativeImmutableCommands_Emit(PO_NativeImmutableCommands*,const u8*,u8,u16);
extern u8 PO_NativeImmutableCommands_Flush(PO_NativeImmutableCommands*,u16);
u8 PO_NativeImmutableBatchPatch_Fail(PO_NativeImmutableReuse *s,PO_NativeImmutableCommands *c,u8 error){
    s->error=c->error=error;s->phase=c->phase=0;return 0;
}
u8 PO_NativeImmutableBatchPatch_Window(PO_NativeImmutableReuse *s,PO_NativeImmutableCommands *c){
    if(c->epoch!=s->epoch || c->owner!=s->owner || c->buffer!=s->buffer || !PO_NativeImmutableCommands_Admitted(c))return PO_NativeImmutableBatchPatch_Fail(s,c,3);
    return 1;
}
u8 PO_NativeImmutableBatchPatch_Write(PO_NativeImmutableReuse *s,PO_NativeImmutableCommands *c,u16 offset,const u8 *p,u8 n){
    if(!n || offset>=1520 || n>1520-offset)return PO_NativeImmutableBatchPatch_Fail(s,c,1);
    if(!PO_NativeImmutableBatchPatch_Window(s,c))return 0;
    u8 ok=PO_NativeSourceCache_Write(65536UL+c->command+offset,p,n);
    if(!PO_NativeImmutableBatchPatch_Window(s,c))return 0;
    return ok?1:PO_NativeImmutableBatchPatch_Fail(s,c,2);
}
/* Portable row coordinator retained as the direct AVR comparison target. */
u8 PO_NativeImmutableBatchPatch_Row(PO_NativeImmutableReuse *s,PO_NativeImmutableCommands *c,u8 y,const PO_NativeDirectRow *row){
    if(!s || !c || !row)return 0;
    if(s->error || s->phase!=2 || c->error || c->phase!=1)return PO_NativeImmutableBatchPatch_Fail(s,c,4);
    if(!s->catalog || s->catalog!=c->sources || !c->batch || y<80 || y>=224 || !row->a || row->a>=16384 ||
       !row->b || row->b>=32768 || row->x<16 || row->x>143 || !(s->mask[(y-80)>>3]&(1<<((y-80)&7))) ||
       c->capacity<10 || c->capacity>90 || c->reserved[0]>1)return PO_NativeImmutableBatchPatch_Fail(s,c,1);
    u8 i=y-80;
    if(c->reserved[0]?(c->reserved[1]>=143 || i!=c->reserved[1]+1 || c->used>c->capacity-10):c->used!=0)return PO_NativeImmutableBatchPatch_Fail(s,c,1);
    if(!PO_NativeImmutableBatchPatch_Window(s,c))return 0;
    u32 at;if(!PO_NativeImmutableSources_Address(s->catalog,row->id,&at))return PO_NativeImmutableBatchPatch_Fail(s,c,1);
    u8 op[3]={at,at>>8,(row->x-16)|((at>>9)&128)};
    if(c->reserved[0]){
        if(!PO_NativeImmutableCommands_Emit(c,op,21,i-1))return PO_NativeImmutableBatchPatch_Fail(s,c,c->error?c->error:3);
    }else if(!PO_NativeImmutableBatchPatch_Write(s,c,(u16)(i?i-1:151)*10,op,3))return 0;
    c->previous[0]=row->a;c->previous[1]=row->a>>8;c->previous[2]=row->ax;
    c->previous[3]=row->b;c->previous[4]=row->b>>8;c->previous[5]=row->bx;
    c->reserved[1]=i;
    if(i<143 && (s->mask[(i+1)>>3]&(1<<((i+1)&7))))c->reserved[0]=1;
    else{
        if(c->used && !PO_NativeImmutableCommands_Flush(c,i-1))return PO_NativeImmutableBatchPatch_Fail(s,c,c->error?c->error:3);
        if(!PO_NativeImmutableBatchPatch_Write(s,c,(u16)i*10+3,c->previous,6))return 0;
        c->reserved[0]=0;
    }
    return PO_NativeImmutableBatchPatch_Window(s,c);
}
