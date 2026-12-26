#pragma once
#include "NativeFightPrepare.h"

/* Private callback state. It deliberately shares the first ten byte offsets
 * of the checked plan ABI, but is a distinct type and lifecycle. */
typedef struct {
    PO_NativeDirectCommands *commands;
    const PO_NativeForegroundRows *foreground;
    u16 command;
    u8 epoch,error,phase,rows,capacity,log,buffer;
} PO_NativeFightStream;

typedef struct {
    PO_NativeFightStream *stream;
    PO_NativeDirectCommands *commands;
    PO_NativeForegroundIndex *index;
    PO_NativeForegroundRows *foreground;
    PO_NativeRowStorage *reader;
    const PO_NativeRowSource *source;
    u8 *work;
    u16 capacity;
    u8 top,tired,buffer,erase_start,wide;
} PO_NativeFightStreamJob;

/* Compose and Push each exact semantic row directly; no compact SPI plan.
 * Requires a row/FG arena448 DISJOINT from the cache's hash arena448. The
 * caller may reclaim the old SRAM command array in a native frontend, but
 * this API allocates nothing and does not establish complete target fit.
 * The existing batch is partitioned for input and command output. Its full
 * capacity is restored on every admitted exit, including transfer failures.
 * Failure preserves *field and forbids publication. Immutable inputs,
 * exclusive retired-raster ownership and deadline/IRQ proof remain required.
 */
u8 PO_NativeFightStream_Run(const PO_NativeFightStreamJob*,PO_NativeDirectField*);
