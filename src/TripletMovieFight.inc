/* Development bridge from an SD entrance to the complete resident backend.
 * The compiled entry fixture isolates the renderer transition. The native
 * campaign must eventually supply this state instead. */
static uint8_t tm_clock[4] TMI_STORAGE;
volatile uint16_t bridge_live_field TMI_STORAGE;
static uint8_t bridge_prepared TMI_STORAGE;
volatile uint16_t bridge_prepared_field TMI_STORAGE;
extern uint8_t po_triplet_mutable;

static void bridge_clock(void){
    uint8_t *clock=core.ram+0x100;
    clock[2]=tm_clock[0];clock[4]=tm_clock[1]/10;clock[5]=tm_clock[1]%10;
    clock[6]=tm_clock[2];clock[7]=tm_clock[3];
    core.clock_min=tm_clock[0];core.clock_sec=tm_clock[1];core.clock_frame=tm_clock[2];
}
static void bridge_fight_init(void){
    crowd_read(0,(uint16_t)PO_T3_HEADER,sector,512);
    poses=word(sector+10);height=sector[12];ymin=sector[13];ybase=sector[14];
    xmin=sector[16];xmax=sector[17];dummy=dword(sector+24);descriptor_base=dword(sector+32);
    po_blue=sector[48];memcpy((uint8_t*)&po_storage+588,sector+48,6);
    crowd_read(0,(uint16_t)PO_T3_RGB,po_palette,768);
    po_triplet_mutable=SpiRamReadU8(0,(uint16_t)PO_T3_EXTRA+320);
    crowd_read(0,(uint16_t)PO_T3_EXTRA+329,po_triplet_inverse,64);
    po_ring_base=0;po_ring_palette=(uint16_t)po_ring_lookup>>8;
    po_mac_fade[0]=114;po_mac_fade[1]=183;po_mac_fade[2]=23;po_mac_fade[3]=255;
    crowd_load();crowd_init();crowd_cache_reset();PO_TableReset();
    bridge_restore_entry();PO_Frame(&core,0);bridge_clock();
    cached_pose=255;po_command_front=(uint16_t)PO_T3_COMMAND_BACK;
    po_pose=po_mac=po_mac_x=po_mac_y=po_mac_color=0;po_x=po_y=0;
    memset(ring_last,255,25);position();hud();prepare();
    /* Recreate the entry state for its one real update in the retired SD
     * tail. Its clock and prepared graphics publish on the handoff field. */
    bridge_restore_entry();po_ticks=po_missed=0;
}
static void bridge_prefix(void){
    memset(&fs,0,sizeof(fs));fs.bufp=sector;
    SetRenderingParameters(16,232);
    {uint8_t error=FS_Init(&fs);if(error)tm_fail(10+error);}
    SetRenderingParameters(16,0);FS_Select_Root(&fs);
    uint32_t cluster=FS_Find(&fs,0x504f,0x5241,0x5354,0x4552,0x555a,0x4500);
    if(!cluster)tm_fail(3);FS_Select_Cluster(&fs,cluster);
    for(uint8_t n=0;n<121;++n)if(FS_Next_Sector(&fs))tm_fail(5);
    if(FS_Read_Sector(&fs))tm_fail(4);memcpy(po_palette,sector+256,256);
    if(FS_Next_Sector(&fs) || FS_Read_Sector(&fs))tm_fail(4);memcpy(po_palette+256,sector,512);
}
static void bridge_preserve(uint32_t block,uint32_t first,uint16_t bytes){
    uint32_t end=first+bytes,limit=block+512;
    if(first>=limit || end<=block)return;
    if(first<block)first=block;if(end>limit)end=limit;
    tm_read(first,sector+(uint16_t)(first-block),end-first);
}
static void bridge_reload(void){
    if(FS_Next_Sector(&fs) || FS_Read_Sector(&fs))tm_fail(4);
    for(uint32_t at=0;at<131072UL;at+=512){
        bridge_preserve(at,65536UL,1280);
        bridge_preserve(at,PO_T3_CROWD_FRONT,6272);
        bridge_preserve(at,PO_T3_POSE_CACHE,448);
        tm_write(at,sector,512);
        if(at!=130560UL && (FS_Next_Sector(&fs) || FS_Read_Sector(&fs)))tm_fail(4);
    }
}
static void bridge_play(void){
    __asm__ __volatile__(".global bridge_handoff_begin\nbridge_handoff_begin:\nnop":::"memory");
    if(!bridge_prepared)tm_fail(45);bridge_clock();
    __asm__ __volatile__(".global bridge_core_ready\nbridge_core_ready:\nnop":::"memory");
    uint8_t profile=CW->profile;
    crowd_read(0,(uint16_t)PO_T3_RGB,po_palette,768);
    CW->profile=255;crowd_publish_profile(profile);CW->profile=profile;
    crowd_cache_reset();PO_AudioInit(24576);PO_AudioTrack(0);
    po_scene=0;SetRenderingParameters(31,192);
    bridge_live_field=GetVsyncCounter()-tm_start;
    __asm__ __volatile__(".global bridge_fight_ready\nbridge_fight_ready:\nnop":::"memory");
    uint8_t last=po_epoch;
    for(;;){
        ClearVsyncFlag();triplet_update(buttons(ReadJoypad(0)));
        uint8_t fields=po_epoch-last;last=po_epoch;
        if(fields>1)po_missed+=fields-1;
        __asm__ __volatile__(".global bridge_update_done\nbridge_update_done:\nnop":::"memory");
        if(core.round_flow.phase==PO_ROUND_FLOW_PHASE_FIGHT_OVER)
            for(;;){WaitVsync(1);PO_AudioService();}
    }
}
int main(void){
    extern uint8_t __triplet_ui_start,__triplet_ui_end;
    memset(&__triplet_ui_start,0,(uint16_t)&__triplet_ui_end-(uint16_t)&__triplet_ui_start);
    mark_stack();SetUserPostVsyncCallback(PO_AudioVsync);SetRenderingParameters(16,0);
    PORTD|=_BV(PD6);DDRD|=_BV(PD6);po_spi_banks=SpiRamInitGetSize();if(po_spi_banks!=2)tm_fail(2);
    bridge_prefix();
    if(FS_Next_Sector(&fs) || FS_Read_Sector(&fs))tm_fail(4);resource_load(131072UL,0);
    tm_read(11764,sector,40);if(dword(sector)!=0x36494d54UL)tm_fail(6);
    tm_maps=dword(sector+8);uint32_t audio=dword(sector+12);tm_fifo=dword(sector+16);
    tm_size=word(sector+20);uint32_t stream=dword(sector+22);memcpy(tm_clock,sector+28,4);
    tm_have=tm_size;tm_left=stream-tm_size;po_opponent=11;
    bridge_fight_init();bridge_prefix();bridge_reload();
    for(uint8_t n=0;n<8;++n)if(FS_Next_Sector(&fs))tm_fail(5);
    tm_map();po_scene_palette=1;PO_AudioInit(audio);PO_AudioTrack(0);
    __asm__ __volatile__(".global bridge_loaded\nbridge_loaded:\nnop":::"memory");
    {uint16_t v=GetVsyncCounter();while(GetVsyncCounter()==v);}
    tm_start=GetVsyncCounter();po_scene=po_enabled=1;SetRenderingParameters(32,192);
    for(;;){
        tmi_age=GetVsyncCounter()-tm_start;
        if(tm_state>=2 && tmi_age>=tm_due && (!sync_phase || sync_pulse>=230)){
            if(tmi_age!=tm_due)++tmi_late;
            if(tm_state==3){tmi_done=1;bridge_play();}
            tm_front^=1;tm_map();tm_state=0;
            __asm__ __volatile__(".global bridge_commit\nbridge_commit:\nnop":::"memory");
        }
        tm_prefetch();PO_AudioService();
        for(uint8_t patches=0;patches<16 && tm_state<2;++patches)tm_decode();
        if(!bridge_prepared && !tm_left && tmi_age>=460 && tm_state==2 && tm_due>=tmi_age+2){
            PO_TableReset();PO_Frame(&core,0);bridge_prepared=1;
            bridge_prepared_field=GetVsyncCounter()-tm_start;
        }
    }
}
