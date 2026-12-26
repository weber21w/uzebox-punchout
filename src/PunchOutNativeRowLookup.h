#ifndef PO_NATIVE_ROW_LOOKUP_H
#define PO_NATIVE_ROW_LOOKUP_H
#include "PunchOutNativeRowStorage.h"

#define PO_ROW_SELECTION_BLANK 1
typedef struct {
    u16 address;
    u8 bytes,count,index,mask,flags;
} PO_NativeRowSelection;

/* Exact glyph/origin/fine-row key from PO_NativeRow_Key, and the complete
 * sprite key from PO_NativeRow_Foreground (or null/zero for no foreground).
 * Returns a bounded predictor payload descriptor; its index is the ordinal
 * within mask, not the absolute fineY. Blank selections have no payload.
 * A zero return leaves *to unchanged. storage.error distinguishes malformed
 * metadata/IO from an unknown input. Decoding/publication is a separate step.
 * No static SRAM or trace/context/frame identifiers are used. */
u8 PO_NativeRowLookup_Find(PO_NativeRowStorage *storage,const u8 *key,
                         const u8 *foreground,u16 foreground_bytes,
                         PO_NativeRowSelection *to);
#endif
