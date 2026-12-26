#pragma once
#include "NativeFightEvents.h"
#include "NativeRowMemoProtocol.h"
/* Private integrated component; caller Init binds memo to the current image,
 * font/reader lifetime and direct-record namespace. No production selection.
 * Every row still goes through the checked command/source pinning callback.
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
    PO_NativeRowMemoState *memo;
} PO_NativeFightRowMemoJob;
u8 PO_NativeFightRowMemo_Run(const PO_NativeFightRowMemoJob*,PO_NativeDirectField*);
/* Private Visit entry: the runner proves owned/disjoint spans and immutable
 * reader/OAM/config. Public Visit/row Build retain their original contracts.
 */
u8 PO_NativeFightRowsMemo_Visit(PO_NativeRowStorage*,const PO_NativeRowSource*,
    u8 top,u8 tired,u8 *work,u16 capacity,PO_NativeFightVisitor,void*,PO_NativeRowMemoState*);
