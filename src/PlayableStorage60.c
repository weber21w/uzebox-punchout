#include <spiram.h>
#include <avr/pgmspace.h>

extern volatile u8 po_opponent,po_error;
extern volatile u8 po_epoch;
#ifdef PO_SHARED_SCENE_READ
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
static __attribute__((always_inline)) inline u32 table_address(u16 page,u16 offset){
#ifdef __AVR__
    u32 address=page;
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

#ifdef __AVR__
#define PO_PACKED_MAP \
 "tst %B[a]\n\tbreq 2f\n\t" \
 "cpi %B[a],3\n\tbreq 1f\n\t" \
 "cpi %B[a],5\n\tbreq 0f\n\t" \
 "cpi %B[a],4\n\tbrne 3f\n\t" \
 "cpi %A[a],208\n\tbrlo 3f\n\t" \
 "0: subi %A[a],208\n\tsbci %B[a],2\n\trjmp 2f\n\t" \
 "1: subi %B[a],2\n\t" \
 "2: add %A[p],%A[a]\n\tadc %B[p],%B[a]\n\t"
__attribute__((noinline)) u8 PO_PackedReadDyn(u8 *ram,u16 a) {
    u8 result;
    __asm__(PO_PACKED_MAP
      "ld %[v],Z\n\trjmp 4f\n\t3: clr %[v]\n\t4:"
      : [v] "=r"(result), [p] "+&z"(ram), [a] "+&d"(a)
      : [mem] "m"(*(const u8 (*)[PO_PACKED_BYTES])ram) : "cc");
    return result;
}
__attribute__((noinline)) void PO_PackedWriteDyn(u8 *ram,u16 a,u8 v) {
    __asm__ __volatile__(PO_PACKED_MAP "st Z,%[v]\n\t3:"
      : [p] "+&z"(ram), [a] "+&d"(a), [mem] "+m"(*(u8 (*)[PO_PACKED_BYTES])ram)
      : [v] "r"(v) : "cc");
}
#undef PO_PACKED_MAP
#else
__attribute__((noinline)) u8 PO_PackedReadDyn(u8 *ram,u16 a) {
    u16 i=PO_PackedIndex(a);return i<PO_PACKED_BYTES?ram[i]:0;
}
__attribute__((noinline)) void PO_PackedWriteDyn(u8 *ram,u16 a,u8 v) {
    u16 i=PO_PackedIndex(a);if(i<PO_PACKED_BYTES)ram[i]=v;
}
#endif
