#pragma once
#include "NativeSoloMac.h"

/* Immutable calibrated flash catalog. Light rows use a74-clock B entry and
 * the existing3-clock A bridge. Heavy rows name an exact resident TR47 ID.
 * x is signed, in original glyph coordinates; span is the drawing footprint
 * (opaque bounds for fonts, all64 source pixels for SPI). No static SRAM.
 */
typedef struct {u16 value;s8 x;u8 span,spi;} PO_NativeRefereeRow;
u8 PO_NativeReferee_Select(u16 glyph,u8 fine,u8 match,PO_NativeRefereeRow *to);
/* Clip a light row to its first limit pixels, returning the number of stores
 * skipped (0..35), or255 without modifying the row. The descending-X font
 * suffix and a matching A dispatcher still take77 clocks. No new font copy.
 */
u8 PO_NativeReferee_Clip(PO_NativeRefereeRow*,u8 limit);
u16 PO_NativeReferee_BridgePC(u8 skipped);

/* A pair of adapters: C000 virtual selections encode referee glyph/fine;
 * bytes0 means unclipped; bytes1..65 carry a right clip limit0..64.
 * The internal program flag32 is consumed only by Referee_Row. Linear
 * positions deliberately reject wraparound into the opposite screen edge.
 * Unsafe foreground overlaps retain the original composed lookup path.
 */
u8 PO_NativeReferee_Find(PO_NativeRowStorage*,const u8 *key,const u8 *foreground,
    u16 length,PO_NativeRowSelection *to);
u8 PO_NativeReferee_Decode(PO_NativeRowStorage*,u16 address,u8 bytes,u8 count,
    u8 index,PO_NativeRowProgram *to);
u8 PO_NativeReferee_Row(const PO_NativeRowProgram*,const PO_NativeRowView*,
    u32 fallback_id,u8 fallback_x,PO_NativeDirectRow *to);
