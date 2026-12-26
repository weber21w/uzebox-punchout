#include "NativeImmutableReuse.h"
#include "PunchOutNativeSourcePair.h"
static u8 fail(PO_NativeImmutableReuse *s,u8 why){s->error=why;s->phase=0;return 0;}
static u8 active(const PO_NativeImmutableReuse *s){return PO_NativeSourceCache_IsOpen() && s->epoch==PO_NativeSourceCache_Epoch() && s->owner<2 && PO_NativeSourcePair_Front()==s->owner;}
static u8 write(PO_NativeImmutableReuse *s,u16 offset,const u8 *p,u8 n){
    if(offset>=1520 || !n || n>1520-offset || s->buffer>1 || !s->catalog || s->catalog->ready!=1)return fail(s,1);
    if(s->phase!=2 || s->error)return fail(s,4);
    if(!active(s))return fail(s,3);
    u8 ok=PO_NativeSourceCache_Write(65536UL+s->catalog->command[s->buffer]+offset,p,n);
    if(!active(s))return fail(s,3);return ok?1:fail(s,2);
}
u8 PO_NativeImmutablePatch_Row(PO_NativeImmutableReuse *s,u8 y,const PO_NativeDirectRow *row){
    if(!s || !row)return 0;
    if(y<80 || y>=224 || !row->a || row->a>=16384 || !row->b || row->b>=32768 || row->x<16 || row->x>143 ||
       !(s->mask[(y-80)>>3]&(1<<((y-80)&7))))return fail(s,1);
    u32 at;if(!PO_NativeImmutableSources_Address(s->catalog,row->id,&at))return fail(s,1);
    u8 op[3]={at,at>>8,(row->x-16)|((at>>9)&128)};
    u8 actors[6]={row->a,row->a>>8,row->ax,row->b,row->b>>8,row->bx};
    u8 i=y-80;
    if(!write(s,(u16)(i?i-1:151)*10,op,3) || !write(s,(u16)i*10+3,actors,6))return 0;
    return 1;
}
