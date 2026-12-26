#pragma once
#include <uzebox.h>
#define PO_PACKED_BYTES 816
/* Retain zero page, gameplay page $300, and VM workspace $4D0..$5FF. */
static inline __attribute__((always_inline)) u16 PO_PackedIndex(u16 a) {
    if(a<0x100) return a;
    if(a>=0x300 && a<0x400) return a-0x200;
    if(a>=0x4D0 && a<0x600) return a-0x2D0;
    return 65535;
}
u8 PO_PackedReadDyn(u8 *ram,u16 a);
void PO_PackedWriteDyn(u8 *ram,u16 a,u8 v);
static inline __attribute__((always_inline)) u8 PO_PackedRead(u8 *ram,u16 a) {
    if(__builtin_constant_p(a)) {
        u16 i=PO_PackedIndex(a);
        return i<PO_PACKED_BYTES?ram[i]:0;
    }
    return PO_PackedReadDyn(ram,a);
}
static inline __attribute__((always_inline)) void PO_PackedWrite(u8 *ram,u16 a,u8 v) {
    if(__builtin_constant_p(a)) {
        u16 i=PO_PackedIndex(a);
        if(i<PO_PACKED_BYTES)ram[i]=v;
        return;
    }
    PO_PackedWriteDyn(ram,a,v);
}
u8 PO_TableByte(const void *p);
u16 PO_TableWord(const void *p);
void *PO_TableCopy(void *dst,const void *src,u16 n);
void PO_TableReset(void);
