#pragma once
#include "PunchOutNativeRow.h"

/* Exact ordered sprite geometry relevant to one opaque background strip.
 * Each five-byte entry is bank,tile,phase,priority/flips,relativeX+7. Palette
 * bits do not affect opacity. Sprite order and behind-background ownership
 * are retained. No CHR reads, hashing, pixels, static SRAM or publication.
 */
#define PO_ROW_MASK_BAD 65535
u16 PO_NativeRowMask_Key(const PO_NativeRowSource *source,u8 origin,u8 width,
                        u8 *to,u16 capacity);
