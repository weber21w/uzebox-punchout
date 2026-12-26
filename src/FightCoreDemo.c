/* Runtime integration harness. Uses the provisional fight core, not final art
 * or ROM-accurate Mac controls. Practice selection never changes EEPROM. */
#include <avr/interrupt.h>
#include <avr/io.h>
#include <string.h>
#include <uzebox.h>
#include "PunchOutCore.h"
#include "core_font.h"

static PunchOutCore core;
static PunchOutRenderState frame;
volatile u8 core_test_ready, core_test_page, core_test_match;
volatile u8 core_test_action, core_test_opponent_action, core_test_phase;
volatile u8 core_test_mac_health, core_test_opp_health, core_test_graphics_valid;
volatile u16 core_test_ticks, core_test_missed, core_test_last_vsync;
static const char names[14][20] PROGMEM = {
    "GLASS JOE", "VON KAISER", "PISTON HONDA 1", "DON FLAMENCO 1",
    "KING HIPPO", "GREAT TIGER", "BALD BULL 1", "PISTON HONDA 2",
    "SODA POPINSKI", "BALD BULL 2", "DON FLAMENCO 2", "MR SANDMAN",
    "SUPER MACHO MAN", "MIKE TYSON"
};

static void text(u8 x, u8 y, const char *s) {
    u8 ch;
    while(x < 30 && (ch = pgm_read_byte(s++))) {
        vram[(u16)y * 30 + x++] = ch >= 'A' && ch <= 'Z' ? ch - 'A' + 1 :
            (ch >= '0' && ch <= '9' ? ch - '0' + 27 : 0);
    }
}
static void number(u8 x, u8 y, u16 value) {
    u8 n;
    for(n = 0; n < 5; ++n) {
        vram[(u16)y * 30 + x + 4 - n] = 27 + value % 10;
        value /= 10;
    }
}
static void bar(u8 x, u8 y, u8 health) {
    u8 i;
    for(i = 0; i < 12; ++i) vram[(u16)y * 30 + x + i] = health > i * 8 ? 38 : 0;
}
static void menu(void) {
    memset(vram, 0, VRAM_SIZE);
    core_test_page = 0;
    text(7, 2, PSTR("FIGHT CORE TEST"));
    text(4, 4, PSTR("PRACTICE ALL OPPONENTS"));
    for(u8 i = 0; i < 14; ++i) text(5, 6 + i, names[i]);
    vram[(u16)(6 + core_test_match) * 30 + 3] = 37;
    text(3, 22, PSTR("UP DOWN CHOOSE  START GO"));
    text(4, 24, PSTR("PROVISIONAL FIGHT LOGIC"));
    text(4, 26, PSTR("PRACTICE DOES NOT SAVE"));
}
static void start(void) {
    PO_StartMatch(&core, core_test_match);
    core_test_ticks = core_test_missed = 0;
    memset(vram, 0, VRAM_SIZE);
    text(4, 1, names[core_test_match]);
    text(1, 3, PSTR("MAC")); text(17, 3, PSTR("OPPONENT"));
    text(1, 7, PSTR("ROUND")); text(17, 7, PSTR("SECONDS"));
    text(1, 10, PSTR("HEARTS")); text(17, 10, PSTR("STARS"));
    text(1, 13, PSTR("MAC ACTION")); text(17, 13, PSTR("OPP ACTION"));
    text(1, 16, PSTR("PHASE")); text(17, 16, PSTR("COUNT"));
    text(1, 19, PSTR("TICKS")); text(17, 19, PSTR("MISSED"));
    text(2, 22, PSTR("A B PUNCH   UP HIGH PUNCH"));
    text(2, 24, PSTR("LEFT RIGHT DODGE"));
    text(2, 26, PSTR("START STAR   SELECT MENU"));
    core_test_page = 1;
    core_test_last_vsync = GetVsyncCounter();
}
static u8 buttons(u16 joy) {
    u8 result = 0;
    if(joy & BTN_A) result |= PO_INPUT_A;
    if(joy & BTN_B) result |= PO_INPUT_B;
    if(joy & BTN_UP) result |= PO_INPUT_UP;
    if(joy & BTN_DOWN) result |= PO_INPUT_DOWN;
    if(joy & BTN_LEFT) result |= PO_INPUT_LEFT;
    if(joy & BTN_RIGHT) result |= PO_INPUT_RIGHT;
    if(joy & BTN_START) result |= PO_INPUT_START;
    return result;
}
static void draw(void) {
    bar(1, 5, frame.mac_stamina); bar(17, 5, frame.opponent_stamina);
    number(1, 8, frame.round); number(17, 8, (u16)frame.timer_min * 60 + frame.timer_sec);
    number(1, 11, frame.mac_hearts); number(17, 11, frame.mac_stars);
    number(1, 14, frame.mac_action); number(17, 14, frame.opponent_action);
    number(1, 17, core.round_flow.phase); number(17, 17, core.round_flow.count);
    number(1, 20, core_test_ticks); number(17, 20, core_test_missed);
}
static void mark_stack(void) {
    extern u8 __heap_start;
    u8 saved = SREG;
    cli();
    u8 *end = (u8 *)(SP - 32);
    for(u8 *p = &__heap_start; p < end; ++p) *p = 0xA5;
    SREG = saved;
}
int main(void) {
    u16 previous = 0;
    mark_stack();
    SetTileTable(core_font);
    PO_Init(&core);
    menu();
    core_test_ready = 0xA5;
    for(;;) {
        WaitVsync(1);
        u16 joy = ReadJoypad(0), pressed = joy & ~previous;
        previous = joy;
        if(!core_test_page) {
            if((pressed & BTN_UP) && core_test_match) { --core_test_match; menu(); }
            else if((pressed & BTN_DOWN) && core_test_match < 13) { ++core_test_match; menu(); }
            else if(pressed & BTN_START) start();
            continue;
        }
        if(pressed & BTN_SELECT) { menu(); continue; }
        u16 now = GetVsyncCounter(), elapsed = now - core_test_last_vsync;
        core_test_last_vsync = now;
        if(elapsed > 1) core_test_missed += elapsed - 1;
        PO_SetInput(&core, buttons(joy));
        PO_Frame(&core, &frame);
        ++core_test_ticks;
        core_test_action = frame.mac_action;
        core_test_opponent_action = frame.opponent_action;
        core_test_phase = core.round_flow.phase;
        core_test_mac_health = frame.mac_stamina;
        core_test_opp_health = frame.opponent_stamina;
        core_test_graphics_valid = frame.fight_graphics_valid;
        /* Observe the full render interface so LTO retains the same data
         * preparation that a future graphics renderer will consume. */
        __asm__ __volatile__("" : : "r"(&frame) : "memory");
        draw();
    }
}
