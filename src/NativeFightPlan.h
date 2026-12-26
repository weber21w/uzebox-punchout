#pragma once
#include "NativeFightTraversal.h"
#include "PunchOutNativeForegroundRows.h"

#define PO_FIGHT_PLAN_FORMAT 1
#define PO_FIGHT_PLAN_WINDOW 2
#define PO_FIGHT_PLAN_IO 3
#define PO_FIGHT_PLAN_PHASE 4
#define PO_FIGHT_PLAN_ROW 5
#define PO_FIGHT_PLAN_COMMAND 6
#define PO_FIGHT_PLAN_OFFSET 224
#define PO_FIGHT_PLAN_BYTES 1296

/* Caller-owned plan, no allocation. Batch is the command builder's existing
 * 10..250-byte buffer; row staging uses its largest multiple of9. Init expects
 * initialized commands/cache/records and a successful foreground Fill/Ready.
 * Only the selected INACTIVE command buffer may be used, after its old raster
 * has retired. The caller must prove exclusive preparation and its deadline.
 * Plan, states, source/OAM, batch and shared workspace must survive IRQs.
 */
typedef struct {
    PO_NativeDirectCommands *commands;
    const PO_NativeForegroundRows *foreground;
    u16 command;
    u8 epoch,error,phase,rows,used,limit,buffer;
} PO_NativeFightPlan;

/* Validate SC57 addresses against initialized objects. Failure is atomic. */
u8 PO_NativeFightPlan_Init(PO_NativeFightPlan*,PO_NativeDirectCommands*,
    const PO_NativeForegroundRows*,u8 buffer);
/* Mapper Begin must already have prepared this immutable field. Consumes all
 * 144 exact semantic rows into nine-byte records at command+224, using real
 * foreground table reads and batched SPI writes. Shared448-byte arena remains
 * mapper/row scratch until this succeeds. The reader's cached-metadata tag is
 * invalidated before that workspace can become a hash, including same-epoch
 * retries. Partial staging on failure is private.
 */
u8 PO_NativeFightPlan_Stage(PO_NativeFightPlan*,PO_NativeRowStorage*,
    const PO_NativeRowSource*,u8 top,u8 tired,u8 *work,u16 capacity);
/* Begin now replaces mapper scratch with the source-cache hash. Read each
 * compact row BEFORE Push emits its previous command; Finish emits terminal
 * rows/seed and resolves misses. Consume invalidates the stage before mutation.
 * Failure leaves *field unchanged and forbids publication. No Publish call,
 * game update, field clock, OAM mutation or source approximation occurs here.
 */
u8 PO_NativeFightPlan_Consume(PO_NativeFightPlan*,u8 erase_start,u8 wide,
    PO_NativeDirectField *field);
