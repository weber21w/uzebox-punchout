#pragma once
#include "NativeImmutableReuse.h"
#include "NativeImmutableCommands.h"
/* Private partial-Visit emitter. The checked runner owns batch250, capacity
 * 10..90 in multiples of10, and a stable catalog/OAM/mask. Begin commands
 * normally, clear reserved[0..1], then visit masked rows in increasing order.
 * reserved0=pending actors, reserved1=their row index. Each complete dirty
 * run flushes; success at the end requires used==pending==0. Full records
 * rewrite their existing trim21, never terminal/clean source/actor bytes.
 */
u8 PO_NativeImmutableBatchPatch_Row(PO_NativeImmutableReuse*,PO_NativeImmutableCommands*,u8 y,const PO_NativeDirectRow*);
u8 PO_NativeImmutableBatchPatch_Window(PO_NativeImmutableReuse*,PO_NativeImmutableCommands*);
u8 PO_NativeImmutableBatchPatch_Write(PO_NativeImmutableReuse*,PO_NativeImmutableCommands*,u16 offset,const u8*,u8 bytes);
u8 PO_NativeImmutableBatchPatch_Fail(PO_NativeImmutableReuse*,PO_NativeImmutableCommands*,u8 error);
