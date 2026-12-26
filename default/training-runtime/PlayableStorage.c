#include "PlayableStorage.h"
#include <spiram.h>
#include <avr/pgmspace.h>

extern volatile u8 po_opponent,po_error;
extern volatile u8 po_epoch;
#ifdef PO_SHARED_SCENE_READ
/* The crowd build already has an epoch-safe reader in TrainingRow.s. */
extern void scene_read(u32 address,void *to,u16 n);
#define TABLE_READ(address,to,n) scene_read((address),(to),(n))
#else
#define TABLE_READ(address,to,n) do { \
    u32 table_read_address=(address);u8 table_read_epoch; \
    do {table_read_epoch=po_epoch; \
        SpiRamReadInto(table_read_address>>16,table_read_address,(to),(n)); \
    } while(table_read_epoch!=po_epoch); \
} while(0)
#endif
static u16 lo,hi,base;
static u8 cached_match=255;
static u8 bytes[16],valid;
static u32 block;
/* A table entry encodes a 16-bit base in units of eight bytes. Even with
 * a full 16-bit offset the result is <=589815: its fourth byte stays zero.
 * Retain the four-byte cache key; three-byte C arithmetic bloats this caller. */
static __attribute__((always_inline)) inline u32 table_address(u16 page,u16 offset){
#ifdef __AVR__
    u32 address=page;
    /* The middle-byte terms occupy disjoint bit fields, so OR needs no carry. */
    __asm__(
        ".global po_table_address_begin\npo_table_address_begin:\n\t"
        "mul %B[out],%[eight]\n\tmov %C[out],r1\n\tmov %B[out],r0\n\t"
        "mul %A[out],%[eight]\n\tmov %A[out],r0\n\tor %B[out],r1\n\tclr r1\n\t"
        "add %A[out],%A[offset]\n\tadc %B[out],%B[offset]\n\tadc %C[out],r1\n\t"
        ".global po_table_address_end\npo_table_address_end:"
        : [out] "+&r"(address)
        : [offset] "r"(offset),[eight] "r"((u8)8)
        : "r0","r1","cc");
    return address;
#else
    return ((u32)page<<3)+offset;
#endif
}
void PO_TableReset(void){valid=0;cached_match=255;}
static u32 locate(u16 a) {
    if(cached_match==po_opponent && a>=lo && a<hi)return table_address(base,a-lo);
    u32 address;u16 m[3];
    TABLE_READ(32768UL+28,&address,4);
    for(;;){
        TABLE_READ(address,m,6);
        if(!m[1])break;
        if(a>=m[0] && a<m[1]){lo=m[0];hi=m[1];base=m[2];cached_match=po_opponent;return table_address(base,a-lo);}
        address+=6;
    }
    po_error=30;return 0;
}
u8 PO_TableByte(const void *p) {
    u32 a=locate((u16)p);
    u32 aligned=a&~15UL;
    if(!valid || block!=aligned){
        TABLE_READ(aligned,bytes,16);
        block=aligned;valid=1;
    }
    return bytes[(u8)a&15];
}
#ifdef __AVR__
/* Keep the source address on the stack while the first byte is fetched. Only
 * r28 must survive both calls; no interrupts are masked and r1 stays zero. */
__attribute__((naked)) u16 PO_TableWord(const void *p) {
    __asm__ __volatile__(
        "push r28\n\tpush r24\n\tpush r25\n\t"
        "call PO_TableByte\n\tmov r28,r24\n\t"
        "pop r25\n\tpop r24\n\tadiw r24,1\n\t"
        "call PO_TableByte\n\tmov r25,r24\n\tmov r24,r28\n\t"
        "pop r28\n\tret");
}
#else
u16 PO_TableWord(const void *p) {
    u16 a=(u16)p; return PO_TableByte((void*)a)|((u16)PO_TableByte((void*)(a+1))<<8);
}
#endif
void *PO_TableCopy(void *d,const void *s,u16 n) {
    u8 *out=d;const u8 *in=s;while(n--)*out++=PO_TableByte(in++);return d;
}
