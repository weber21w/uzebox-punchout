#include "PlayableStorage.h"
#include <spiram.h>
#include <avr/pgmspace.h>

extern volatile u8 po_opponent,po_error;
extern volatile u8 po_epoch;
#ifdef PO_PACKED_FIGHT_TABLES
extern void PO_ReadPackedFight(u32 address,void *to,u16 n);
#define TABLE_READ(address,to,n) PO_ReadPackedFight((address),(to),(n))
#elif defined(PO_SHARED_SCENE_READ)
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
#if PO_NATIVE_TILE_STORAGE
#include "PunchOutNativeTiles.h"
#include "PunchOutNativeTileStorage.h"
#include "PunchOutNativeGlyph.h"

u8 PO_NativeGlyph_Read(u16 offset){
    return PO_TableByte((const void *)(PO_NATIVE_GLYPH_VIRTUAL+offset));
}
void PO_NativeGlyph_ShadowRead(u8 index,u8 *to,u8 count){
    if((u16)index+count>PO_NATIVE_TILE_SHADOW_BYTES){po_error=32;return;}
    TABLE_READ(PO_NATIVE_TILE_SHADOW+index,to,count);
}

u8 PO_NativeTiles_Read(u16 address){
    u16 offset=address-PO_NATIVE_TILE_SOURCE;
    if(offset>=PO_NATIVE_TILE_BYTES){po_error=32;return 0;}
    return PO_TableByte((const void *)(PO_NATIVE_TILE_VIRTUAL+offset));
}
void PO_NativeTiles_Write(u16 address,u8 tile){
    u8 index=PO_NativeTiles_ShadowIndex(address),epoch;
    if(index==255){po_error=32;return;}
    do{
        epoch=po_epoch;
        SpiRamWriteU8(0,PO_NATIVE_TILE_SHADOW+index,tile);
    }while(epoch!=po_epoch);
}
#endif
static u16 lo,hi,base;
static u8 cached_match=255;
static u8 bytes[16],valid;
static u32 block;
#if PO_ROM_MAC_MOTION
#include "TripletAssets.h"
/* Native images reuse the former pose-cache pointer field for this sparse
 * 128-entry page map. Each entry is a physical 256-byte SPI page or FFFF. */
static u32 native_map;
#endif
/* A table entry encodes a 16-bit base in units of eight bytes. Even with
 * a full 16-bit offset the result is <=589815: its fourth byte stays zero.
 * Retain the four-byte cache key; three-byte C arithmetic bloats this caller. */
static __attribute__((always_inline)) inline u32 table_address(u16 page,u16 offset){
#if defined(__AVR__) && !defined(PO_PACKED_FIGHT_TABLES)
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
void PO_TableReset(void){
    valid=0;cached_match=255;
#if PO_ROM_MAC_MOTION
    TABLE_READ(PO_T3_EXTRA+321,&native_map,4);
#endif
}
static u32 locate(u16 a) {
    if(cached_match==po_opponent && a>=lo && a<hi)return table_address(base,a-lo);
#if PO_ROM_MAC_MOTION
    if(a>=0x8000){
        u16 page;
        TABLE_READ(native_map+(u16)((a>>8)-0x80)*2,&page,2);
        if(page>=512){po_error=31;return 0;}
        lo=a&0xFF00;hi=lo+256;base=page<<5;cached_match=po_opponent;
        return ((u32)page<<8)|(u8)a;
    }
#endif
#ifdef PO_PACKED_TABLE_DIRECTORY
    extern u8 PO_FindPackedTable(u16 address,u16 *entry);
    u16 address[3];
    if(PO_FindPackedTable(a,address)){
        lo=address[0];hi=address[1];base=address[2];cached_match=po_opponent;
        return table_address(base,a-lo);
    }
#else
    u32 address;u16 m[3];
    TABLE_READ(32768UL+28,&address,4);
    for(;;){
        TABLE_READ(address,m,6);
        if(!m[1])break;
        if(a>=m[0] && a<m[1]){lo=m[0];hi=m[1];base=m[2];cached_match=po_opponent;return table_address(base,a-lo);}
        address+=6;
    }
#endif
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
#if PO_ROM_MAC_MOTION
u8 PO_MacMotionRead(void *context,u8 bank,u16 address){
    (void)context;
    if(address>=0xA000){
        if(address>=0xC000){po_error=31;return 0;}
        address+=0x4000; /* Fixed bank $0D -> virtual E000..FFFF. */
    }else if(bank==11){
        if(address<0x9800){po_error=31;return 0;}
        address+=0x2800; /* Mac streams -> virtual C000..C7FF. */
    }else if(bank==7)address+=0x2000; /* Crowd -> virtual A000..BFFF. */
    return PO_TableByte((const void *)address);
}
#endif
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
