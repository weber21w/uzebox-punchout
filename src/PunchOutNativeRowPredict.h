#ifndef PO_NATIVE_ROW_PREDICT_H
#define PO_NATIVE_ROW_PREDICT_H

#include <uzebox.h>
#if PO_NATIVE_ROW_STORAGE
#include "PunchOutNativeRowStorage.h"
#endif

#define PO_ROW_SPI 1
#define PO_ROW_A 2
#define PO_ROW_B 4
#define PO_ROW_KO 8
#define PO_ROW_SCROLL 16

/* Raw calibrated word addresses and relative byte positions, before applying
 * the live glyph origin/camera. No new static SRAM is allocated by this API. */
typedef struct {
    u32 normal, tired;
    u16 a, b;
    u8 ax, bx, sx, flags;
} PO_NativeRowProgram;

typedef struct {
    u16 at,end;
    u8 bits,left,bad;
#if PO_NATIVE_ROW_STORAGE
    PO_NativeRowStorage *reader;
#endif
} PO_NativeRowPredictCursor;

/*25 bytes on AVR (27 with PO_NATIVE_ROW_STORAGE). A publisher consumes rows
 * this state and one16-byte result instead of decoding the vector eight times.
 * On an error discard the incomplete inactive command buffer; never publish it.
 * This does not itself establish a safe command-buffer ownership protocol. */
typedef struct {
    PO_NativeRowProgram previous;
    PO_NativeRowPredictCursor cursor;
    u8 remaining;
    u8 failed;
} PO_NativeRowPredictState;

/* Backend supplies a bounded logical metadata byte. SPI block/segment mapping
 * and cache ownership belong to the caller; no live backend is implied here. */
#if !PO_NATIVE_ROW_STORAGE
u8 PO_NativeRowPredict_Read(u16 address);
#endif

/* Decode the complete independent payload and return one row. On malformed
 * input, return zero without changing *to. Payload does not include its size
 * and count bytes. Caller owns source/destination separation. */
#if PO_NATIVE_ROW_STORAGE
u8 PO_NativeRowPredict_DecodeStorage(PO_NativeRowStorage *reader,
    u16 address,u8 bytes,u8 count,u8 selected,PO_NativeRowProgram *to);
u8 PO_NativeRowPredict_BeginStorage(PO_NativeRowPredictState *state,
    PO_NativeRowStorage *reader,u16 address,u8 bytes,u8 count);
#else
u8 PO_NativeRowPredict_Decode(u16 address,u8 bytes,u8 count,u8 selected,PO_NativeRowProgram *to);
#endif

u8 PO_NativeRowPredict_Begin(PO_NativeRowPredictState *state,
                           u16 address,u8 bytes,u8 count);
/* Returns one row, zero on error/end. A malformed row leaves *to unchanged.
 * The final row is returned only after checking complete payload consumption
 * and zero padding. State/source/result must not overlap. */
u8 PO_NativeRowPredict_Next(PO_NativeRowPredictState *state,
                          PO_NativeRowProgram *to);

#endif
