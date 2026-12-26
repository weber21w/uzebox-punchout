/* Pair-specific link adapter. Never link alongside the original cache C
 * implementation. Every pointer must name the cache first member of an
 * initialized42-byte Pair, not a standalone20-byte cache. */
#include "PunchOutNativeSourcePair.h"
u8 PO_NativeSourceCache_Init(PO_NativeSourceCache *s,u8 *w,PO_NativeDirectRecords *r){return PO_NativeSourcePair_Init((PO_NativeSourcePair*)s,w,r);}
u8 PO_NativeSourceCache_Begin(PO_NativeSourceCache *s){return PO_NativeSourcePair_Begin((PO_NativeSourcePair*)s);}
u8 PO_NativeSourceCache_Probe(PO_NativeSourceCache *s,u32 id,u32 *to){return PO_NativeSourcePair_Probe((PO_NativeSourcePair*)s,id,to);}
u8 PO_NativeSourceCache_Protect(PO_NativeSourceCache *s,u32 id){return PO_NativeSourcePair_Protect((PO_NativeSourcePair*)s,id);}
u8 PO_NativeSourceCache_Seal(PO_NativeSourceCache *s){return PO_NativeSourcePair_Seal((PO_NativeSourcePair*)s);}
u8 PO_NativeSourceCache_Get(PO_NativeSourceCache *s,u32 id,u32 *to){return PO_NativeSourcePair_Get((PO_NativeSourcePair*)s,id,to);}
u8 PO_NativeSourceCache_Ready(PO_NativeSourceCache *s){return PO_NativeSourcePair_Ready((PO_NativeSourcePair*)s);}
