/* Title and match selection plus the independent result-screen gallery. */
#include <avr/pgmspace.h>
#include <uzebox.h>
#include "screen_assets.h"

volatile uint8_t screen_scene, screen_page, screen_match;
volatile uint8_t screen_requested_match = 255;
static const char names[][20] PROGMEM = {
    "GLASS JOE", "VON KAISER", "PISTON HONDA 1", "DON FLAMENCO 1",
    "KING HIPPO", "GREAT TIGER", "BALD BULL 1", "PISTON HONDA 2",
    "SODA POPINSKI", "BALD BULL 2", "DON FLAMENCO 2", "MR SANDMAN",
    "SUPER MACHO MAN", "MIKE TYSON"
};
enum { MATCH_COUNT = sizeof(names) / sizeof(names[0]) };

static void PutTile(uint16_t position, uint16_t tile)
{
    uint16_t address = (uint16_t)screen_tiles + tile * 64U;
    vram[position * 2] = address;
    vram[position * 2 + 1] = address >> 8;
}

static void Character(uint8_t x, uint8_t y, uint8_t ch)
{
    uint8_t index = 0;
    if(ch >= 'A' && ch <= 'Z') index = ch - 'A' + 1;
    else if(ch >= '0' && ch <= '9') index = ch - '0' + 27;
    else if(ch == '>') index = 37;
    PutTile((uint16_t)y * 30 + x, pgm_read_word(screen_font + index));
}

static void Text(uint8_t x, uint8_t y, const char *str)
{
    uint8_t ch;
    while(x < 30 && (ch = pgm_read_byte(str++)) != 0) Character(x++, y, ch);
}

static void ShowScene(uint8_t scene)
{
    const uint8_t *map = screen_maps + pgm_read_word(screen_offsets + scene);
    uint16_t position = 0;
    SetRenderingParameters(20, 0);
    while(position < 840) {
        uint8_t count = pgm_read_byte(map++);
        uint16_t tile = pgm_read_byte(map++);
        tile |= (uint16_t)pgm_read_byte(map++) << 8;
        while(count-- && position < 840) PutTile(position++, tile);
    }
    screen_scene = scene;
    screen_page = 0;
    screen_requested_match = 255;
    SetRenderingParameters(20, 224);
}

static void ShowMenu(uint8_t page)
{
    uint8_t i;
    SetRenderingParameters(20, 0);
    for(uint16_t pos = 0; pos < 840; ++pos) PutTile(pos, pgm_read_word(screen_font));
    screen_page = page;
    if(page == 1) {
        Text(7, 2, PSTR("SELECT MATCH"));
        for(i = 0; i < MATCH_COUNT; ++i) {
            Character(1, 5 + i, i == screen_match ? '>' : ' ');
            Text(3, 5 + i, names[i]);
        }
        Text(3, 22, PSTR("UP DOWN TO CHOOSE"));
        Text(3, 24, PSTR("START TO SELECT   B BACK"));
    } else {
        Text(7, 7, PSTR("MATCH SELECTED"));
        Text(6, 11, names[screen_match]);
        Text(9, 19, PSTR("B TO RETURN"));
    }
    SetRenderingParameters(20, 224);
}

int main(void)
{
    uint16_t previous = 0;
    ShowScene(0);
    for(;;) {
        WaitVsync(1);
        uint16_t held = ReadJoypad(0);
        uint16_t pressed = held & ~previous;
        previous = held;
        if(pressed & BTN_SELECT) { ShowScene(0); continue; }
        if(screen_page) {
            if(pressed & BTN_B) {
                screen_requested_match = 255;
                if(screen_page == 2) ShowMenu(1); else ShowScene(1);
            } else if(screen_page == 1) {
                uint8_t next = screen_match;
                if((pressed & BTN_UP) && next) --next;
                else if((pressed & BTN_DOWN) && next + 1 < MATCH_COUNT) ++next;
                if(next != screen_match) { screen_match = next; ShowMenu(1); }
                else if(pressed & (BTN_START | BTN_A)) {
                    screen_requested_match = screen_match;
                    ShowMenu(2);  /* Handoff boundary for the future fight shell. */
                }
            }
            continue;
        }
        if(pressed & (BTN_START | BTN_A)) {
            if(screen_scene == 1) {
                ShowMenu(1);
            } else if(screen_scene == 0) {
                screen_match = screen_requested_match = 0;
                ShowMenu(2);
            } else ShowScene(0);
        } else if(pressed & BTN_RIGHT) ShowScene((screen_scene + 1) % SCREEN_SCENE_COUNT);
        else if(pressed & BTN_LEFT) ShowScene((screen_scene + SCREEN_SCENE_COUNT - 1) % SCREEN_SCENE_COUNT);
        else if(screen_scene < 2 && (pressed & BTN_UP)) ShowScene(0);
        else if(screen_scene < 2 && (pressed & BTN_DOWN)) ShowScene(1);
    }
}
