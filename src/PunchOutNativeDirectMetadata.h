#pragma once
#include "PunchOutNativeRowStorage.h"

/* Explicit PN52/NR52 entry point. The shared lookup/predictor grammar and
 *28-byte state are unchanged, but normal/tired operands are TR47 IDs. They
 * MUST use NativeDirectRecords, never the legacy physical-address builder.
 * The ordinary NativeRowStorage_Init continues to reject PN52 images. */
u8 PO_NativeDirectMetadata_Init(PO_NativeRowStorage *state,u8 *cache);
