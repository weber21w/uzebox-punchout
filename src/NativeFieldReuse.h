#pragma once
#include <uzebox.h>
#define PO_FIELD_REUSE_DIRECTORY 130464UL
#define PO_FIELD_REUSE_SLOT_BYTES 832
#define PO_FIELD_REUSE_BYTES 1664
#define PO_FIELD_REUSE_FORMAT 1
#define PO_FIELD_REUSE_IO 2
#define PO_FIELD_REUSE_WINDOW 3
#define PO_FIELD_REUSE_PHASE 4
#define PO_FIELD_REUSE_MISS 1
#define PO_FIELD_REUSE_HIT 2
/* Private transaction specification. Owned/disjoint state12,cfg32,OAM256,
 * work448,field4. Init binds immutable image/font/reader namespace lifetime.
 * Every writer of cached commands must first Prepare or invalidate/re-Init.
 * Paired source mutations use the dirty/tag protocol; no retained physical
 * source may change behind unchanged valid tags and a cleared dirty flag.
 * This is not selected in production; no physical admission is established.
 * cfg32: match,height,lowFE,highFE,top,bottom,tired,generationLo/Hi,
 * buffer,erase_start,wide,commandWordLo/Hi,pixels3,tags3,dirty3,
 * sourceRowsLo/Hi,zeroIdLo/Hi,blankPcLo/Hi,zeroAddress3.
 */
typedef struct {u32 base;u16 generation;u8 match,epoch,error,phase,owner,buffer;} PO_NativeFieldReuseState;
typedef char PO_FieldReuse_state_size[(sizeof(PO_NativeFieldReuseState)==12)?1:-1];
u8 PO_NativeFieldReuseReference_Init(PO_NativeFieldReuseState*,u8 match,u16 generation);
/* Probe checks full input identity, clean source-cohort tags and descriptor.
 * A hit changes field4 only after every transfer/window/owner check succeeds.
 * A miss needs Prepare before any command/pixel mutation. Prior failure
 * forces a miss on reentry even if a physical commit byte had completed.
 */
u8 PO_NativeFieldReuseReference_Probe(PO_NativeFieldReuseState*,const u8 *cfg32,const u8 *oam256,u8 *work448,u8 *field4);
u8 PO_NativeFieldReuseReference_Prepare(PO_NativeFieldReuseState*,const u8 *cfg32,const u8 *oam256,u8 *work448);
/* Only after successful full command Finish and source-pair Ready. */
u8 PO_NativeFieldReuseReference_Commit(PO_NativeFieldReuseState*,const u8 *cfg32,const u8 *field4,u8 *work448);
