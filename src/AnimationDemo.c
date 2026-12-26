/* Finite visual demo. Build separately from the gameplay scaffold. */
#include <stdbool.h>
#include <avr/pgmspace.h>
#include <uzebox.h>
#include "demo_assets.h"

static void PutTile(uint16_t position, uint16_t tile) {
    uint16_t address = (uint16_t)demo_tiles + tile * 64U;
    vram[position * 2] = address;
    vram[position * 2 + 1] = address >> 8;
}

static void ShowFrame(uint8_t frame) {
    const uint16_t *tiles = demo_frames + (uint16_t)frame * DEMO_PATCH_COUNT;
    for (uint16_t i = 0; i < DEMO_PATCH_COUNT; ++i)
        PutTile(pgm_read_word(demo_positions + i), pgm_read_word(tiles + i));
}

int main(void) {
    uint8_t frame = 0, remaining = pgm_read_byte(demo_durations);
    uint16_t previous = 0;
    bool paused = false;
    /* Disable rendering until every VRAM pointer is valid. */
    SetRenderingParameters(20, 0);
    for (uint16_t i = 0; i < 840; ++i)
        PutTile(i, pgm_read_word(demo_base + i));
    SetRenderingParameters(20, 224);
    for (;;) {
        WaitVsync(1);
        uint16_t held = ReadJoypad(0);
        uint16_t pressed = held & ~previous;
        previous = held;
        if (pressed & BTN_START) paused = !paused;
        if (pressed & BTN_SELECT) {
            frame = 0;
            remaining = pgm_read_byte(demo_durations);
            ShowFrame(frame);
        } else if (!paused && --remaining == 0) {
            if (++frame == DEMO_FRAME_COUNT) frame = 0;
            ShowFrame(frame);
            remaining = pgm_read_byte(demo_durations + frame);
        }
    }
}
