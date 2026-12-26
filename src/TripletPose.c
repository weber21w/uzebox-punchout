/* Resident pose decoder for the triplet raster prototype.
 * Output is interleaved three-byte commands in po_lines, never palette pages.
 * Input uses the compositor's dead 64-byte background scratch; reader state
 * uses its dead 32-byte output scratch. Both survive the video interrupt.
 * A changed epoch invalidates all output and requires a complete retry.
 */
#include <stdint.h>
#include <spiram.h>
#include "TripletNativePose.h"

extern uint8_t po_lines[448];
extern uint8_t po_ring_lookup[];
extern volatile uint8_t po_epoch;

typedef struct __attribute__((packed,may_alias)) {
    uint32_t address;
    uint16_t left;
    uint8_t at,n,epoch,error;
} TripletReader;
_Static_assert(sizeof(TripletReader)==10,"triplet reader scratch ABI");
#define INPUT po_ring_lookup
#define STATE ((TripletReader *)(po_ring_lookup+288))

static uint8_t next_byte(void){
    TripletReader *s=STATE;
    if(s->at==s->n){
        if(!s->left){s->error=1;return 0;}
        uint8_t n=s->left<64?s->left:64;
        SpiRamReadInto(s->address>>16,s->address,INPUT,n);
        if(po_epoch!=s->epoch){s->error=1;return 0;}
        s->address+=n;s->left-=n;s->at=0;s->n=n;
    }
    return INPUT[s->at++];
}

uint8_t PO_TripletDecode(uint32_t address,uint16_t count,uint8_t height,uint8_t epoch){
    if(!height || height>149 || !count || count>448 || address+count>131072UL)return 0;
    TripletReader *s=STATE;
    s->address=address;s->left=count;s->at=s->n=s->error=0;s->epoch=epoch;
    uint8_t *plane=po_lines;
    for(uint8_t channel=0;channel<3;++channel,++plane){
        uint8_t i=0;
        uint8_t *dest=plane;
        while(i<height){
            uint8_t token=next_byte(),n=token;
            if(token&128)n=(token&127)+3;
            if(s->error || !n || n>height-i)return 0;
            if(token&128){
                uint8_t distance=next_byte();
                if(s->error || !distance || distance>i)return 0;
                uint8_t *from=dest-(uint16_t)distance*3;
                do{*dest=*from;dest+=3;from+=3;++i;}while(--n);
            }else{
                do{*dest=next_byte();dest+=3;++i;}while(--n);
                if(s->error)return 0;
            }
        }
        uint8_t total=0;
        dest=plane;
        for(i=0;i<height;++i){total+=*dest;*dest=total;dest+=3;}
    }
    return po_epoch==epoch && !s->left && s->at==s->n;
}

static uint8_t patch_pose(uint32_t address,uint16_t count,uint8_t height,uint8_t epoch){
    if(!height || height>149 || count<3 || count>448 || address+count>131072UL)return 0;
    TripletReader *s=STATE;
    s->address=address;s->left=count;s->at=s->n=s->error=0;s->epoch=epoch;
    for(;;){
        uint16_t offset=next_byte();offset|=(uint16_t)next_byte()<<8;
        uint8_t n=next_byte();
        if(s->error)return 0;
        if(offset==65535)return !n && !s->left && s->at==s->n && po_epoch==epoch;
        uint8_t mode=offset>>9;offset&=511;
        uint8_t stride=mode&2?3:1;
        if(mode>3 || !n || offset+(uint16_t)(n-1)*stride>=(uint16_t)height*3)return 0;
        uint8_t *to=po_lines+offset;
        if(mode&1){
            uint8_t delta=next_byte();if(s->error)return 0;
            do{*to+=delta;to+=stride;}while(--n);
        }else{
            do{*to=next_byte();to+=stride;if(s->error)return 0;}while(--n);
        }
    }
}

/* STATE occupies scratch288..297; header and path occupy298..305. They
 * survive video IRQs and do not overlap next_byte's 64-byte input buffer. */
#define NATIVE_HEADER (po_ring_lookup+298)
#define NATIVE_PATH (po_ring_lookup+302)
static uint8_t native_header(uint8_t pose,uint8_t epoch){
    SpiRamReadInto(0,32768+320+(uint16_t)pose*4,NATIVE_HEADER,4);
    return po_epoch==epoch;
}
static uint16_t native_word(uint8_t offset){
    return NATIVE_HEADER[offset]|((uint16_t)NATIVE_HEADER[offset+1]<<8);
}
uint8_t PO_TripletNativePose(uint32_t base,uint8_t pose,uint8_t height,uint8_t epoch){
    uint8_t depth=0;uint16_t token;
    if(pose>=48)return 0;
    for(;;){
        NATIVE_PATH[depth++]=pose;
        if(!native_header(pose,epoch))return 0;
        token=native_word(2);
        uint8_t parent=token>>9;
        if(!parent)break;
        /* Stable logical IDs need not follow parent order. The fixed path
         * bound rejects cycles/deeper chains before any decode or publish.
         */
        if(depth==4 || parent>48)return 0;
        pose=parent-1;
    }
    if(!PO_TripletDecode(base+native_word(0),token&511,height,epoch))return 0;
    while(--depth){
        pose=NATIVE_PATH[depth-1];
        if(!native_header(pose,epoch))return 0;
        if(!patch_pose(base+native_word(0),native_word(2)&511,height,epoch))return 0;
    }
    return po_epoch==epoch;
}
