/* Resident entrances driven by the original campaign state. Include after the
 * ordinary scene controller and native resident fight loader. */
#ifdef TMI_SINGLE_MAP
#define TMI_MAGIC 0x38494d54UL
#else
#define TMI_MAGIC 0x36494d54UL
#endif
#define tm_clock ((uint8_t*)&po_storage+520)
#define tm_core_ready po_buffer_ready
extern uint8_t po_triplet_mutable;

static void __attribute__((noinline)) movie_next_read(void){
    if(FS_Next_Sector(&fs) || FS_Read_Sector(&fs))fail(4);
}
static void movie_clock(void){
    uint8_t *clock=core.ram+0x100;
    clock[2]=tm_clock[0];clock[4]=tm_clock[1]/10;clock[5]=tm_clock[1]%10;
    clock[6]=tm_clock[2];clock[7]=tm_clock[3];
    core.clock_min=tm_clock[0];core.clock_sec=tm_clock[1];core.clock_frame=tm_clock[2];
}
static void movie_fs_init(void){
    memset(&fs,0,sizeof(fs));fs.bufp=sector;
    SetRenderingParameters(16,232);
    {uint8_t error=FS_Init(&fs);if(error)fail(10+error);}
    SetRenderingParameters(16,0);
}
static void movie_open(uint8_t index,uint8_t later){
    movie_fs_init();resource_open(index);
    if(later){
        uint16_t skip=word(sector+288);if(!skip)fail(7);
        while(skip--)if(FS_Next_Sector(&fs))fail(5);
        if(FS_Read_Sector(&fs))fail(4);
    }
    if(dword(sector)!=TMI_MAGIC)fail(6);
    memcpy(po_palette,sector+256,256);
    movie_next_read();
    memcpy(po_palette+256,sector,512);
}
static void movie_preserve(uint16_t block,uint16_t first,uint16_t bytes){
    uint16_t end=first+bytes,offset=first>block?first-block:0;
    if(offset>=512 || end<=block)return;
    uint16_t count=end-block;if(count>512)count=512;
    crowd_read(1,block+offset,sector+offset,count-offset);
}
static void movie_reload(void){
    movie_next_read();
    po_buffered=1;resource_load(131072UL,0);
}
static void movie_prime(void){
    triplet_fight_assets();
    if(po_resume)core.round_flow.timer=0;
    core.input_now=PO_INPUT_START;core.input_pressed=0;
    /* The FIFO is not needed until the second movie load. This preserves
     * the live campaign state instead of compiling a captured entry. */
    tm_write(tm_fifo_bank,tm_fifo,&core,sizeof(core));
    if(po_resume){PO_Frame(&core,0);movie_clock();}
    po_command_front=(uint16_t)PO_T3_COMMAND_BACK;triplet_fight_picture();
    tm_read(tm_fifo_bank,tm_fifo,&core,sizeof(core));PO_TableReset();
    tm_core_ready=!po_resume;po_resume=0;
}
static void movie_load(uint8_t index){
    uint8_t later=(uint8_t)(index-82)>=14;
    PO_AudioStop();SetRenderingParameters(16,0);po_enabled=0;po_loading=1;
    movie_open(index,later);
    movie_next_read();resource_load(131072UL,0);
    tm_read(0,11764,sector,40);if(dword(sector)!=TMI_MAGIC)fail(6);
    tm_maps=word(sector+8);tm_maps_bank=sector[10];uint32_t audio=dword(sector+12);
    tm_fifo=word(sector+16);tm_fifo_bank=sector[18];
    tm_size=word(sector+20);uint32_t stream=dword(sector+22);memcpy(tm_clock,sector+28,4);
    /* The packager accepts only the normal (0) and Soda Pop (32) flags. */
#ifdef TMI_FLEX_MAP
    tm_batch=sector[35]&32?32:16;
#else
    tm_batch=sector[35]?32:16;
#endif
    if((tm_size!=2048 && tm_size!=4096) || stream<tm_size)fail(7);
    /* Payloads are sector padded. Padding after tag 255 is never decoded. */
    tm_have=tm_size;tm_left=(stream-tm_size+511)>>9;
    tm_head=tm_cache_at=tm_cache_left=0;tm_state=tm_next_ready=0;
#ifdef TMI_FLEX_MAP
    tm_front=sector[35]&128;
#elif !defined(TMI_SINGLE_MAP)
    tm_front=0;
#endif
    po_resume=later;po_buffered=0;po_ticks=po_missed=po_movie_late=0;po_page=1;
    movie_prime();movie_open(index,later);movie_reload();
    for(uint8_t n=0;n<(tm_size>>9);++n)if(FS_Next_Sector(&fs))fail(5);
    tm_map();po_scene_palette=1;PO_AudioInit(audio);PO_AudioTrack(0);
    po_scene=index;po_scrolling=0;po_age=0;
    {uint16_t v=GetVsyncCounter();while(GetVsyncCounter()==v);}
    tm_start=GetVsyncCounter();po_loading=0;po_buffered=3;po_enabled=1;
    SetRenderingParameters(32,192);
    __asm__ __volatile__(".global po_movie_started\npo_movie_started:\nnop":::"memory");
#if CONTROLLERS_VSYNC_READ == 0
    uint8_t mv=po_epoch;
#endif
    while(po_buffered==3){
#if CONTROLLERS_VSYNC_READ == 0
        if(po_epoch!=mv){mv=po_epoch;ReadControllers();}
#endif
        if(ReadJoypad(0)&BTN_SELECT){show_scene(14);return;}
        movie_step();PO_AudioService();
    }
}
static void movie_step(void){
    uint16_t age=GetVsyncCounter()-tm_start;
    if(tm_state>=2 && age>=tm_due && (!sync_phase || sync_pulse>=230)){
        if(age!=tm_due)++po_movie_late;
        if(tm_state==3){
            if(!tm_core_ready)fail(45);ClearVsyncFlag();movie_clock();
            uint8_t profile=CW->profile;
            crowd_read(0,(uint16_t)PO_T3_RGB,po_palette,768);
            CW->profile=255;crowd_publish_profile(profile);CW->profile=profile;
            crowd_cache_reset();
            po_scene=po_buffered=0;po_age=po_ticks=po_missed=0;po_page=1;
            SetRenderingParameters(31,192);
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
