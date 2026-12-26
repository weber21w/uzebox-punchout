/* Direct-fight loader used while the original scene flow is integrated.
 * FS state aliases po_lines only while scanout is disabled. Reinitialize
 * the filesystem on every load, because fight preparation reuses that RAM. */
extern volatile uint8_t po_driver_ready,po_driver_last_epoch,po_driver_max_gap,po_driver_stall_count;
extern uint8_t po_triplet_mutable;
_Static_assert(sizeof(sdc_struct_t)<=64,"FS state must fit loader scratch");

static void triplet_update(uint8_t input) __attribute__((noinline));
static void triplet_load(void) __attribute__((noinline));

static void triplet_load(void){
    po_driver_ready=0;SetRenderingParameters(16,0);po_enabled=0;PO_AudioStop();
    memset(&fs,0,sizeof(fs));fs.bufp=sector;
    /* The bootloader's bounded SD-init polling assumes normal video IRQs.
     * Its blank path preserves both loader buffers and keeps that cadence. */
    SetRenderingParameters(16,232);
    {uint8_t error=FS_Init(&fs);if(error)fail(10+error);}
    SetRenderingParameters(16,0);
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
    memset(&core,0,sizeof(core));crowd_load();crowd_init();crowd_cache_reset();
    crowd_start_match();crowd_read(0,(uint16_t)PO_T3_HEADER+21,core.ram+0x42,2);
    PO_TableReset();PO_AudioInit(24576);memset(ring_last,255,25);
    cached_pose=255;po_command_front=(uint16_t)PO_T3_COMMAND_FRONT;
    po_pose=po_mac=po_mac_x=po_mac_y=po_mac_color=0;po_x=po_y=0;po_ticks=po_missed=0;
    po_scene=0;triplet_update(0);
    /* Enabling midway through the render window can reenter the full
     * raster repeatedly as its line counter wraps. Use the native gate. */
    {uint16_t frame=GetVsyncCounter();while(GetVsyncCounter()==frame);}
    po_driver_last_epoch=po_epoch;po_driver_max_gap=po_driver_stall_count=0;
    uint8_t saved=SREG;cli();SetRenderingParameters(31,192);po_enabled=1;SREG=saved;
    po_driver_ready=1;
    __asm__ __volatile__(".global po_loader_loaded\npo_loader_loaded:":::"memory");
}

int main(void){
    uint16_t old=0;
    po_driver_ready=0;po_missed=po_sd_reads=0;mark_stack();
    SetRenderingParameters(16,0);po_enabled=0;SetUserPostVsyncCallback(PO_AudioVsync);
    /* Deselect the SD card before the shared-bus RAM capacity probe. */
    PORTD|=_BV(PD6);DDRD|=_BV(PD6);
    po_spi_banks=SpiRamInitGetSize();if(po_spi_banks<2)fail(2);
    po_opponent=11;
    __asm__ __volatile__(".global po_loader_started\npo_loader_started:":::"memory");
    triplet_load();
    for(;;){
        ClearVsyncFlag();uint16_t held=ReadJoypad(0),pressed=held&~old;old=held;
        if(pressed&BTN_SELECT){po_opponent=(po_opponent+1)%14;triplet_load();continue;}
        if(core.round_flow.phase==PO_ROUND_FLOW_PHASE_FIGHT_OVER){
            if(pressed&BTN_START)triplet_load();else WaitVsync(1);
            continue;
        }
        triplet_update(buttons(held));
        uint8_t epoch=po_epoch,fields=epoch-po_driver_last_epoch;po_driver_last_epoch=epoch;
        if(fields>1){
            po_missed+=fields-1;
            if(po_opponent==11 && po_driver_stall_count<19){
                CW_OUT[0]=po_ticks;CW_OUT[1]=po_ticks>>8;CW_OUT[2]=po_pose;
                CW_OUT[3]=CW->top;CW_OUT[4]=CW->top>>8;CW_OUT[5]=po_x;
                crowd_write(1,(uint16_t)122734+(uint16_t)po_driver_stall_count*6,CW_OUT,6);
                ++po_driver_stall_count;
            }
        }
        if(fields>po_driver_max_gap)po_driver_max_gap=fields;
        __asm__ __volatile__(".global po_loader_frame_done\npo_loader_frame_done:":::"memory");
    }
}
