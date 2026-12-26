#pragma once
#include "PunchOutNativeRowExtended.h"
#include "PunchOutNativeDirectCommands.h"
#include "PunchOutNativeRow.h"

#define PO_NATIVE_FIGHT_ROW_WORK_BYTES 348

/* Join live mapper/glyph/priority-key/NR52 predictor selection into a semantic
 * row for the paired command builder. source.scroll is the original bottom
 * viewport; top is its original upper viewport. No field/pose/frame selector
 * or expected pixels are accepted. The source-only fallback comes from the
 * exact foreground table for this same displayed OAM, not from a legacy pose.
 *
 * Caller owns stable OAM, shadow, image, reader/cache and work. The reader's
 * 16-byte cache must be outside work0..347 (it may use work348..363). This
 * work can precede source-cache Begin in the same 448-byte workspace; it
 * cannot coexist with that cache's live hash. Working OAM/state/work must
 * not overlap; output must not alias state/OAM/cache. Requires exclusive
 * admitted SPI preparation. No publication,
 * frame clock, persistent allocation, pixel approximation or static SRAM.
 * A failed/unknown/interrupted row leaves *to unchanged.
 */
u8 PO_NativeFightRows_Build(PO_NativeRowStorage *reader,
    const PO_NativeRowSource *source,u8 top,u8 tired,u16 fallback_id,
    u8 fallback_x,u8 *work,u16 capacity,PO_NativeDirectRow *to);
