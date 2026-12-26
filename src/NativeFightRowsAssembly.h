#pragma once
#include "NativeFightRows.h"
#include "NativeMapperBatch.h"

/* Same semantic/alias/atomic-output contract as MemoMapperBuild, with the
 * coordinator in AVR assembly. Mandatory MapperBatch_Begin before each new
 * immutable OAM/shadow/image; reader cache at work432..447, work capacity432.
 * Shared arena lifetime and final frontend admission still belong to caller.
 */
u8 PO_NativeFightRows_AssemblyBuild(PO_NativeRowStorage*,const PO_NativeRowSource*,
    u8 top,u8 tired,u16 fallback_id,u8 fallback_x,u8 *work,u16 capacity,
    PO_NativeDirectRow *to);
