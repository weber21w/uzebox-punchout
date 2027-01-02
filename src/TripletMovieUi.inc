/* Resident entrances driven by the original campaign state. Include after the
 * ordinary scene controller and native resident fight loader. */
#ifdef TMI_SINGLE_MAP
#define TMI_MAGIC 0x38494d54UL
#else
#define TMI_MAGIC 0x36494d54UL
#endif
#ifndef tm_clock
#define tm_clock ((uint8_t*)&po_storage+520)
#endif
#define tm_hdr_mark ((uint8_t*)&po_storage+524)
#define tm_end_mark ((uint8_t*)&po_storage+529)
#define tm_core_ready po_buffer_ready
extern uint8_t po_triplet_mutable;

static void __attribute__((noinline)) fs_mark(void *d,const void *s){memcpy(d,s,5);}
static void movie_clock(void){
    uint8_t *clock=core.ram+0x100,s=tm_clock[1],t=0;
    while(s>=10){s-=10;++t;}
    clock[2]=tm_clock[0];clock[4]=t;clock[5]=s;
    clock[6]=tm_clock[2];clock[7]=tm_clock[3];
    core.clock_min=tm_clock[0];core.clock_sec=tm_clock[1];core.clock_frame=tm_clock[2];
}
extern uint8_t FS_Init_PunchOut(void);
static uint8_t fs_cache[sizeof(fs)] UI_STORAGE;
static void __attribute__((noinline)) movie_fs_init(void){
    if(fs_cache[3]){memcpy(&fs,fs_cache,sizeof(fs));return;}
    memset(&fs,0,sizeof(fs));
    fs.bufp=sector;
    SetRenderingParameters(16,232);
    {uint8_t error=FS_Init_PunchOut();if(error)fail(error);}
    SetRenderingParameters(16,0);
    memcpy(fs_cache,&fs,sizeof(fs));
}
static void movie_prime(void){
    triplet_fight_assets();
    if(po_resume)core.round_flow.timer=0;
    core.input_now=PO_INPUT_START;core.input_pressed=0;
    /* Stash live core in Bank-1 PO_T3_CROWD_BACK (unused by movies and untouched by
     * frame-0 prepare() since all 14 fighters start below crowd y=80), leaving the
     * 128 KiB movie snapshot 100% clean so zero data sectors need reloading! */
    tm_write(1,(uint16_t)PO_T3_CROWD_BACK,&core,sizeof(core));
    if(po_resume)PO_Frame(&core,0);
    movie_clock();
    po_command_front=(uint16_t)PO_T3_COMMAND_BACK;triplet_fight_picture();
    tm_read(1,(uint16_t)PO_T3_CROWD_BACK,&core,sizeof(core));PO_TableReset();
    uint8_t prof=CW->profile;crowd_init();CW->profile=prof;
    tm_core_ready=!po_resume;po_resume=0;
}
static void movie_load(uint8_t index){
    uint8_t later=(uint8_t)(index-82)>=14;
    PO_AudioStop();load_begin();
    resource_open(index);
    if(later){
        sd_skip(word(sector+288));sd_read();
    }
    fs_mark(tm_hdr_mark,&fs.cclus);
    sd_skip(2);sd_read();
    resource_load(256,3);
    fs_mark(tm_end_mark,&fs.cclus);
    tm_read(0,11764,sector,40);
    tm_maps=word(sector+8);tm_maps_bank=sector[10];uint32_t audio=dword(sector+12);
    tm_fifo=word(sector+16);tm_fifo_bank=sector[18];
    tm_size=word(sector+20);uint32_t stream=dword(sector+22);memcpy(tm_clock,sector+28,4);
    /* The packager accepts only the normal (0) and Soda Pop (32) flags. */
#ifdef TMI_FLEX_MAP
    tm_batch=sector[35]&32?32:16;
#else
    tm_batch=sector[35]?32:16;
#endif
    /* Payloads are sector padded. Padding after tag 255 is never decoded. */
    tm_have=tm_size;tm_left=(stream-tm_size+511)>>9;
    tm_head=tm_cache_at=tm_cache_left=0;tm_state=tm_next_ready=0;
#ifdef TMI_FLEX_MAP
    tm_front=sector[35]&128;
#elif !defined(TMI_SINGLE_MAP)
    tm_front=0;
#endif
    po_resume=later;po_buffered=0;po_ticks=po_missed=po_movie_late=0;po_page=1;
    movie_prime();
    /* Restore fs (po_lines+384) which movie_prime's PO_TripletDecode (height*3>384) overwrites,
     * before reading the TAS tape or reloading the two movie palette sectors. */
    movie_fs_init();
    if(po_demo && !later){
        tas_load(po_opponent);
        tm_write(1,(uint16_t)PO_T3_CROWD_BACK,sector,512);
    }
    fs_mark(&fs.cclus,tm_hdr_mark);sd_read();memcpy(po_palette,sector+256,256);
    sd_next();sd_read();memcpy(po_palette+256,sector,512);
    fs_mark(&fs.cclus,tm_end_mark);sd_skip(tm_size>>9);
    tm_map();po_scene_palette=1;PO_AudioInit(audio);PO_AudioTrack(0);
    po_scene=index;po_scrolling=0;po_age=0;
    {uint16_t v=GetVsyncCounter();while(GetVsyncCounter()==v);}
    tm_start=GetVsyncCounter();po_loading=0;po_buffered=3;po_enabled=1;
    SetRenderingParameters(32,192);
    __asm__ __volatile__(".global po_movie_started\npo_movie_started:\nnop":::"memory");
#if CONTROLLERS_VSYNC_READ == 0
    uint8_t mv=po_epoch;ReadControllers();
#endif
    uint8_t sel=1;
    while(po_buffered==3){
#if CONTROLLERS_VSYNC_READ == 0
        if(po_epoch!=mv){mv=po_epoch;ReadControllers();}
#endif
        uint8_t s=ReadJoypad(0)&(po_demo?(BTN_SELECT|BTN_START):BTN_SELECT);
        if(s && !sel){show_scene(14);return;}
        sel=s;
        movie_step();PO_AudioService();
    }
}
static void movie_step(void){
    uint16_t age=GetVsyncCounter()-tm_start;
    if(tm_state>=2 && age>=tm_due && (!sync_phase || sync_pulse>=230)){
        if(age!=tm_due)++po_movie_late;
        if(tm_state==3){
            if(!tm_core_ready)fail(45);ClearVsyncFlag();
            uint8_t profile=CW->profile;
            crowd_read(0,(uint16_t)PO_T3_RGB,po_palette,768);
            CW->profile=255;crowd_publish_profile(profile);CW->profile=profile;
            crowd_cache_reset();
            po_scene=po_buffered=0;po_age=po_ticks=po_missed=0;po_page=1;
            SetRenderingParameters(31,192);
            if(po_demo){
                for(uint16_t a=0;a<512;a+=128){
                    crowd_read(1,(uint16_t)PO_T3_CROWD_BACK+a,po_triplet_crowd_hash,128);
                    crowd_write(0,PO_TAS_ADDR+a,po_triplet_crowd_hash,128);
                    crowd_read(1,CW_CLEAN+a,po_triplet_crowd_hash,128);
                    crowd_write(1,(uint16_t)PO_T3_CROWD_BACK+a,po_triplet_crowd_hash,128);
                }
                tas_begin();
            }else movie_clock();
            __asm__ __volatile__(".global po_movie_fight_ready\npo_movie_fight_ready:\nnop":::"memory");
            return;
        }
#ifdef TMI_FLEX_MAP
        tm_front^=(tm_front>>7)^1;
#elif !defined(TMI_SINGLE_MAP)
        tm_front^=1;
#endif
        tm_map();tm_state=0;
        __asm__ __volatile__(".global po_movie_commit\npo_movie_commit:\nnop":::"memory");
    }
    tm_prefetch();
    for(uint8_t patches=0;patches<tm_batch && tm_state<2;++patches)tm_decode();
    if(!tm_core_ready && !tm_left && tm_state==2 && tm_due>=age+2){
        PO_TableReset();PO_Frame(&core,0);tm_core_ready=1;
    }
}
