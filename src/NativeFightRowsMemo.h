#pragma once
#include "NativeFightRows.h"

#define PO_NATIVE_FIGHT_MEMO_WORK_BYTES 368

/* Per-preparation glyph memo occupies work348..367. Begin must precede
 * every new OAM/shadow/image, even when the same pointer and epoch recur.
 * OAM/shadow are immutable until the preparation ends. Work0..347 is scratch;
 * the reader's 16-byte cache must remain outside work0..367. All work is
 * private to admitted preparation, and an IRQ touching it must change epoch.
 * No persistent SPI/static SRAM allocation and no pixel or timing changes.
 */
u8 PO_NativeFightRows_MemoBegin(u8 *work,u16 capacity);
u8 PO_NativeFightRows_MemoBuild(PO_NativeRowStorage*,const PO_NativeRowSource*,
    u8 top,u8 tired,u16 fallback_id,u8 fallback_x,u8 *work,u16 capacity,
    PO_NativeDirectRow *to);
