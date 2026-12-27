#pragma once
#include <stdint.h>
void PO_AudioInit(uint32_t base);
void PO_AudioStop(void);
void PO_AudioTrack(uint8_t track);
void PO_AudioService(void);
void PO_AudioVsync(void);

void PO_AudioPause(void);
void PO_AudioResume(void);

void PO_AudioEffect(uint8_t channel,uint8_t effect);

extern volatile uint8_t po_audio_crowd,po_audio_dmc;

void PO_AudioRelocate(uint32_t address);
