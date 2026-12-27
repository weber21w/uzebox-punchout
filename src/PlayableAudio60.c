/* Zelda3's 2A03 oscillators, fed with offline channel controls from SPI RAM,
 * with a 768-byte SRAM buffer (reusing idle po_palette during scene loads)
 * so victory/loss/ending music streams without stalls across SD loads. */
#include "PlayableAudio.h"
#include <uzebox.h>
#include <spiram.h>
#include <avr/interrupt.h>
#include <string.h>
volatile uint8_t ApuLastSample=128;
/* More than two video fields at the 1/8-HSYNC crowd sample rate. */
volatile uint8_t po_pcm[76],po_pcm_read,po_pcm_div=8,po_pcm_reload=8;
static uint16_t crowd_position;
static uint8_t crowd_write,crowd_active;
static uint16_t pcm_base __attribute__((section(".triplet_ui"))),pcm_len __attribute__((section(".triplet_ui")));
static uint8_t dmc_id __attribute__((section(".triplet_ui"))),dmc_timer __attribute__((section(".triplet_ui")));
volatile uint8_t po_audio_crowd;
volatile uint8_t po_audio_dmc __attribute__((section(".triplet_ui")));
volatile uint8_t ApuPulse1PhaseLo,ApuPulse1PhaseHi,ApuPulse2PhaseLo,ApuPulse2PhaseHi;
volatile uint8_t ApuTriPhaseLo,ApuTriPhaseHi;
volatile uint16_t ApuNoiseLfsr=1;
volatile uint8_t ApuNoiseDivider8=1;
/* Allocated with stable assembler labels in PlayableAudioControls.s. */
extern volatile uint8_t po_audio_controls[14];
extern volatile uint8_t po_epoch;
extern uint8_t po_palette[];
static uint32_t base;
static uint16_t position,start,ram_origin;
/* Effect 0 owns all channels; effect 1 needs only pulse 2 and triangle. */
static uint8_t remaining,state[14],effects[21],fx_mask[2],fx_left[2],fx_request[2],ram_mode;
static uint16_t fx_position[2];
static volatile uint8_t pending,consumed,busy,enabled;
volatile uint8_t po_audio_request=255;
volatile uint8_t po_audio_track=255;
#if !defined(PO_AUDIO_DIAGNOSTICS) || PO_AUDIO_DIAGNOSTICS
volatile uint16_t po_audio_fields,po_audio_deferred;
#endif
static void publish(void){
    /* Choose the sources before CLI. The short VSYNC half-lines leave at
     * least 399 clocks after this timer window; only the bounded copy is
     * atomic. Per-byte effect selection here previously overran that gap. */
    const uint8_t *p1=fx_mask[0]&1?effects:state;
    const uint8_t *p2=fx_mask[0]&2?effects+4:fx_mask[1]&2?effects+14:state+4;
    const uint8_t *tri=fx_mask[0]&4?effects+8:fx_mask[1]&4?effects+18:state+8;
    const uint8_t *noise=fx_mask[0]&8?effects+11:state+11;
    uint8_t mode=crowd_active?128:noise[1];
    while((TCNT1&0xff00)!=0x100){}
#ifdef __AVR__
    uint8_t *out=(uint8_t*)po_audio_controls,saved;
    __asm__ __volatile__(
        ".global po_controls_publish_begin\npo_controls_publish_begin:\n\t"
        "in %[saved],__SREG__\n\tcli\n\t"
        ".rept 4\n\tld r0,Z+\n\tst X+,r0\n\t.endr\n\t"
        "movw r30,%[p2]\n\t"
        ".rept 4\n\tld r0,Z+\n\tst X+,r0\n\t.endr\n\t"
        "movw r30,%[tri]\n\t"
        ".rept 3\n\tld r0,Z+\n\tst X+,r0\n\t.endr\n\t"
        "movw r30,%[noise]\n\t"
        "ld r0,Z+\n\tst X+,r0\n\tst X+,%[mode]\n\tadiw r30,1\n\tld r0,Z\n\tst X,r0\n\t"
        "out __SREG__,%[saved]\n\t"
        ".global po_controls_publish_end\npo_controls_publish_end:"
        : [src] "+&z"(p1),[dst] "+&x"(out),[saved] "=&r"(saved)
        : [p2] "r"(p2),[tri] "r"(tri),[noise] "r"(noise),[mode] "r"(mode)
        : "r0","cc","memory");
#else
    uint8_t saved=SREG;cli();
    for(uint8_t i=0;i<4;++i)po_audio_controls[i]=p1[i];
    for(uint8_t i=0;i<4;++i)po_audio_controls[i+4]=p2[i];
    for(uint8_t i=0;i<3;++i)po_audio_controls[8+i]=tri[i];
    po_audio_controls[11]=noise[0];po_audio_controls[12]=mode;po_audio_controls[13]=noise[2];
    SREG=saved;
#endif
}

void PO_AudioPause(void){enabled=0;}
void PO_AudioResume(void){ram_mode=0;publish();enabled=1;}
/* Identical encoded prefix; keep envelope state, held duration and phases. */
void PO_AudioRelocate(uint32_t address){
    ram_mode=0;base=address;position=position?position-start+10:0;start=10;
    po_audio_request=po_audio_track=0;enabled=1;
}
void PO_AudioStop(void){ram_mode=enabled=0;crowd_active=dmc_id=po_audio_dmc=0;fx_mask[0]=fx_mask[1]=fx_left[0]=fx_left[1]=0;memset(state,0,14);publish();}
void PO_AudioInit(uint32_t address){
    PO_AudioStop();
    fx_request[0]=fx_request[1]=po_audio_crowd=0;
    base=address;position=start=remaining=pending=consumed=busy=0;po_audio_request=po_audio_track=255;
    enabled=1;
}
void PO_AudioBuffer(void){
    PO_AudioService();
    if(!position)return;
    ram_origin=position;
    uint32_t a=base+position;
    SpiRamReadInto(a>>16,a,po_palette,768);
    ram_mode=1;
}
void PO_AudioTrack(uint8_t track){po_audio_request=track;}
__attribute__((noinline)) void PO_AudioEffect(uint8_t channel,uint8_t effect){
    if(effect==128){fx_request[channel]=fx_left[channel]=fx_mask[channel]=0;}
    else if(effect && effect<=(channel?21:24))fx_request[channel]=effect;
}
#ifdef PO_SHARED_SCENE_READ
/* Reuse the crowd build's interrupt-safe SPI transfer, including zero length. */
extern void scene_read(uint32_t a,void *out,uint16_t n);
#define read_spi scene_read
#else
static void read_spi(uint32_t a,uint8_t *out,uint8_t n){
    uint8_t epoch;
    do{epoch=po_epoch;SpiRamReadInto(a>>16,a,out,n);}while(epoch!=po_epoch);
}
#endif
/* Nonempty crowd chunks contain 1..30 samples (at most 17 packed bytes).
 * Precise memory operands let LTO retain the rest of the audio state. */
static __attribute__((always_inline)) inline uint8_t PO_UnpackPcm(const uint8_t *source,uint8_t count,uint8_t odd,uint8_t cursor){
#ifdef __AVR__
    uint8_t *dest=(uint8_t*)po_pcm+cursor,sample;
    __asm__ __volatile__(
      ".global po_pcm_unpack_begin\npo_pcm_unpack_begin:\n\t"
      "0: ld %[s],Z\n\tsbrs %[odd],0\n\tswap %[s]\n\t"
      "sbrc %[odd],0\n\tadiw r30,1\n\t"
      "andi %[s],15\n\tsubi %[s],8\n\tlsl %[s]\n\tlsl %[s]\n\t"
      "st X+,%[s]\n\tinc %[c]\n\tcpi %[c],76\n\tbrne 3f\n\t"
      "clr %[c]\n\tldi r26,lo8(po_pcm)\n\tldi r27,hi8(po_pcm)\n\t"
      "3: com %[odd]\n\tdec %[n]\n\tbrne 0b\n\t4:\n.global po_pcm_unpack_end\npo_pcm_unpack_end:"
      : [src] "+&z"(source),[dst] "+&x"(dest),[n] "+&d"(count),
        [odd] "+&r"(odd),[c] "+&d"(cursor),[s] "=&d"(sample),[ring] "+m"(po_pcm)
      : [packed] "m"(*(const uint8_t (*)[17])source) : "cc");
#else
    for(uint8_t i=0;i<count;++i){
        uint8_t at=i+odd,sample=source[at>>1];if(!(at&1))sample>>=4;
        po_pcm[cursor]=((sample&15)<<2)-32;if(++cursor==76)cursor=0;
    }
#endif
    return cursor;
}
static void read_audio(uint16_t offset,uint8_t *out,uint8_t n){
    if(ram_mode){
        uint16_t rel=offset-ram_origin;
        if(rel<=768-17){memcpy(out,po_palette+rel,n);return;}
        enabled=0;memset(out,0,n);return;
    }
    read_spi(base+offset,out,n);
}
static void __attribute__((noinline)) dmc_load(uint8_t *d){
    if(dmc_id){
        read_spi(4240+(uint8_t)((dmc_id-2)<<2),d,3);
        pcm_base=d[0]|((uint16_t)d[1]<<8);pcm_len=(uint16_t)d[2]<<1;
        po_pcm_reload=6;
    }else{pcm_base=23024;pcm_len=1472;po_pcm_reload=8;}
    crowd_position=0;
}
void PO_AudioService(void){
    if(!enabled || pending==consumed || busy)return;
    if(!(PORTA&_BV(PA4)) || !(PORTD&_BV(PD6))){
#if !defined(PO_AUDIO_DIAGNOSTICS) || PO_AUDIO_DIAGNOSTICS
        ++po_audio_deferred;
#endif
return;}
    busy=1;
    if(po_audio_request!=po_audio_track){
        po_audio_track=po_audio_request;
#if !defined(PO_AUDIO_DIAGNOSTICS) || PO_AUDIO_DIAGNOSTICS
        po_audio_fields=0;
#endif
remaining=0;memset(state,0,14);position=0;
        if(po_audio_request<5){uint8_t p[2];read_audio(po_audio_request*2,p,2);start=position=p[0]|((uint16_t)p[1]<<8);}
    }
    while(consumed!=pending){
        uint8_t record[17];
        ++consumed;
#if !defined(PO_AUDIO_DIAGNOSTICS) || PO_AUDIO_DIAGNOSTICS
        ++po_audio_fields;
#endif
        for(uint8_t ch=0;ch<2;++ch){
            if(fx_request[ch]){
                uint8_t p[4];read_spi(12288+(uint16_t)(fx_request[ch]+ch*24)*4,p,4);
                fx_position[ch]=12288+p[0]+((uint16_t)p[1]<<8);fx_left[ch]=p[2];fx_mask[ch]=p[3];fx_request[ch]=0;memset(effects+ch*14,0,ch?7:14);
            }
            if(fx_left[ch]){
                uint8_t *p=effects+ch*14,mask=fx_mask[ch]>>ch;
                for(uint8_t i=ch;i<4-ch;++i,mask>>=1){
                    uint8_t n=i<2?4:3;
                    if(mask&1){
                        read_spi(fx_position[ch],record,n);fx_position[ch]+=n;
                        for(uint8_t j=0;j<n;++j)p[j]+=record[j];
                    }
                    p+=n;
                }
                --fx_left[ch];
            }else fx_mask[ch]=0;
        }

        uint8_t req=po_audio_dmc;
        if(req){
            po_audio_dmc=0;
            if(req==128){dmc_id=0;crowd_active=0;}
            else if((uint8_t)(req-2)<6){dmc_id=req;dmc_timer=14;crowd_active=0;}
        }
        if(dmc_id || po_audio_crowd){
            uint8_t head=po_pcm_read,n=head>=crowd_write?head-crowd_write:head+76-crowd_write;
            if(!crowd_active){n=76;crowd_write=po_pcm_read=0;dmc_load(record);po_pcm_div=po_pcm_reload;}
            while(n){
                uint8_t take=n>30?30:n,odd=crowd_position&1;
                uint16_t src=4222;
                if(crowd_position<pcm_len){
                    if(crowd_position+take>pcm_len)take=pcm_len-crowd_position;
                    src=pcm_base+(crowd_position>>1);
                    crowd_position+=take;
                    if(!dmc_id && crowd_position==1472)crowd_position=0;
                }else odd=0;
                read_spi(src,record,(take+1+odd)>>1);
                crowd_write=PO_UnpackPcm(record,take,odd,crowd_write);
                n-=take;
            }
            crowd_active=1;
            if(dmc_id && !--dmc_timer){
                if(dmc_id<6){++dmc_id;dmc_timer=14;dmc_load(record);}
                else{dmc_id=0;crowd_active=0;}
            }
        }else crowd_active=0;
        if(!position)continue;
        if(remaining){--remaining;continue;}
        read_audio(position,record,17);
        if(!record[0]){
            if(!(record[1]|record[2])){position=0;memset(state,0,14);continue;}
            if(record[2]){PO_AudioRelocate(24576);position=record[1]|((uint16_t)record[2]<<8);}
            else position=start;
            read_audio(position,record,17);
        }
        remaining=record[0]-1;uint16_t mask=record[1]|((uint16_t)record[2]<<8);
        uint8_t *p=record+3;
#ifdef __AVR__
        uint8_t *out=state,channels;
        __asm__ __volatile__(
          ".global po_audio_update_begin\npo_audio_update_begin:\n\t"
          "ldi %[n],14\n\t0: lsr %B[mask]\n\tror %A[mask]\n\tbrcc 1f\n\t"
          "ld r0,Z+\n\tst X,r0\n\t1: adiw r26,1\n\tdec %[n]\n\tbrne 0b\n"
          ".global po_audio_update_end\npo_audio_update_end:"
          : [src] "+&z"(p),[dst] "+&x"(out),[mask] "+&r"(mask),[n] "=&d"(channels),[state] "+m"(state)
          : [record] "m"(record) : "r0","cc");
#else
        for(uint8_t i=0;i<14;++i,mask>>=1)if(mask&1)state[i]=*p++;
#endif
        position+=p-record;
    }
    publish();busy=0;
}
/* Streaming runs in the main loop: nesting it under the decoder/gameplay
 * would consume nearly all of the ATmega644 stack. HSYNC still mixes audio. */
void PO_AudioVsync(void){if(enabled)++pending;}
