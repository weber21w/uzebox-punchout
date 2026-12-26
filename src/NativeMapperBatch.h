#pragma once
#include "NativeMapperBackground.h"

#define PO_NATIVE_MAPPER_BATCH_WORK_BYTES 432
/* Same448-byte caller arena: scratch0..239, glyph memo348..367,
 * mapper368..431, metadata reader432..447. Begin is mandatory for EACH new
 * immutable OAM/shadow/image, even with repeated pointers/epoch values.
 * No static RAM/SPI allocation. Begin resets both glyph memo valid bytes.
 * It may destroy private scratch on IO/window failure; invalid arguments
 * leave it unchanged. Never reuse this cache after another workspace phase.
 */
u8 PO_NativeMapperBatch_Begin(u8 *work,u16 capacity,const u8 *oam,
    u8 height,u8 top,u8 bottom);
/* Exact original high latch before background fetches on y1..240. Requires
 * the successful Begin's OAM/height/top/bottom and admitted epoch. FF invalid.
 * Pure RAM/LPM leaf, no saved regs/SPI. Caller still checks final admission
 * before publishing a row, since any returned value can be interrupted.
 */
u8 PO_NativeMapperBatch_LineHigh(const u8 *work,const u8 *oam,u8 y,
    u8 height,u8 top,u8 bottom);
