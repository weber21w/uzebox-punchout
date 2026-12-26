#pragma once
#include "NativeFightStream.h"

typedef struct {
    PO_NativeFightStream base;
    u8 events[18];
} PO_NativeFightEvents;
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
} PO_NativeFightEventsJob;

/* Same streaming lifecycle; eighteen extra caller-owned event bytes.
 * The immutable Visit preserves work34..340 for the exact foreground key.
 * Dead mapper bytes388..397 hold its private memo metadata. Begin invalidates
 * this memo on EVERY preparation; no reuse across changed OAM/shadow/image.
 */
u8 PO_NativeFightEvents_Run(const PO_NativeFightEventsJob*,PO_NativeDirectField*);
