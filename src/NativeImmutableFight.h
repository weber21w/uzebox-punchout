#pragma once
#include "NativeImmutableCommands.h"
#include "NativeForegroundRowsSRAM.h"
#include "NativeFightTraversal.h"
typedef struct {
    PO_NativeImmutableCommands *commands;
    PO_NativeForegroundSRAM *foreground;
    u8 epoch,rows,error,phase,events[18];
} PO_NativeImmutableStream;
typedef struct {
    PO_NativeImmutableStream *stream;
    PO_NativeImmutableCommands *commands;
    PO_NativeForegroundIndex *index;
    PO_NativeForegroundSRAM *foreground;
    PO_NativeRowStorage *reader;
    const PO_NativeRowSource *source;
    u8 *work;
    u16 capacity;
    u8 top,tired,buffer,erase_start,wide;
} PO_NativeImmutableFightJob;
/* Live FG64 -> SRAM, mapper/glyph/class/NR54 -> rows -> back commands.
 * Caller owns immutable image/OAM/shadow/catalog, all disjoint arenas and
 * admitted window/deadline. Source reader cache may occupy work432..447.
 * Failure can leave partial private foreground/commands; no publication,
 * game tick or caller field output occurs. Publish only a successful field.
 */
u8 PO_NativeImmutableFight_Run(const PO_NativeImmutableFightJob*,PO_NativeDirectField*);
u8 PO_NativeImmutableFight_Visit(void*,u8 y,u8 phase,PO_NativeDirectRow*);
