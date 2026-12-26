/* Standalone TMI3 streaming/timing diagnostic. The final fight handoff is
 * deliberately not implemented here. All frame data comes from the UZE. */
#ifndef TMI_MAX_COMMITS
#define TMI_MAX_COMMITS 144
#endif
#ifndef TMI_PATCH_BATCH
#define TMI_PATCH_BATCH 16
#endif
volatile uint8_t crop_mode,crop_ready,crop_banks,tmi_error,tmi_done,tmi_late;
volatile uint16_t tmi_age,tmi_commit_count,tmi_commit_fields[TMI_MAX_COMMITS],tmi_sd_reads;
volatile uint16_t tmi_sd_deferrals,tmi_min_have=4096;
volatile uint16_t tmi_stream_end_age,tmi_live_min_have=4096;
volatile uint8_t tmi_ready_low[TMI_MAX_COMMITS];
static uint32_t tm_maps,tm_fifo,tm_left;
static uint16_t tm_head,tm_have,tm_size,tm_due,tm_start;
static uint16_t tm_cache_at,tm_cache_left;
static uint8_t tm_state,tm_front,tm_next_ready,tm_sd_epoch;
#ifdef TMI_STAGED_PALETTE
static uint32_t tm_palette;
static uint8_t tm_palette_dirty;
#endif
extern volatile uint8_t sync_phase,sync_pulse;

static void tm_fail(uint8_t code){tmi_error=code;fail(code);}
static void tm_read(uint32_t at,void *out,uint16_t n){
    uint8_t epoch;do{epoch=po_epoch;SpiRamReadInto(at>>16,at,out,n);}while(epoch!=po_epoch);
}
static void tm_write(uint32_t at,const void *in,uint16_t n){
    uint8_t epoch;do{epoch=po_epoch;SpiRamWriteFrom(at>>16,at,(void *)in,n);}while(epoch!=po_epoch);
}
static void tm_cache(uint16_t n){
    if(tm_cache_left<n){
        uint16_t take=tm_have<256?tm_have:256,first=tm_size-tm_head;if(first>take)first=take;
        tm_read(tm_fifo+tm_head,sector,first);
        if(first<take)tm_read(tm_fifo,sector+first,take-first);
        tm_cache_at=0;tm_cache_left=take;
    }
}
static void tm_peek(void *out,uint16_t n){tm_cache(n);memcpy(out,sector+tm_cache_at,n);}
static void tm_consume(uint16_t n){
    tm_head=(tm_head+n)&(tm_size-1);tm_have-=n;tm_cache_at+=n;tm_cache_left-=n;
}
static void tm_map(void){
#ifdef TMI_SINGLE_MAP
    tm_read(tm_maps,po_lines,384);
#elif defined(TMI_FLEX_MAP)
    tm_read(tm_maps+(uint16_t)(tm_front&1)*384,po_lines,384);
#else
    tm_read(tm_maps+(uint16_t)tm_front*384,po_lines,384);
#endif
    uint16_t pointer=word(po_lines);po_scene_bank=pointer>>15;po_scene_offset=pointer<<1;
}
static uint8_t tm_sd_window(void){
    uint8_t phase=sync_phase,pulse=sync_pulse;
    return !phase || pulse<=30 || pulse>=251;
}
static void tm_prefetch(void){
    if(!tm_left || tm_size-tm_have<512 || !tm_sd_window())return;
    if(tm_state>=2 && (int16_t)(tm_due-(GetVsyncCounter()-tm_start))<=0)return;
    /* Finish the hidden frame first when its bytes are already resident.
     * Eagerly topping up a nearly full FIFO steals its decode deadline. */
    if(tm_state<2 && tm_have>=512)return;
    /* The whole 192-row raster is an IRQ. Read SD only in its trailing
     * blank interval, with the card deselected before the next raster. */
    tm_sd_epoch=po_epoch;uint8_t epoch=po_epoch;
    __asm__ __volatile__(".global tmi_sd_begin\ntmi_sd_begin:":::"memory");
    if(!tm_next_ready){
        /* Ordinary sector increments are cheap. Cluster rollover performs
         * a bootloader FAT read, so reserve the longer trailing interval. */
        if((uint8_t)(fs.csec+1)==fs.csize){
            if(sync_phase!=1 || sync_pulse<20 || sync_pulse>30)return;
            tm_cache_left=0;
        }
        if(FS_Next_Sector(&fs))tm_fail(5);tm_next_ready=1;
        if(epoch!=po_epoch)tm_fail(43);
    }
    /* FAT rollover may itself read a sector. Give payload I/O a fresh
     * interval when that operation consumed most of this one. */
    if(!tm_sd_window()){++tmi_sd_deferrals;return;}
    __asm__ __volatile__(".global tmi_sd_payload_begin\ntmi_sd_payload_begin:":::"memory");
    tm_cache_left=0;if(FS_Read_Sector(&fs))tm_fail(4);
    if(epoch!=po_epoch)tm_fail(40);
    uint16_t n=tm_left<512?tm_left:512,tail=(tm_head+tm_have)&(tm_size-1),first=tm_size-tail;
    if(first>n)first=n;tm_write(tm_fifo+tail,sector,first);
    if(first<n)tm_write(tm_fifo,sector+first,n-first);
    if(epoch!=po_epoch)tm_fail(41);
    tm_have+=n;tm_left-=n;tm_next_ready=0;++tmi_sd_reads;
    if(!tm_left)tmi_stream_end_age=GetVsyncCounter()-tm_start;
    __asm__ __volatile__(".global tmi_sd_done\ntmi_sd_done:":::"memory");
}
static void tm_decode(void){
    if(tm_state==0){
        if(tm_have<2)return;
        uint8_t due[2];tm_peek(due,2);tm_due=word(due);tm_consume(2);tm_state=1;
    }
    if(tm_state!=1 || !tm_have)return;
    uint8_t header[6];tm_peek(header,tm_have<6?tm_have:6);uint8_t tag=header[0];
    if(!tag || tag==255){
        tm_consume(1);tm_state=tag==255?3:2;tmi_ready_low[tmi_commit_count]=GetVsyncCounter()-tm_start;return;
    }
    if(tm_have<4)return;
    if((tag&127)==82){
        if(tm_have<6)return;
        uint8_t n=header[3]&127;if(!n || n>80)tm_fail(44);
        uint32_t address=word(header+1)|((uint32_t)(tag>>7)<<16);
        uint32_t source=word(header+4)|((uint32_t)(header[3]>>7)<<16);tm_consume(6);
        uint8_t *copy=sector+256;tm_read(source,copy,n);tm_write(address,copy,n);return;
    }
    uint8_t n=tag==128?header[1]:tag&127,bytes=tag==128?4:3;
    if(tm_have<(uint16_t)n+bytes)return;
    uint32_t address=tag==128?0x800000UL|word(header+2):word(header+1)|((uint32_t)(tag>>7)<<16);
    tm_consume(bytes);
    tm_cache(n);const uint8_t *data=sector+tm_cache_at;tm_consume(n);
    if(address&0x800000UL){
        address&=0x7fffffUL;if(address+n>768)tm_fail(42);
#ifdef TMI_STAGED_PALETTE
        tm_write(tm_palette+address,data,n);tm_palette_dirty=1;
#else
        memcpy(po_palette+address,data,n);
#endif
    }
    else tm_write(address,data,n);
}

int main(void){
    mark_stack();SetUserPostVsyncCallback(PO_AudioVsync);SetRenderingParameters(16,232);
    PORTD|=_BV(PD6);DDRD|=_BV(PD6);crop_banks=SpiRamInitGetSize();if(crop_banks!=2)tm_fail(2);
    fs.bufp=sector;{uint8_t error=FS_Init(&fs);if(error)tm_fail(10+error);}
    SetRenderingParameters(16,0);FS_Select_Root(&fs);
    uint32_t cluster=FS_Find(&fs,0x504f,0x5241,0x5354,0x4552,0x555a,0x4500);
    if(!cluster)tm_fail(3);FS_Select_Cluster(&fs,cluster);
    for(uint8_t n=0;n<121;++n)if(FS_Next_Sector(&fs))tm_fail(5);
    if(FS_Read_Sector(&fs))tm_fail(4);if((dword(sector)&0xffffffUL)!=0x494d54UL || sector[3]<'3' || sector[3]>'8')tm_fail(6);
    memcpy(po_palette,sector+256,256);
    if(FS_Next_Sector(&fs) || FS_Read_Sector(&fs))tm_fail(4);memcpy(po_palette+256,sector,512);
    if(FS_Next_Sector(&fs) || FS_Read_Sector(&fs))tm_fail(4);resource_load(131072UL,0);
    tm_read(11764,sector,40);if((dword(sector)&0xffffffUL)!=0x494d54UL || word(sector+4)!=192)tm_fail(6);
    tm_maps=dword(sector+8);uint32_t audio=dword(sector+12);tm_fifo=dword(sector+16);
    tm_size=word(sector+20);uint32_t stream=dword(sector+22);
#ifdef TMI_STAGED_PALETTE
    tm_palette=dword(sector+35)&0xffffffUL;if(tm_palette>130304UL || !tm_palette)tm_fail(46);
#endif
    if((tm_size!=2048 && tm_size!=4096) || stream<tm_size)tm_fail(7);tm_have=tm_size;tm_left=stream-tm_size;
    for(uint8_t n=0;n<(tm_size>>9);++n)if(FS_Next_Sector(&fs))tm_fail(5);
    tm_map();po_scene_palette=1;PO_AudioInit(audio);PO_AudioTrack(0);
    __asm__ __volatile__(".global tmi_loaded\ntmi_loaded:":::"memory");
    {uint16_t v=GetVsyncCounter();while(GetVsyncCounter()==v);}
    tm_start=GetVsyncCounter();tm_sd_epoch=po_epoch;crop_mode=crop_ready=1;SetRenderingParameters(32,192);
    __asm__ __volatile__(".global tmi_started\ntmi_started:":::"memory");
    for(;;){
        tmi_age=GetVsyncCounter()-tm_start;
        if(tm_state>=2 && tmi_age>=tm_due &&
           (!sync_phase || sync_pulse>=230)
#ifdef TMI_STAGED_PALETTE
           && (!tm_palette_dirty || !sync_phase || sync_pulse>=242)
#endif
           ){
            if(tmi_age!=tm_due)++tmi_late;
            if(tm_state==3){
                tmi_done=1;
                __asm__ __volatile__(".global tmi_handoff\ntmi_handoff:":::"memory");
                for(;;){WaitVsync(1);PO_AudioService();}
            }
#ifdef TMI_STAGED_PALETTE
            if(tm_palette_dirty){tm_read(tm_palette,po_palette,768);tm_palette_dirty=0;}
#endif
#ifndef TMI_SINGLE_MAP
            tm_front^=1;
#endif
            tm_map();tmi_commit_fields[tmi_commit_count++]=tmi_age;tm_state=0;
            /* A real instruction keeps this diagnostic breakpoint inside
             * the commit branch instead of at the common loop join. */
            __asm__ __volatile__(".global tmi_commit\ntmi_commit:\nnop":::"memory");
        }
        tm_prefetch();PO_AudioService();
        /* Service a bounded batch while the sector cache is warm. Every
         * patch still checks FIFO availability, and a commit ends the batch. */
        for(uint8_t patches=0;patches<TMI_PATCH_BATCH && tm_state<2;++patches)tm_decode();
        if(tm_have<tmi_min_have)tmi_min_have=tm_have;
        if(tm_left && tm_have<tmi_live_min_have)tmi_live_min_have=tm_have;
    }
}
