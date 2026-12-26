/* Select instead of PunchOutNativeSourcePair.c with NativeSourcePairGet.s.
 * The cold lookup/pinning entry is assembly. Keep the independent C Get
 * reference for differential tests and the unchanged allocation/fill policy.
 */
#define PO_NativeSourcePair_Get PO_NativeSourcePair_GetReference
#include "PunchOutNativeSourcePair.c"
#undef PO_NativeSourcePair_Get
u8 __attribute__((noinline)) PO_NativeSourcePair_FillSlot(PO_NativeSourcePair *s,u16 id){return fill(s,id);}
