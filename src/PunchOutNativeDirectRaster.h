#ifndef PO_NATIVE_DIRECT_RASTER_H
#define PO_NATIVE_DIRECT_RASTER_H
#include "PunchOutNativeDirectRecords.h"

#define PO_DIRECT_RASTER_RAW 1
#define PO_DIRECT_RASTER_MASKED 2
#define PO_DIRECT_RASTER_EXPAND 3
#define PO_DIRECT_RASTER_ZERO 4
typedef struct {
    u32 address;
    u8 kind,code;
} PO_NativeDirectRasterPlan;

/* Classify a source for the experimental hybrid raster. x is the canvas
 * position (the old OP command x minus eight). erase_start is the mixer's
 * four-cell clear cursor (0..48, or0..64 in wide fields). Wide fields also
 * erase the right edge208..223.
 * MASKED reads19 bytes starting prefix bytes before the literal, writes the
 * exact64-pixel row and omits only erase cells covered by that full window.
 * RAW reads an immutable full22-byte source. EXPAND/ZERO require a separate
 * complete22-byte source before publication; this API supplies no cache,
 * buffer ownership, timing proof, SPI mutation, or command publication.
 * Malformed input returns zero without changing *to. */
u8 PO_NativeDirectRaster_Plan(const PO_NativeDirectSpan *source,u8 x,
    u8 erase_start,u8 wide,PO_NativeDirectRasterPlan *to);
#endif
