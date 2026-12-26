#pragma once
#include <uzebox.h>

/* Bank $0B:$8020. The caller supplies the original tile-stream bytes and a
 * persistent PPU-addressed tile sink; no image or pose-number lookup is used.
 * $63/$64 and $66/$67 must already have been resolved by MacPose. Consume at
 * the next NMI's drawing stage, before sequencing the next gameplay update.
 * Writes must remain ordered: later columns can replace earlier tiles.
 * The sink owns its storage (normally SPI RAM); this decoder has no static RAM.
 */
/* Fixed hooks keep indirect-call/context state off the AVR stack. */
u8 PO_NativeTiles_Read(u16 address);
void PO_NativeTiles_Write(u16 ppu_address, u8 tile);
#define PO_NATIVE_TILES_OK 0
#define PO_NATIVE_TILES_BAD_MEMORY 1
#define PO_NATIVE_TILES_LIMIT 2

u8 PO_NativeTiles_Consume(u8 *ram, u16 size);
