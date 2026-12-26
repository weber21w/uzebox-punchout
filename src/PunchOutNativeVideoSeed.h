#pragma once
#include <uzebox.h>

#define PO_VIDEO_SEED_BYTES 292
#define PO_VIDEO_SEED_ARGUMENT 1
#define PO_VIDEO_SEED_FORMAT 2
#define PO_VIDEO_SEED_IO 3
#define PO_VIDEO_SEED_INTERRUPTED 4

/* Load a match-tagged NV51 directory/VH50 seed from the current PN45 image.
 * The shared NativeRowStorage physical/epoch provider handles actual SPI.
 * RAM's logical size is2048 even with physical816-byte packed RAM: only the
 * documented32 zero-page graphics registers are written. OAM is a separate
 * caller-owned256-byte page, not a static allocation or a published buffer.
 * The image is immutable during this call; RAM/OAM/stack must survive IRQs.
 *
 * Returns0 on success. Every failure preserves ALL RAM. OAM may be partially
 * loaded on an IO/interruption failure, so the caller must not activate or
 * publish a failed handoff. Three whole-load attempts bound epoch recovery.
 * Source/destinations must not alias. This is initialization only: never use
 * it to resynchronize a running bout. No static SRAM or EEPROM.
 */
u8 PO_NativeVideoSeed_Load(u8 match,u8 *ram,u16 logical_size,u8 *oam);
