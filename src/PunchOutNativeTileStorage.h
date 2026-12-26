#pragma once
#include <uzebox.h>

/* Native SPI prefix: sparse ROM pages occupy at most 22 pages. Ten fixed
 * pages hold the original Mac/referee streams plus a small persistent shadow
 * in the final page's unused tail. No extra SRAM cache is required. */
#define PO_NATIVE_TILE_PROGRAM 5632UL
#define PO_NATIVE_TILE_SOURCE 0x8A9B
#define PO_NATIVE_TILE_VIRTUAL 0xC800
#define PO_NATIVE_TILE_BYTES 2330
#define PO_NATIVE_TILE_SHADOW 7962
#define PO_NATIVE_TILE_SHADOW_BYTES 211
#define PO_NATIVE_TILE_PREFIX_BYTES 8192

/* A rectangle includes seven untouched cells to keep address mapping cheap.
 * 255 means the PPU address is outside the stored tile/attribute locations. */
u8 PO_NativeTiles_ShadowIndex(u16 ppu_address);
