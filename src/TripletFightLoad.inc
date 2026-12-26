/* Native scene-flow entry point. FS state remains live between resources.
 * The original scene controller owns the buffered round-entry PO_Frame and
 * clock restore; do not bake an additional update in this path. */
extern uint8_t po_triplet_mutable;
static void load_opponent(void){
    PO_AudioStop();SetRenderingParameters(16,0);po_enabled=0;po_loading=1;
    po_down=po_resume && core.round_flow.phase==PO_ROUND_FLOW_PHASE_OPPONENT_COUNT;
    resource_open(po_opponent);resource_load(131072UL,0);
    crowd_read(0,(uint16_t)PO_T3_HEADER,sector,512);
    if(dword(sector)!=0x33544650UL || dword(sector+4)!=131072UL)fail(6);
    poses=word(sector+10);height=sector[12];ymin=sector[13];ybase=sector[14];
    xmin=sector[16];xmax=sector[17];dummy=dword(sector+24);descriptor_base=dword(sector+32);
    if(!poses || poses>43 || !height || height>149 || xmin>=xmax)fail(7);
    po_blue=sector[48];memcpy((uint8_t*)&po_storage+588,sector+48,6);
    crowd_read(0,(uint16_t)PO_T3_RGB,po_palette,768);
    po_triplet_mutable=SpiRamReadU8(0,(uint16_t)PO_T3_EXTRA+320);
    crowd_read(0,(uint16_t)PO_T3_EXTRA+329,po_triplet_inverse,64);
    po_ring_base=0;po_ring_palette=(uint16_t)po_ring_lookup>>8;
    po_mac_fade[0]=114;po_mac_fade[1]=183;po_mac_fade[2]=23;po_mac_fade[3]=255;
    crowd_load();crowd_init();crowd_cache_reset();PO_TableReset();PO_AudioInit(24576);
    if(!po_resume){crowd_start_match();crowd_read(0,(uint16_t)PO_T3_HEADER+21,core.ram+0x42,2);}
    po_resume=0;po_scene=0;po_age=po_ticks=po_missed=0;po_page=1;
    cached_pose=255;po_command_front=(uint16_t)PO_T3_COMMAND_FRONT;
    po_pose=po_mac=po_mac_x=po_mac_y=po_mac_color=0;po_x=po_y=0;
    memset(ring_last,255,25);if(!po_buffered){hud();prepare();}
    if(!po_buffered){uint16_t frame=GetVsyncCounter();while(GetVsyncCounter()==frame);}
    po_loading=0;po_enabled=!po_buffered;SetRenderingParameters(31,192);
    __asm__ __volatile__(".global po_ui_fight_loaded\npo_ui_fight_loaded:":::"memory");
}
