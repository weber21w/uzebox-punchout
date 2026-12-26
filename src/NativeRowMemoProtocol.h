#pragma once
#include "NativeRowMemo.h"

#define PO_ROW_MEMO_FORMAT 1
#define PO_ROW_MEMO_IO 2
#define PO_ROW_MEMO_WINDOW 3
#define PO_ROW_MEMO_PHASE 4
#define PO_ROW_MEMO_MISS 1
#define PO_ROW_MEMO_HIT 2

/* Portable transaction specification; not selected in the production build.
 * Exactly32 bytes. The eventual runner must validate all object/arena spans,
 * preserve immutable inputs, and pin/resolve every semantic ID each field.
 * Init clears validity after every image/reader/font lifetime change.
 */
typedef struct {
    u32 base;
    u16 rows,generation;
    u8 match,epoch,error,phase,ready,next;
    u8 mask[18];
} PO_NativeRowMemoState;
typedef char PO_RowMemo_state_size[(sizeof(PO_NativeRowMemoState)==32)?1:-1];

u8 PO_NativeRowMemoReference_Init(PO_NativeRowMemoState*,u8 match,u16 generation,u16 source_rows);
/* cfg9:match,height,lowFE,highFE,top,bottom,tired,generationLo/Hi.
 * Work448 is disposable and disjoint from state,cfg9,OAM256. Begin transports
 * the old keys in phases and invalidates persisted validity before mutation.
 */
u8 PO_NativeRowMemoReference_Begin(PO_NativeRowMemoState*,const u8 *cfg9,const u8 *oam,u8 *work448);
/* All144 rows must be completed naturally in Y80..223 order. A miss leaves
 * output/state.next unchanged and requires Store after normal production.
 * A hit restores the full11B semantic row and advances. No source pointers
 * are cached. High/viewport mismatch is a miss even when mask bit is clean.
 */
u8 PO_NativeRowMemoReference_Load(PO_NativeRowMemoState*,u8 y,u8 high,u8 viewport,u8 *row11);
u8 PO_NativeRowMemoReference_Store(PO_NativeRowMemoState*,u8 y,u8 high,u8 viewport,const u8 *row11);
u8 PO_NativeRowMemoReference_Commit(PO_NativeRowMemoState*);
