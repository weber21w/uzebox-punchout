#pragma once
#include "PunchOutNativeRowExtended.h"
#include "PunchOutNativeRowPredict.h"
#include "PunchOutNativeRow.h"
#include "PunchOutNativeDirectCommands.h"

/* Immutable flash catalog, generated from original CHR and exact glyph IDs.
 * Existing A entries take77 clocks. New high-flash B entries take74 and use
 * a three-clock A tail-dispatch with AX==BX, keeping the entire slot77 and Y
 * unchanged. This is a calibrated component until the final target relink.
 */
typedef struct {u16 pc;u8 x,width,dual;} PO_NativeSoloMacRow;
u8 PO_NativeSoloMac_Select(u16 glyph,u8 fine,PO_NativeSoloMacRow *to);
u16 PO_NativeSoloMac_BridgePC(void);

/* These two adapters are a pair. A virtual selection with bit15 set encodes
 * glyph/fine, not a physical metadata address. The guarded Find tries the
 * exact solo palette-three overlays when their priority/bounds are safe,
 * otherwise uses the original composed lookup. It never discards the
 * foreground or substitutes an SPI source replacement.
 * A two-byte {match,scroll} header explicitly describes an empty foreground
 * with a viewport. A bare length0 can use an existing exact plan, but cannot
 * authorize a new overlay whose drawing bounds have not been checked.
 */
u8 PO_NativeSoloMac_Find(PO_NativeRowStorage*,const u8 *key,const u8 *foreground,
    u16 length,PO_NativeRowSelection *to);
u8 PO_NativeSoloMac_Decode(PO_NativeRowStorage*,u16 address,u8 bytes,u8 count,
    u8 index,PO_NativeRowProgram *to);
u16 PO_NativeSoloMac_Foreground(const PO_NativeRowSource*,u8 *to,u16 capacity);
/* FG64 tables use NES crop16 plus24; the physical body buffer uses crop8.
 * Translate fallback source X by-16. Generic font offsets include+8. Existing
 * calibrated NR52 SPI overrides already use the physical publisher's units.
 */
u8 PO_NativeSoloMac_Row(const PO_NativeRowProgram*,const PO_NativeRowView*,
    u32 fallback_id,u8 fallback_x,PO_NativeDirectRow *to);
