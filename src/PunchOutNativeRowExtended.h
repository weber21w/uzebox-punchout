#ifndef PO_NATIVE_ROW_EXTENDED_H
#define PO_NATIVE_ROW_EXTENDED_H
#include "PunchOutNativeRowLookup.h"

/* The appended classes are pure Mac strips. Their solo programs may be used
 * when no in-front sprite rectangle intersects the strip. Behind-background
 * sprites still belong to the underlying foreground renderer, but cannot
 * hide an opaque Mac pixel. Unknown overlapping compositions return zero;
 * callers must not publish a partially prepared field on that result.
 *
 * Use this entry, rather than the base lookup, with extended NR52 images.
 * No trace/frame identifiers, opacity guesses, or static SRAM are used. */
u8 PO_NativeRowExtended_Find(PO_NativeRowStorage *storage,const u8 *key,
    const u8 *foreground,u16 foreground_bytes,PO_NativeRowSelection *to);
#endif
