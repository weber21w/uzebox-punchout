#include "PunchOutNativeOAM.h"
#if PO_NATIVE_OAM_PACKED
#include "PlayableStorage.h"
#endif

typedef struct {
    u8 *ram,*oam;
    void *context;
    PO_ContactRead read;
    u16 remaining;
    u8 a,x,y,nz,carry,error;
} PO_OamCPU;

static inline __attribute__((always_inline)) u16 oam_ram_index(u16 address){
#if PO_NATIVE_OAM_PACKED
    return PO_PackedIndex(address);
#else
    return address;
#endif
}
static inline __attribute__((always_inline)) u8 oam_ram_read(PO_OamCPU *s,u16 address){
    u8 *r=s->ram;u16 index=oam_ram_index(address);
#if PO_NATIVE_OAM_PACKED
    if(index>=PO_PACKED_BYTES){s->error=3;return 0;}
#endif
    return r[index];
}
static inline __attribute__((always_inline)) void oam_ram_write(PO_OamCPU *s,u16 address,u8 value){
    u8 *r=s->ram;u16 index=oam_ram_index(address);
#if PO_NATIVE_OAM_PACKED
    if(index>=PO_PACKED_BYTES){s->error=3;return;}
#endif
    r[index]=value;
}

/* An absolute $02xx,X access can cross into $0300. Preserve that carry:
 * both possible RAM ranges are retained, and the full index is not u8.
 */
static u8 oam_index_read(PO_OamCPU *s,u8 base,u8 index){
    u8 *r=s->ram;u16 at=(u16)base+index;
    if(at<256)return s->oam[at];
#if PO_NATIVE_OAM_PACKED
    return r[at];
#else
    return r[512+at];
#endif
}
static void oam_index_write(PO_OamCPU *s,u8 base,u8 index,u8 value){
    u8 *r=s->ram;u16 at=(u16)base+index;
    if(at<256)s->oam[at]=value;
#if PO_NATIVE_OAM_PACKED
    else r[at]=value;
#else
    else r[512+at]=value;
#endif
}

static u8 oam_read(PO_OamCPU *s,u16 address){
    if(address<0x2000){
        address&=2047;
        if(address>=512 && address<768)return s->oam[address-512];
        return oam_ram_read(s,address);
    }
    if(address<0x8000){s->error=3;return 0;}
    return s->read(s->context,oam_ram_read(s,2),address);
}
static void oam_write(PO_OamCPU *s,u16 address,u8 value){
    if(address>=0x2000){s->error=3;return;}
    address&=2047;
    if(address>=512 && address<768)s->oam[address-512]=value;
    else oam_ram_write(s,address,value);
}
static u16 oam_pointer(PO_OamCPU *s,u8 index){
    return oam_ram_read(s,index)|((u16)oam_ram_read(s,(u8)(index+1))<<8);
}

#define OAM_CHECK() do{if(s->error)return;}while(0)
#define OAM_WATCH() do{if(!s->remaining--){s->error=2;return;}}while(0)
#include "PunchOutNativeOAM.inc"

u8 PO_NativeOAM_Update(u8 *ram,u16 size,u8 *oam,void *context,PO_ContactRead read){
    if(!ram || size<0x800 || !oam || !read)return 1;
    PO_OamCPU state={ram,oam,context,read,32768,0,0,0,0,0,0};
    oam_c890(&state,0);
    return state.error;
}
