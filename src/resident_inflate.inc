/* Byte-aligned LZ tokens. Host packer verifies every byte and in-place write. */
/* sector[0..255]: compressed input; sector[256..511]: scene consumer cache
 * or one-block read-ahead during non-windowed fight/common/ring expansion.
 * po_lines[0..255]: decoder output; po_lines[320..447]: framebuffer patch.
 * The history ring uses SPI bank 1 plus the consumed scene header/palette. Fight output begins at 32768.
 */
/* The 64-byte gap between decoder output and patch staging holds scene-only state. */
typedef struct __attribute__((may_alias)) {
    uint8_t po_flags;
    uint8_t po_flag_count;
    uint8_t po_fight_sectors;
    uint16_t po_remaining;
    uint16_t po_distance;
    uint16_t po_output;
    uint16_t po_window;
    uint16_t po_history;
    uint8_t po_bank;
    uint16_t po_fight;
    uint16_t po_stream_left;
    uint8_t po_ready;
    uint8_t po_inflate_index;
    uint8_t entry_clock[5];
} ResidentState;
_Static_assert(sizeof(ResidentState)==25 && __builtin_offsetof(ResidentState,po_window)==9,"resident scene scratch ABI");
_Static_assert(__builtin_offsetof(ResidentState,po_remaining)==3 &&
    __builtin_offsetof(ResidentState,po_output)==7 && __builtin_offsetof(ResidentState,po_history)==11 &&
    __builtin_offsetof(ResidentState,po_bank)==13 && __builtin_offsetof(ResidentState,po_ready)==18 &&
    __builtin_offsetof(ResidentState,po_inflate_index)==19,"assembly inflater initialization ABI");
#define RESIDENT_STATE ((ResidentState *)(po_lines+256))
#define po_flags (RESIDENT_STATE->po_flags)
#define po_flag_count (RESIDENT_STATE->po_flag_count)
#define po_fight_sectors (RESIDENT_STATE->po_fight_sectors)
#define po_remaining (RESIDENT_STATE->po_remaining)
#define po_distance (RESIDENT_STATE->po_distance)
#define po_output (RESIDENT_STATE->po_output)
#define po_window (RESIDENT_STATE->po_window)
#define po_history (RESIDENT_STATE->po_history)
#define po_bank (RESIDENT_STATE->po_bank)
#define po_fight (RESIDENT_STATE->po_fight)
#define po_stream_left (RESIDENT_STATE->po_stream_left)
#define po_ready (RESIDENT_STATE->po_ready)
#define po_inflate_index (RESIDENT_STATE->po_inflate_index)
/* The last five history pages reuse the header/palette, copied before prefetch.
 * Virtual offsets stay contiguous so match distance and wrap arithmetic agree. */
static uint16_t history_address(uint16_t address,uint8_t *bank){
    uint16_t split=po_history+po_window-1280;
    if(address>=split){*bank=po_scene_bank;address-=split;}
    return address;
}
static void inflate_block(void){
    for(uint16_t i=0;i<256;){
        if(!po_remaining){
            if(!po_flag_count){po_flags=anim_raw();po_flag_count=8;}
            uint8_t match=po_flags&1;po_flags>>=1;--po_flag_count;
            if(!match){po_lines[i++]=anim_raw();continue;}
            uint16_t token=anim_raw();token|=(uint16_t)anim_raw()<<8;
            po_distance=(token&16383)+1;po_remaining=(token>>14)+3;
            if(po_remaining==6)po_remaining+=anim_raw();
        }
        uint16_t n=256-i;if(n>po_remaining)n=po_remaining;
        if(po_distance<=256){
            po_remaining-=n;
#ifdef __AVR__
            /* Source wraps within the 256-byte output/history block, even
             * when po_lines is not page-aligned. Destination stays linear.
             * A zero byte counter means exactly 256 copies, never zero. */
            uint8_t *dst=po_lines+i,*src=po_lines+(uint8_t)(i-po_distance);
            uint8_t count=n,value;
            __asm__ __volatile__(
                ".global po_inflate_copy_begin\npo_inflate_copy_begin:\n\t"
                "0: ld %[v],Z+\n\tst X+,%[v]\n\t"
                "cpi r30,lo8(po_lines)\n\tbrne 1f\n\tdec r31\n\t"
                "1: dec %[n]\n\tbrne 0b\n\t"
                ".global po_inflate_copy_end\npo_inflate_copy_end:"
                : [dst] "+&x"(dst),[src] "+&z"(src),[n] "+&d"(count),[v] "=&r"(value),
                  [block] "+m"(*(uint8_t (*)[256])po_lines)
                : : "cc");
            i+=n;
#else
            do{po_lines[i]=po_lines[(uint8_t)(i-po_distance)];++i;}while(--n);
#endif
        }else{
            uint16_t position=po_output+i,address=position-po_distance;uint8_t bank=po_bank;
            if(po_window){if((uint16_t)(position-po_history)<po_distance)address+=po_window;address=history_address(address,&bank);}
            else if(position<po_distance)--bank;
            uint16_t edge=256-(uint8_t)address;if(n>edge)n=edge;
            uint8_t epoch;do{epoch=po_epoch;SpiRamReadInto(bank,address,po_lines+i,n);}while(epoch!=po_epoch);
            po_remaining-=n;i+=n;
        }
    }
    uint8_t bank=po_bank;uint16_t address=po_window?history_address(po_output,&bank):po_output;
    uint8_t epoch;do{epoch=po_epoch;SpiRamWriteFrom(bank,address,po_lines,256);}while(epoch!=po_epoch);
    po_output+=256;
    if(po_window){if(po_output==(uint16_t)(po_history+po_window))po_output=po_history;}
    else if(!po_output)++po_bank;
}
static void intro_prefetch(void){
    if(po_stream_left && po_ready<(po_window>>8)){inflate_block();--po_stream_left;++po_ready;}
}
static uint8_t inflate_byte(void){
    if(!po_inflate_index){
        if(!po_ready)intro_prefetch();--po_ready;
        uint8_t bank=po_scene_bank+1;uint16_t address=history_address(po_anim_start,&bank);
        scene_read(((uint32_t)bank<<16)+address,sector+256,256);
        po_anim_start+=256;if(po_anim_start==(uint16_t)(po_history+po_window))po_anim_start=po_history;
#ifdef PO_SHARED_SCENE_READ
    /* Rotate buffered streams to finish in the five header-history pages.
     * Once only those pages remain unread, every bank-3 history byte is dead.
     * Build the crowd while the remaining native entrance frames still play. */
        if(CW->pad && !po_stream_left && po_ready<6){crowd_init();CW->pad=0;}
#endif
    }
    return sector[256+po_inflate_index++];
}
#ifdef PO_SHARED_SCENE_READ
void inflate_start(uint16_t source,uint16_t history,uint16_t window) __attribute__((used,externally_visible));
#else
static void inflate_start(uint16_t source,uint16_t history,uint16_t window){
    po_anim_ahead=window?0:2;po_anim=source;if(!window)po_anim+=65536UL;po_ready=0;po_anim_start=history;po_inflate_index=po_anim_index=0;po_flag_count=0;po_remaining=0;po_output=po_history=history;po_bank=window?po_scene_bank+1:0;po_window=window;
    if(window)po_anim+=scene_base();
}
#endif
static void inflate_fight(void){
    inflate_start(po_fight,32768,0);po_anim+=scene_base();
    for(uint16_t n=(uint16_t)po_fight_sectors*2;n;--n)inflate_block();
}
