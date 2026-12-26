#pragma once
#include <uzebox.h>
#define PO_PACKED_BYTES 816
/* Retain zero page, gameplay page $300, and VM workspace $4D0..$5FF. */
static inline u16 PO_PackedIndex(u16 a) {
#if PO_ROM_MAC_MOTION
    if(a==0x410)return 0x62;
#endif
    if(a<0x100) return a;
    if(a>=0x300 && a<0x400) return a-0x200;
    if(a>=0x4D0 && a<0x600) return a-0x2D0;
    return 65535;
}
#ifdef __AVR__
/* Keep the body visible to LTO so callers retain precise clobber information. */
#define PO_PACKED_MAP \
 "tst %B[a]\n\tbreq 2f\n\t" \
 "cpi %B[a],3\n\tbreq 1f\n\t" \
 "cpi %B[a],5\n\tbreq 0f\n\t" \
 "cpi %B[a],4\n\tbrne 3f\n\t" \
 "cpi %A[a],208\n\tbrlo 3f\n\t" \
 "0: subi %A[a],208\n\tsbci %B[a],2\n\trjmp 2f\n\t" \
 "1: subi %B[a],2\n\t" \
 "2: add %A[p],%A[a]\n\tadc %B[p],%B[a]\n\t"
static __attribute__((noinline)) u8 PO_PackedRead(u8 *ram,u16 a) {
#if PO_ROM_MAC_MOTION
    if(a==0x410)a=0x62;
#endif
    u8 result;
    __asm__(PO_PACKED_MAP
      "ld %[v],Z\n\trjmp 4f\n\t3: clr %[v]\n\t4:"
      : [v] "=r"(result), [p] "+&z"(ram), [a] "+&d"(a)
      : [mem] "m"(*(const u8 (*)[PO_PACKED_BYTES])ram) : "cc");
    return result;
}
static __attribute__((noinline)) void PO_PackedWrite(u8 *ram,u16 a,u8 v) {
#if PO_ROM_MAC_MOTION
    if(a==0x410)a=0x62;
#endif
    __asm__ __volatile__(PO_PACKED_MAP "st Z,%[v]\n\t3:"
      : [p] "+&z"(ram), [a] "+&d"(a), [mem] "+m"(*(u8 (*)[PO_PACKED_BYTES])ram)
      : [v] "r"(v) : "cc");
}
#undef PO_PACKED_MAP
#else
static __attribute__((noinline)) u8 PO_PackedRead(u8 *ram,u16 a) {
    u16 i=PO_PackedIndex(a);return i<PO_PACKED_BYTES?ram[i]:0;
}
static __attribute__((noinline)) void PO_PackedWrite(u8 *ram,u16 a,u8 v) {
    u16 i=PO_PackedIndex(a);if(i<PO_PACKED_BYTES)ram[i]=v;
}
#endif
u8 PO_TableByte(const void *p);
u16 PO_TableWord(const void *p);
void *PO_TableCopy(void *dst,const void *src,u16 n);
void PO_TableReset(void);
