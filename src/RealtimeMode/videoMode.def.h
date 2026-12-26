#pragma once
#define VMODE_ASM_SOURCE "RealtimeMode/videoMode.s"
#define VMODE_C_SOURCE "RealtimeMode/videoMode.c"
#define VMODE_C_PROTOTYPES "RealtimeMode/videoMode.h"
#define VMODE_FUNC sub_video_realtime
#define TILE_WIDTH 8
#define TILE_HEIGHT 8
#define SCREEN_TILES_H 30
#define SCREEN_TILES_V 29
#define VRAM_TILES_H 30
#define VRAM_TILES_V 29
#define VRAM_SIZE 2
#define VRAM_ADDR_SIZE 2
#define VRAM_PTR_TYPE int
#define SPRITES_ENABLED 0
#define FIRST_RENDER_LINE 16
#define FRAME_LINES 232
#define HSYNC_USABLE_CYCLES 264
