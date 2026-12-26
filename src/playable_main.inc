static uint8_t buttons(uint16_t joy){
    uint8_t r=0;
    if(joy&BTN_A)r|=PO_INPUT_A;if(joy&BTN_B)r|=PO_INPUT_B;
    if(joy&BTN_UP)r|=PO_INPUT_UP;if(joy&BTN_DOWN)r|=PO_INPUT_DOWN;
    if(joy&BTN_LEFT)r|=PO_INPUT_LEFT;if(joy&BTN_RIGHT)r|=PO_INPUT_RIGHT;
    if(joy&BTN_SELECT)r|=PO_INPUT_SELECT;
    if(joy&BTN_START)r|=PO_INPUT_START;return r;
}
#include <avr/interrupt.h>
static void mark_stack(void){
    extern uint8_t __heap_start;uint8_t saved=SREG;cli();
    uint8_t *end=(uint8_t*)(SP-32);for(uint8_t *p=&__heap_start;p<end;++p)*p=0xA5;SREG=saved;
}
int main(void){
    uint16_t old=0,last=0;
    mark_stack();SetUserPostVsyncCallback(PO_AudioVsync);
    fs.bufp=sector;{uint8_t error=FS_Init(&fs);if(error)fail(10+error);}po_spi_banks=SpiRamInitGetSize();if(po_spi_banks<2)fail(2);
    WaitVsync(1);show_scene(81);last=GetVsyncCounter();
    for(;;){
        if((po_page!=1 && !resident_intro() && !po_buffered) || po_pause)WaitVsync(1);PO_AudioService();uint16_t now=GetVsyncCounter(),elapsed=now-last;
        if(po_page==1 && elapsed>1)po_missed+=elapsed-1;last=now;
        uint16_t held=ReadJoypad(0),pressed=held&~old;old=held;
        if(po_scene){
            if(po_scene==14 && (pressed&(BTN_LEFT|BTN_RIGHT|BTN_UP|BTN_DOWN))){
                if(pressed&(BTN_UP|BTN_DOWN))po_lag_comp=(po_lag_comp+(pressed&BTN_UP?1:9))%10;
                else po_opponent=(po_opponent+(pressed&BTN_RIGHT?1:13))%14;
                title_choice((pressed&(BTN_UP|BTN_DOWN))!=0);
                last=GetVsyncCounter();continue;
            }
            if(pressed&BTN_SELECT){
                if(po_scene==14)load_opponent();else show_scene(14);
                last=GetVsyncCounter();continue;
            }
            po_age+=elapsed;po_transition_clock+=elapsed;
            if(po_scrolling){
                po_scene_offset=1280+(uint16_t)(po_age<55?po_age+1:56)*320;
                if(po_age>=120){scene_start();last=GetVsyncCounter();}
                continue;
            }
            if(po_anim){scene_animate();if(!po_scene)last=GetVsyncCounter();if(resident_intro()){intro_prefetch();continue;}if(!po_scene)continue;}
            uint8_t result=(uint8_t)(po_scene-15)<4;
            if(!po_buffered && (((pressed&BTN_START) && (!result || po_age>=((uint16_t)po_duration<<6))) || (!result && po_duration && po_age>=(uint16_t)po_duration*60))){scene_start();last=GetVsyncCounter();}
            continue;
        }
        if(po_pause){
            if(pressed&(BTN_LEFT|BTN_RIGHT|BTN_UP|BTN_DOWN)){po_pause=3-po_pause;pause_draw();}
            if(pressed&(BTN_START|BTN_A|BTN_B|BTN_SELECT)){
                uint8_t title=po_pause==2 && (pressed&(BTN_START|BTN_A));po_pause=0;
                if(title)show_scene(14);
                else{memset(ring_last,255,25);hud();PO_AudioResume();core.input_now=buttons(held);PO_MenuInput(core.ram+0xD2,core.input_now);}
                last=GetVsyncCounter();
            }
            continue;
        }
        if((pressed&BTN_SELECT) && core.round_flow.phase!=PO_ROUND_FLOW_PHASE_BETWEEN_ROUNDS){
            po_pause=1;PO_AudioPause();extern volatile uint8_t po_audio_controls[14];
            memset((void*)po_audio_controls,0,14);pause_draw();last=GetVsyncCounter();continue;
        }
        /* Every fight update must reach the display and receive a fresh pad
         * sample. Never skip windups or openings to catch up after rendering. */
        {
            uint8_t action=core.mac_action,phase=core.round_flow.phase,count=core.round_flow.count;
            PO_SetInput(&core,buttons(held));PO_Frame(&core,0);++po_ticks;
            __asm__ __volatile__(".global po_round_update_complete\npo_round_update_complete:":::"memory");
            if(core.sound_id)PO_AudioEffect(0,core.sound_id==0x48?3:19);
            if(core.mac_action!=action){
                if(core.mac_action==PO_MAC_DODGE_LEFT || core.mac_action==PO_MAC_DODGE_RIGHT)PO_AudioEffect(0,17);
                if(core.mac_action==PO_MAC_STAR_PUNCH)PO_AudioEffect(0,22);
            }
            if(core.round_flow.phase!=phase && (core.round_flow.phase==1 || core.round_flow.phase==2)){PO_AudioEffect(0,2);PO_AudioEffect(1,2);}
            if(core.round_flow.count!=count && (core.round_flow.phase==1 || core.round_flow.phase==2))PO_AudioEffect(0,16);
            for(uint8_t ch=0;ch<2;++ch){PO_AudioEffect(ch,PO_RamRead8(&core,0xF0+ch));PO_RamWrite8(&core,0xF0+ch,0);}
        }
        po_action=core.mac_action;
        po_phase=core.round_flow.phase;po_health=core.mac_stamina;po_opp_health=core.opponent_stamina;
        if(core.round_flow.phase==PO_ROUND_FLOW_PHASE_BETWEEN_ROUNDS && !core.round_flow.timer){
            if(core.round>=3)continue;
            show_scene((core.round==1?53:67)+po_opponent);last=GetVsyncCounter();continue;
        }
        if(core.round_flow.phase==PO_ROUND_FLOW_PHASE_FIGHT_OVER){
            uint8_t result=18;
            if(core.round_flow.winner==PO_ROUND_FLOW_WIN_MAC){
                ++po_wins;if(core.round_flow.last_result!=PO_ROUND_FLOW_RESULT_MAC_DECISION)++po_kos;
                result=core.round_flow.last_result==PO_ROUND_FLOW_RESULT_OPPONENT_TKO && core.round_flow.count!=10?15:
                    core.round_flow.last_result==PO_ROUND_FLOW_RESULT_MAC_DECISION?16:17;
            }else ++po_losses;
            po_transition_clock=(uint8_t)core.fight_frame;po_audio_crowd=0;
            PO_AudioTrack(result==18?4:3);fade_out();
            show_scene(result);last=GetVsyncCounter();continue;
        }
        po_down=core.round_flow.phase==PO_ROUND_FLOW_PHASE_OPPONENT_COUNT;
        uint8_t track=0;
        uint16_t victory_age=((uint16_t)core.round_flow.timer<<8)|core.round_flow.hold_frames;
        po_audio_crowd=(core.round_flow.phase==1 && core.round_flow.hold_frames>=56) || (core.round_flow.phase==5 && victory_age<460);
        if(core.round_flow.phase==PO_ROUND_FLOW_PHASE_VICTORY)track=1;
        else if(core.round_flow.phase==PO_ROUND_FLOW_PHASE_MAC_COUNT)track=2;
        else if(core.round_flow.phase==PO_ROUND_FLOW_PHASE_OPPONENT_COUNT)track=1;
        PO_AudioTrack(track);PO_AudioService();
        position();hud();ClearVsyncFlag();WaitVsync(1);prepare();
    }
}
