/* Screen resources replace SPI contents only while the fight is paused. */
volatile uint8_t po_scene,po_scene_palette,po_scene_bank;
static uint8_t po_spi_banks,po_fast_ready;
volatile uint16_t po_scene_offset;
volatile uint8_t po_mac_fade[4];
static uint8_t po_scrolling,po_transition_clock;
static uint8_t po_buffer_ready;
static uint32_t scene_base(void){return (uint32_t)po_scene_bank<<16;}
static uint8_t po_resume,po_next,po_losses,po_duration,po_wins,po_kos;
static void load_opponent(void);
static __uint24 po_anim;
static uint16_t po_anim_due,po_anim_start;
static uint8_t po_anim_index,po_anim_ahead;
static void anim_rewind(void){
    /* Training displays in bank 1 while retaining its source in bank 0.
     * Bank-2 ring scenes keep both their source and display in bank 2. */
    po_anim=po_anim_start;((uint8_t*)&po_anim)[2]=po_scene_bank&2;
    po_anim_index=po_anim_ahead=0;
}
static __attribute__((noinline)) void scene_read(uint32_t address,void *to,uint16_t n){
    uint8_t epoch;do{epoch=po_epoch;SpiRamReadInto(address>>16,address,to,n);}while(epoch!=po_epoch);
}
#ifdef PO_SHARED_SCENE_READ
void scene_payload(uint16_t source,void *to,uint8_t n) __attribute__((used,externally_visible));
#else
static void scene_payload(uint16_t source,void *to,uint8_t n){
    scene_read(((uint32_t)(po_scene_bank&2)<<16)|source,to,n);
}
#endif
uint8_t anim_raw(void) __attribute__((used,externally_visible));
uint8_t anim_raw(void){
    if(!po_anim_index){
        /* Resident fight expansion may approach its compressed input. During
         * this phase the scene consumer cache is free: retain one block ahead. */
        if(po_anim_ahead==2){scene_read(po_anim,sector,512);po_anim+=512;po_anim_ahead=1;}
        else{
            if(po_anim_ahead)memcpy(sector,sector+256,256);
            scene_read(po_anim,sector+(po_anim_ahead?256:0),256);po_anim+=256;
        }
    }
    return sector[po_anim_index++];
}
/* RESIDENT_INFLATER */
/* Both first-round and buffered later-round entrances use the same inflater. */
static uint8_t resident_intro(void){return (uint8_t)(po_scene-82)<14?1:po_buffered;}
static uint8_t anim_byte(void){return resident_intro()?inflate_byte():anim_raw();}
static uint16_t anim_word(void){uint16_t value=anim_byte();return value|((uint16_t)anim_byte()<<8);}
/* Copy a prepacked name strip; no font/palette work during scanout. */
static void title_choice(uint8_t line){
    uint16_t from=19968+(uint16_t)(line?14+po_lag_comp:po_opponent)*640;
    uint16_t to=1280+(uint16_t)(line?168:152)*80;
    for(uint16_t n=0;n<640;n+=128){
        scene_read(from+n,sector,128);
        uint8_t epoch;do{epoch=po_epoch;SpiRamWriteFrom(0,to+n,sector,128);}while(epoch!=po_epoch);
    }
}
/* Six prepacked digits update the current run's W-L/KO record. */
static void scene_record(void){
    SpiRamReadInto(po_scene_bank,0,sector,256);
    uint8_t y=sector[13];if(!y)return;
    uint8_t values[3]={po_wins,po_losses,po_kos};
    for(uint8_t i=0;i<6;++i){
        uint8_t value=values[i/2],digit=(i&1)?value%10:(value/10)%10;
        uint16_t to=1280+(uint16_t)y*80+sector[14]+(i/2)*9+(i&1)*3;
        for(uint8_t row=0;row<8;++row)SpiRamWriteFrom(po_scene_bank,to+(uint16_t)row*80,sector+16+digit*24+row*3,3);
    }
}
/* Result patches contain original-ROM pixels, including sprite overlap. */
static void result_patch(uint8_t slot){
    uint8_t command[5];scene_read(272+(uint16_t)slot*2,command,2);
    uint16_t at=word(command);
    for(;;){
        scene_read(at,command,5);at+=5;uint8_t n=command[2];if(!n)return;
        scene_read(word(command+3),po_lines+320,n);
        SpiRamWriteFrom(0,word(command),po_lines+320,n);
    }
}
static void result_record(uint8_t index){
    result_patch(po_opponent);
    if(index==16 || index==18)return;
    uint8_t seconds=180-core.clock_min*60-core.clock_sec;
    uint8_t sub=PO_RamRead8(&core,0x306)>>4;
    result_patch(14+seconds/60);result_patch(24+seconds%60);
    result_patch(84+(sub<7?sub:6));result_patch(91+core.round);
}
static void scene_wait(uint8_t fields){
    while(fields--){uint16_t v=GetVsyncCounter();while(GetVsyncCounter()==v);PO_AudioService();++po_transition_clock;}
}
static void fade_span(uint8_t *p,uint16_t n,uint8_t limit){
    uint8_t *map=core.ram+496;
#ifdef __AVR__
    /* Use an upper-register pair for the count; SBIW would force a saved Y
     * pair here. Both subtracts together retain the 16-bit zero-count guard.
     * Postincrement skips the explicit pointer step for unchanged colors;
     * the write path steps back before storing, then restores the pointer. */
    uint8_t color;
    __asm__ __volatile__(
        "rjmp 2f\n\t"
        "1: ld %[c],X+\n\tmov r30,%[c]\n\tldi r31,0\n\t"
        "subi r30,lo8(-(%[map]))\n\tsbci r31,hi8(-(%[map]))\n\tld %[c],Z\n\t"
        "cp %[c],%[limit]\n\tbrlo 3f\n\t"
        "subi %[c],16\n\tbrcc 4f\n\tldi %[c],15\n\t"
        "4: mov r30,%[c]\n\tldi r31,0\n\t"
        "subi r30,lo8(-(%[map]+256))\n\tsbci r31,hi8(-(%[map]+256))\n\t"
        "ld %[c],Z\n\tst -X,%[c]\n\t"
        "adiw r26,1\n\t3:\n\t2: subi %A[n],1\n\tsbci %B[n],0\n\tbrcc 1b"
        : [p] "+&x"(p),[n] "+&d"(n),[c] "=&d"(color)
        : [map] "i"(map),[limit] "r"(limit)
        : "r30","r31","cc","memory");
#else
    while(n--){uint8_t c=map[*p];if(c>=limit)*p=map[256+(c>=16?c-16:15)];++p;}
#endif
}
static void fade_swap(void){
    uint8_t *vm=core.ram+496,*cache=sector;uint16_t n=320;
    __asm__ __volatile__(
        "1: ld r18,X\n\tld r19,Z\n\tst X+,r19\n\tst Z+,r18\n\t"
        "sbiw %A[n],1\n\tbrne 1b"
        : "+&x"(vm),"+&z"(cache),[n] "+&w"(n)
        : : "r18","r19","cc","memory");
}
static void fade_out(void){
    if(po_scene)fade_swap();
    /* Combat is stopped: reuse the HUD transfer queue and VM workspace. */
    /* Rebuild the sparse inverse map from the 64 NES colors. */
    uint8_t *map=core.ram+496;
    memset(map,15,256);
    for(uint8_t i=63;i!=255;--i){
        uint8_t color=pgm_read_byte(po_fade_map+i);
        map[color]=i;map[256+i]=color;
    }
    map[0]=15;
    __asm__ __volatile__(".global po_fade_map_ready\npo_fade_map_ready:":::"memory");
    uint8_t limit=64;
    do{
        scene_wait(8-(po_transition_clock&7));limit-=16;
        fade_span(po_palette,po_scene?768:256,limit);
        if(!po_scene){
            uint8_t *p=(uint8_t *)((uint16_t)po_ring_palette<<8);
            fade_span(p,PO_RING_COLORS,limit);fade_span(p+144,PO_RING_COLORS,limit);fade_span(p+256,PO_RING_COLORS,limit);
            fade_span((uint8_t*)&po_blue,1,limit);memset(po_lines,po_blue,sizeof(po_lines));fade_span((uint8_t*)&po_mac_color,1,limit);fade_span((uint8_t*)po_mac_fade,4,limit);
        }
    }while(limit);
    scene_wait(16);
    if(po_scene)fade_swap();
}
static void show_scene(uint8_t index){
    uint8_t next_profile=(uint8_t)(po_scene-15)<4 && (uint8_t)(index-39)<14;
    uint8_t result_music=!po_scene && (uint8_t)(index-15)<4;
    uint8_t keep_music=result_music || (uint8_t)(po_scene-27)<12 && index==po_scene+1 && index<=38;
    if(keep_music)PO_AudioPause();else PO_AudioStop();
    SetRenderingParameters(16,0);po_enabled=0;po_loading=1;
    resource_open(index);
    if(po_buffered==2){
        uint16_t skip=word(sector+288);if(!skip)fail(7);
        while(skip--)if(FS_Next_Sector(&fs))fail(5);
        if(FS_Read_Sector(&fs))fail(4);++po_sd_reads;
    }
    if(memcmp(sector,"PSC2",4))fail(6);
    po_buffered=sector[260]=='D';po_buffer_ready=0;
#ifdef PO_SHARED_SCENE_READ
    CW->pad=po_buffered;
#endif
    uint32_t bytes=dword(sector+4);
    if(bytes<19968 || bytes>262144UL || (bytes&511))fail(7);
    uint16_t scene_audio=word(sector+8);po_next=sector[10];po_duration=sector[12];
    if((uint8_t)(index-15)<4)po_duration=sector[464+po_opponent];
    if(scene_audio && (scene_audio<19840 || scene_audio+32>=bytes))fail(7);
    po_anim_start=word(sector+256);
    uint16_t history=word(sector+258);po_fight=word(sector+(po_buffered?264:262));uint16_t window=word(sector+266);po_fight_sectors=sector[268];po_stream_left=word(sector+270);
    po_scene_bank=((uint8_t)(index-53)<43 && index!=81 && po_spi_banks>=4)?2:0;
    anim_rewind();
    po_fast_ready=po_buffered;
    resource_load(bytes,scene_base());
    if((uint8_t)(index-82)<14 && po_scene_bank){
        /* Separate banks preserve the intro while the complete fight is prepared. */
        inflate_fight();
        SpiRamReadInto(0,32768,sector,512);
        uint32_t ring=dword(sector+40),common=dword(sector+44);uint8_t blocks=sector[20];
        inflate_start(common,0,0);po_anim=common;while(blocks--)inflate_block();
        ring_init(ring,common);po_fast_ready=1;
        SpiRamReadInto(po_scene_bank,256,sector,256);
        po_anim_start=word(sector);anim_rewind();
        po_fight=word(sector+6);po_fight_sectors=sector[12];po_stream_left=word(sector+14);
    }
    if(index==14){po_losses=po_wins=po_kos=0;title_choice(0);title_choice(1);}
    scene_record();
    if((uint8_t)(index-15)<4)result_record(index);
    /* Three scene palette pages reuse the fight palette and first two command pages. */
    uint16_t palette=(uint16_t)po_palette;
    SpiRamReadInto(po_scene_bank,512,(uint8_t*)palette,768);po_scene_palette=palette>>8;
    po_scene=index;po_scene_offset=1280;po_scrolling=0;
    if(po_buffered){
        memset(ring_last,255,25);
        core.mac_hearts=20;core.clock_min=3;core.clock_sec=0;hud();
    }
    if(resident_intro() || po_buffered)scene_read(scene_base()+272,RESIDENT_STATE->entry_clock,5);
    if(resident_intro()){
        inflate_start(po_anim,history,window);
        if(po_buffered)po_anim_start=po_output=po_fight;
        while(po_stream_left && po_ready<(po_window>>8))intro_prefetch();
    }
    if(po_anim)po_anim_due=anim_word();
    if((uint8_t)(index-15)<4)po_anim_due=(uint16_t)po_duration<<6;
    if(result_music){PO_AudioRelocate(scene_audio);scene_wait(35);}
    else if(keep_music)PO_AudioResume();
    else if(scene_audio){PO_AudioInit(scene_base()+scene_audio);PO_AudioTrack(0);}
    if(next_profile)scene_wait(2);
    po_page=index==14?3:po_next==1?4:2;po_age=0;
    uint16_t v=GetVsyncCounter();while(GetVsyncCounter()==v);
    po_loading=0;po_enabled=1;SetRenderingParameters(16,232);
}

/* Scene successors live in SD headers; only game-state decisions need code. */
static void scene_start(void){
    if((uint8_t)(po_scene-39)<14 || po_next==8){
        if(!po_scrolling){po_scrolling=1;po_age=0;po_anim=0;po_scene_offset=1600;return;}
        fade_out();
    }else if((uint8_t)(po_scene-15)<4)fade_out();
    if(po_next==8){po_buffered=2;show_scene(po_scene);return;}
    uint8_t next=po_next;
    if(next<2){
        uint8_t entry[5];
#ifdef PO_COMPACT_HUD
        /* Every shipping fight-entry resource carries a native clock tail. */
        memcpy(entry,RESIDENT_STATE->entry_clock,4);
#else
        entry[4]=0;
        if(resident_intro() || po_buffered)memcpy(entry,RESIDENT_STATE->entry_clock,5);
#endif
        if(resident_intro() && !po_fast_ready)inflate_fight();
        if(next==1){po_resume=1;core.round_flow.timer=0;}
        load_opponent();po_page=1;core.input_now=PO_INPUT_START;
        if(po_buffered){core.input_pressed=0;PO_Frame(&core,0);}
#ifndef PO_COMPACT_HUD
        if(entry[4]==2)
#endif
        {
            uint8_t *clock=core.ram+0x100;
            clock[2]=entry[0];clock[4]=entry[1]/10;clock[5]=entry[1]%10;
            clock[6]=entry[2];clock[7]=entry[3];
            core.clock_min=entry[0];core.clock_sec=entry[1];core.clock_frame=entry[2];
            __asm__ __volatile__(".global po_round_clock_restored\npo_round_clock_restored:":::"memory");
        }
        if(po_buffered){position();hud();prepare();po_enabled=1;po_buffered=0;
            __asm__ __volatile__(".global po_round_handoff_ready\npo_round_handoff_ready:":::"memory");}
        return;
    }
    if(next==2){
        if(po_opponent==2)next=19;
        else if(po_opponent==6)next=20;
        else if(po_opponent==12)next=21;
        else if(po_opponent==13)next=27;
        else {++po_opponent;next=39+po_opponent;}
    }else if(next==3)next=po_losses>=3?26:39+po_opponent;
    else if(next==4)next=39+po_opponent;
    else if(next==5){++po_opponent;next=39+po_opponent;}
    else if(next==6)next=82+po_opponent;
    /* Title cards have command 7 so their profile successor is not routed back. */
    if(next==7)next=39+po_opponent;
    else if(next==41 || next==45 || next==51)next=110+(po_opponent==2?0:po_opponent==6?1:2);
    show_scene(next);
}

/* Reuse sector as a stream cache and po_lines as a span buffer during scenes. */
static void scene_animate(void){
    if(po_buffered){
        if(po_buffer_ready){
            if(po_age<po_anim_due)return;
            if(po_buffer_ready==2){po_buffer_ready=0;scene_start();return;}
            ((uint8_t*)&po_scene_offset)[1]^=64;
            po_buffer_ready=0;po_anim_due=anim_word();
        }
    }else if(po_age<po_anim_due)return;
    uint16_t previous=0;
    for(;;){
        uint16_t to;uint8_t n;
        if(resident_intro()){
            n=anim_byte();if(n==255){if(po_buffered){
#ifdef PO_SHARED_SCENE_READ
                /* Crowd presentation was prepared in the safe stream tail. */
#endif
                po_buffer_ready=2;
            }else scene_start();return;}
            if(!n){if(po_buffered){po_buffer_ready=1;return;}po_anim_due=anim_word();
                __asm__ __volatile__(".global po_intro_patch_done\npo_intro_patch_done:":::"memory");
                return;}
            to=previous+anim_word();previous=to+n;
            uint8_t i=0;
            while(i<n){
                po_lines[320+i++]=inflate_byte();
                uint8_t take=-po_inflate_index;if(take>n-i)take=n-i;
                memcpy(po_lines+320+i,sector+256+po_inflate_index,take);
                po_inflate_index+=take;i+=take;
            }
        }else{
        to=anim_word();
        if(to==65532){po_anim=0;return;}
        if(to==65534){scene_start();return;}
        if(to==65533){anim_rewind();po_age=0;po_anim_due=anim_word();return;}
        if(to==65535){po_anim_due=anim_word();return;}
        n=anim_byte();uint16_t from=anim_word();scene_payload(from,po_lines+320,n);
        }
        if(to&32768)memcpy((uint8_t*)((uint16_t)po_scene_palette<<8)+(to&32767),po_lines+320,n);
        else{if(po_buffered)to+=1280;uint8_t epoch;do{epoch=po_epoch;SpiRamWriteFrom(po_scene_bank,to,po_lines+320,n);}while(epoch!=po_epoch);}
    }
}

