#ifndef PO_NATIVE_ROW_COMMAND_H
#define PO_NATIVE_ROW_COMMAND_H
#include "PunchOutNativeRowPredict.h"

typedef struct {
    u16 blank;
    u8 origin,scroll,tired;
} PO_NativeRowView;

/* One semantic row, before the raster's one-line actor prefetch skew.
 * op is address16 plus X/bank flags; each drawing is word-address16 plus X.
 * No static SRAM, SPI I/O, ownership or front-buffer publication is supplied.
 */
typedef struct {u8 op[3],a[3],b[3];} PO_NativeRowCommand;

/* Convert an exact decoded row. Origin is the key's Mac origin when present,
 * otherwise its referee origin. The canonical position wraps BEFORE applying
 * camera displacement, as in the original row selector. The optional fallback
 * is the live opponent's three-byte OP record, used only without PO_ROW_SPI.
 * Reject unrepresentable coordinates/records; failure leaves *to unchanged.
 * Upstream still must prove actual drawing pixels fit the live row and choose
 * the original sprite-zero split's viewport. No clipping fallback is invented.
 */
u8 PO_NativeRowCommand_Build(const PO_NativeRowProgram *row,
    const PO_NativeRowView *view,const u8 *fallback,PO_NativeRowCommand *to);

/* Raster record: OP(current), A(previous), B(previous). Both semantic rows
 * must already be validated. Inputs may alias output; copies commit together.
 */
u8 PO_NativeRowCommand_Record(const PO_NativeRowCommand *current,
    const PO_NativeRowCommand *previous,PO_NativeRowCommand *to);
#endif
