#pragma once
#include "NativeImmutableSources.h"
#include "PunchOutNativeDirectCommands.h"
/* Same temporal ten-byte raster commands, now using permanent complete rows.
 * Sources and their state are immutable after Init. The frontend owns the
 * admitted preparation window and must prove the complete field deadline.
 * Exactly one back command buffer may be written; failed fields are never
 * publishable. No cache tags, pixel writes or miss-resolution pass exist.
 */
typedef struct {
    PO_NativeImmutableSources *sources;
    u8 *batch;
    u16 front,back,command,zero_id,blank;
    u8 seed[3],previous[6],owner,buffer,reserved[16];
    u8 epoch,error,phase,rows,used,capacity,initial_trim,erase_start,wide;
} PO_NativeImmutableCommands;
u8 PO_NativeImmutableCommands_Init(PO_NativeImmutableCommands*,PO_NativeImmutableSources*,u16 blank,u8 *batch,u8 capacity);
u8 PO_NativeImmutableCommands_Begin(PO_NativeImmutableCommands*,u8 buffer,u8 erase_start,u8 wide);
u8 PO_NativeImmutableCommands_Push(PO_NativeImmutableCommands*,const PO_NativeDirectRow*);
u8 PO_NativeImmutableCommands_Finish(PO_NativeImmutableCommands*,PO_NativeDirectField*);
u8 PO_NativeImmutableCommands_Publish(PO_NativeImmutableCommands*);
