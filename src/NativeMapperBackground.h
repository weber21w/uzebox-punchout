#pragma once
#include "PunchOutNativeMapper.h"

/* Original fight nametables: fixed FD/FE cells plus the live 211-byte tile
 * shadow. Valid for the original NT1/zero-vertical-scroll fight viewport.
 * BackgroundHigh returns the latch after all 34 background fetches. Every
 * such window includes a fixed trigger, so it does not inherit the incoming
 * latch. The shadow/image must remain stable for the entire call.
 */
u8 PO_NativeMapper_BackgroundHigh(u8 band,u8 scroll);
/* The sprite-zero split changes coarse and fine scroll at different points. */
u8 PO_NativeMapper_Viewport(const u8 *oam,u8 y,u8 top,u8 bottom);
/* High latch after this line's first-eight/dummy sprite fetches, before its
 * background prefetches. y1..240. FF means invalid. No static SRAM or pixels.
 */
u8 PO_NativeMapper_LineHigh(const u8 *oam,u8 y,u8 height,u8 top,u8 bottom);
