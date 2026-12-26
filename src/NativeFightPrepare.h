#pragma once
#include "NativeFightPlan.h"
#include "PunchOutNativeForegroundFixed.h"

/* All state is caller-owned and disjoint. The single448-byte workspace is
 * reused in order: foreground resolution, mapper/row preparation, source
 * hash. Init the resident FG64 index, row reader, records/cache/commands once
 * for the image/match. Begin each immutable field only after its old raster
 * has retired, with exclusive SPI and a proven sufficient window. */
typedef struct {
    PO_NativeFightPlan *plan;
    PO_NativeDirectCommands *commands;
    PO_NativeForegroundIndex *index;
    PO_NativeForegroundRows *foreground;
    PO_NativeRowStorage *reader;
    const PO_NativeRowSource *source;
    u8 *work;
    u16 capacity;
    u8 top,tired,buffer,erase_start,wide;
} PO_NativeFightPrepare;

/* Builds the actual foreground table, complete semantic field, sources and
 * raster commands. Final failure leaves *field unchanged; partial private
 * staging/cache writes still forbid publication. No Publish, game update or
 * clock advancement. The caller owns Working/Present and field admission. */
u8 PO_NativeFightPrepare_Run(const PO_NativeFightPrepare*,PO_NativeDirectField*);
