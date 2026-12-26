#pragma once
#include <uzebox.h>

/* Reads original table bytes at NES CPU addresses. bank is the opponent's
 * $8000-$9FFF bank; $A000-$FFFF is fixed. RAM reads are handled internally.
 * The caller must supply all table ranges referenced by the native RAM state.
 * This interface permits compact flash tables or SPI storage without a ROM
 * interpreter or an extra copy of NES RAM. */
typedef u8 (*PO_ContactRead)(void *context, u8 bank, u16 address);
#define PO_CONTACT_OK 0
#define PO_CONTACT_BAD_MEMORY 1
#define PO_CONTACT_LIMIT 2

/* Bank $07:$805D, including the fixed-bank freeze/referee and combo callbacks.
 * Requires $800 bytes of native RAM and a valid reader. No static RAM.
 * LIMIT denotes a malformed cyclic combo stream; RAM may already be changed.
 * Native pending health/hearts/score need the separate reward frame updates. */
u8 PO_NativeContact_Frame(u8 *ram, u16 size, void *context, PO_ContactRead read);
/* Exposed to validate the three fixed-bank callback bodies independently. */
u8 PO_NativeContact_ComboStart(u8 *ram, u16 size, void *context, PO_ContactRead read);
u8 PO_NativeContact_ComboNext(u8 *ram, u16 size, void *context, PO_ContactRead read);
u8 PO_NativeContact_Referee(u8 *ram, u16 size, void *context, PO_ContactRead read);
