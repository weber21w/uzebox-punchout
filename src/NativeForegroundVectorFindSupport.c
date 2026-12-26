/* Checked IO and atomic decode boundary shared by the assembly FG62 matcher.
 * Matching, key validation and hashing are in NativeForegroundVectorFind.s.
 * These adapters retain the C reference's epoch/failure semantics. */
#include "PunchOutNativeForegroundVector.h"
#include "PunchOutNativeRowStorage.h"

static u8 epoch(void){
    __asm__ __volatile__("":::"memory");
    u8 value=PO_NativeRowStorage_Epoch();
    __asm__ __volatile__("":::"memory");
    return value;
}
static u8 fail(PO_NativeForegroundIndex *s,u8 error){s->error=error;return 0;}
u8 PO_NativeForegroundVector_ReadChecked(PO_NativeForegroundIndex *s,u16 at,u8 *to,u8 n){
    if(!n || at>=s->size || n>s->size-at)return fail(s,PO_FOREGROUND_INDEX_FORMAT);
    u32 physical=s->address+at;
    if(physical>=131072UL || physical+n>131072UL || (u32)(u16)physical+n>65536UL)
        return fail(s,PO_FOREGROUND_INDEX_FORMAT);
    if(s->source_epoch!=epoch())return fail(s,PO_FOREGROUND_INDEX_INTERRUPTED);
    u8 ok=PO_NativeRowStorage_ReadPhysical(physical,to,n);
    if(s->source_epoch!=epoch())return fail(s,PO_FOREGROUND_INDEX_INTERRUPTED);
    return ok?1:fail(s,PO_FOREGROUND_INDEX_IO);
}
u8 PO_NativeForegroundVector_FinishChecked(PO_NativeForegroundIndex *s,const u8 *key,
    u16 at,PO_NativeForegroundSelection *to){
    u8 raw[28];
    if(at<s->vectors || !PO_NativeForegroundVector_ReadChecked(s,at,raw,1))
        return fail(s,s->error?s->error:PO_FOREGROUND_INDEX_FORMAT);
    u8 n=raw[0];
    if(n<4 || n>27 || !PO_NativeForegroundVector_ReadChecked(s,at+1,raw,n))
        return fail(s,s->error?s->error:PO_FOREGROUND_INDEX_FORMAT);
    PO_NativeForegroundSelection value[8];
    u8 valid=PO_NativeForegroundVector_Decode(s,key,raw,n,value);
    if(s->source_epoch!=epoch())return fail(s,PO_FOREGROUND_INDEX_INTERRUPTED);
    if(!valid)return 0;
    for(u8 i=0;i<8;++i)to[i]=value[i];
    return valid;
}
