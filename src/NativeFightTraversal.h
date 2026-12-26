#pragma once
#include "NativeFieldBatch.h"

/* Before each row, phase0 supplies row.id and row.x from the same admitted
 * foreground table. After exact composition, phase1 consumes the full row.
 * Outputs are PRIVATE preparation staging, not published raster commands.
 * A failure can leave partial private staging and forbids publication.
 *
 * Begin must already have prepared this immutable OAM/shadow/image. During
 * Visit, callbacks must preserve reader configuration, OAM, shadow, scratch,
 * source scalars and exclusive SPI ownership; a callback may use the reader
 * API but must not reuse the shared row workspace. Epoch/open are checked
 * before and after callbacks. No callback may publish or advance gameplay.
 * Caller-owned work remains432 bytes plus separate16-byte reader cache.
 * Source is copied once: the original source and its y remain unchanged.
 */
typedef u8 (*PO_NativeFightVisitor)(void *context,u8 y,u8 phase,
    PO_NativeDirectRow *row);
u8 PO_NativeFightRows_Visit(PO_NativeRowStorage*,const PO_NativeRowSource*,
    u8 top,u8 tired,u8 *work,u16 capacity,PO_NativeFightVisitor,void *context);

/* Original row API for strict entry validation/equivalence testing. */
u8 PO_NativeFightRows_TraversalBuild(PO_NativeRowStorage*,const PO_NativeRowSource*,
    u8 top,u8 tired,u16 fallback_id,u8 fallback_x,u8 *work,u16 capacity,
    PO_NativeDirectRow *to);
