#ifndef PO_NATIVE_DIRECT_COMMANDS_H
#define PO_NATIVE_DIRECT_COMMANDS_H
#include "PunchOutNativeSourceCache.h"
#include "PunchOutNativeRowCommand.h"

#define PO_DIRECT_COMMAND_FORMAT 1
#define PO_DIRECT_COMMAND_IO 2
#define PO_DIRECT_COMMAND_WINDOW 3
#define PO_DIRECT_COMMAND_PHASE 4
#define PO_DIRECT_COMMAND_CACHE 5

/* Semantic source IDs, never legacy physical-address OP records. Drawing
 * addresses are AVR word PCs. x is the hybrid canvas coordinate16..143. */
typedef struct {u32 id;u16 a,b;u8 x,ax,bx;} PO_NativeDirectRow;
typedef struct {u16 command;u8 initial_trim,erase_gap;} PO_NativeDirectField;

/* Exact conversion from an NR52 program, or a live fallback ID/canvasX.
 * Coordinate wrap precedes scroll, as in the original row selector. Input
 * font/viewport ownership must be established upstream. Failure is atomic. */
u8 PO_NativeDirectCommands_Row(const PO_NativeRowProgram *row,
    const PO_NativeRowView *view,u32 fallback_id,u8 fallback_x,
    PO_NativeDirectRow *to);

/* Caller state plus a separate10..250-byte batch (multiple of10). The batch
 * must not alias state, cache, reader or the cache's448-byte hash workspace.
 * Sources are pinned before eviction. No static SRAM or publication here.
 * The frontend must prove an exclusive, sufficiently long preparation window;
 * detecting expiry cannot make already-mutated cache pixels safe for reuse. */
typedef struct {
    PO_NativeSourceCache *cache;
    u8 *batch;
    u16 front,back,command,zero_id,blank;
    u8 seed[3],previous[6],pending[18];
    u8 epoch,error,phase,rows,used,capacity,initial_trim,erase_start,wide;
} PO_NativeDirectCommands;

/* Read SC57 command addresses and validate PN52's canonical blank-source ID.
 * Init failure leaves state and batch unchanged. */
u8 PO_NativeDirectCommands_Init(PO_NativeDirectCommands *state,
    PO_NativeSourceCache *cache,u16 blank,u8 *batch,u8 capacity);
/* Select SC57 buffer0/1 and clear policy. Begin also begins source pinning. */
u8 PO_NativeDirectCommands_Begin(PO_NativeDirectCommands *state,
    u8 buffer,u8 erase_start,u8 wide);
/* Supply exactly144 semantic rows in natural Y80..223 order. The builder
 * emits OP(current),actors(previous),trim(current), storing the Y80 seed
 * last. A retained complete source avoids a repeated metadata description.
 * Expanded misses are patched only after all future sources are pinned. */
u8 PO_NativeDirectCommands_Push(PO_NativeDirectCommands *state,
    const PO_NativeDirectRow *row);
/* Add the eight blank terminal rows and seed; resolve and patch expanded
 * misses; commit cache tags; return validated field metadata. No front
 * pointer changes. Failure leaves *field unchanged and forbids publication. */
u8 PO_NativeDirectCommands_Finish(PO_NativeDirectCommands *state,
    PO_NativeDirectField *field);
/* AVR adapter: atomic front/initial-trim/gap publication, then close window.
 * Requires successful Finish and unchanged admission/epoch. The actual
 * frontend still owns admission timing, graphics inputs and ISR exclusion. */
u8 PO_NativeDirectCommands_Publish(PO_NativeDirectCommands *state);
#endif
