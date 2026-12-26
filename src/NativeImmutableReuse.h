#pragma once
#include "NativeImmutableSources.h"
#include "PunchOutNativeDirectCommands.h"
#define PO_IMMUTABLE_REUSE_DIRECTORY 130464UL
#define PO_IMMUTABLE_REUSE_COLD 1
#define PO_IMMUTABLE_REUSE_HIT 2
#define PO_IMMUTABLE_REUSE_PARTIAL 3
typedef struct {
    const PO_NativeImmutableSources *catalog;
    u32 base;
    u16 generation;
    u8 match,epoch,error,phase,owner,buffer,ready,mode,mask[18];
} PO_NativeImmutableReuse;
/* Generated flash table paired to this exact allocated asset build. */
u32 PO_NativeImmutableReuse_Base(u8 match);
u8 PO_NativeImmutableReuse_Init(PO_NativeImmutableReuse*,const PO_NativeImmutableSources*,u16 generation);
/* cfg32: match,height,lowFE,highFE,top,bottom,tired,generation16,buffer,
 * erase,wide,command16,sourceRows16,zeroID16,blankPC16,meta24,metaBytes16,
 * zeroAddress24,version1,three zero bytes. Init binds immutable image/font/
 * reader lifetime. Every command writer must Invalidate before writing.
 * Caller owns disjoint state34,cfg32,OAM256,work448,field4. Partial private
 * work is allowed on failure, never publication or caller field output.
 */
u8 PO_NativeImmutableReuse_Probe(PO_NativeImmutableReuse*,const u8 *cfg,const u8 *oam,u8 *work,PO_NativeDirectField*);
u8 PO_NativeImmutableReuse_Latch(PO_NativeImmutableReuse*,const u8 *current30,u8 *work);
u8 PO_NativeImmutableReuse_Invalidate(PO_NativeImmutableReuse*);
u8 PO_NativeImmutableReuse_Commit(PO_NativeImmutableReuse*,const u8 *cfg,const u8 *oam,
    const u8 *latch30,const PO_NativeDirectField*,u8 *work);
u8 PO_NativeImmutableReuse_Count(const PO_NativeImmutableReuse*);
