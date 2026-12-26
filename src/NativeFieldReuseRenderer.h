#pragma once
#include "NativeFightEvents.h"
#include "NativeFieldReuse.h"
/* New private coordinator, not production-selected. Complete fields may skip
 * foreground/row production only after exact identity and source leases pass.
 * Foreground/reader scratch is invalid after return. Init is required after
 * every image/font/reader/command-writer lifetime change. Job/state and every
 * original renderer object/arena are owned and disjoint.
 */
typedef struct {
    PO_NativeFightEvents *stream;
    PO_NativeDirectCommands *commands;
    PO_NativeForegroundIndex *index;
    PO_NativeForegroundRows *foreground;
    PO_NativeRowStorage *reader;
    const PO_NativeRowSource *source;
    u8 *work;
    u16 capacity;
    u8 top,tired,buffer,erase_start,wide;
    PO_NativeFieldReuseState *reuse;
} PO_NativeFieldReuseJob;
u8 PO_NativeFieldReuse_Run(const PO_NativeFieldReuseJob*,PO_NativeDirectField*);
