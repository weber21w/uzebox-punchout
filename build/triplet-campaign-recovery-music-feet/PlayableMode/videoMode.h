#pragma once
#include <stdint.h>
extern uint8_t po_lines[448],po_commands[152][6],po_enabled,po_blue;
void InitializeVideoMode(void);
void DisplayLogo(void);
void VideoModeVsync(void);
