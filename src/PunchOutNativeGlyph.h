#pragma once
#include <uzebox.h>

/* First stage of native row dispatch. Tiles/palettes are a physical actor
 * strip from the live shadow. high is the incoming MMC2 background latch;
 * leading blank FD/FE tiles still change it. No context/frame index is used.
 * Returns0 for blank, FFFF for an unrepresented/invalid strip, or a strict
 * catalog class. first identifies the retained strip's tile-coordinate bias.
 * Selection alone does not compose the opponent or publish raster commands.
 */
typedef struct {
    const u8 *tiles,*palettes;
    u8 count,bank,high,actor,first;
} PO_NativeGlyph;
#define PO_NATIVE_GLYPH_UNKNOWN 65535
#define PO_NATIVE_GLYPH_VIRTUAL 0xD200
u8 PO_NativeGlyph_Read(u16 offset);
u16 PO_NativeGlyph_Select(PO_NativeGlyph *glyph);
/* Load a physical band from the persistent 211-byte nametable shadow.
 * Caller supplies 34 scratch bytes and sets actor, bank, and incoming high.
 * Band11..27 is Mac;17..22 and24 are referee. No viewport/state oracle.
 * The incoming latch still has to be supplied by the native frontend.
 */
u8 PO_NativeGlyph_Load(PO_NativeGlyph *glyph,u8 band,u8 *scratch);
void PO_NativeGlyph_ShadowRead(u8 index,u8 *to,u8 count);
/* State-driven classification. Caller sets actor/bank; this derives the
 * incoming latch from the live shadow and fixed original nametable prefix.
 * This path covers8x8 sprites fetching the LOW table ($80=8,$05CC=0).
 * 8x16 high-table sprite fetches require their own mapper-latch traversal;
 * do not use the inherited-latch shortcuts for those profiles.
 * scroll is original $13 (nametable1, vertical scroll0). first is relative
 * to the original physical strip, including any unfetched left prefix.
 * Returns0 when the strip is outside the34-fetch viewport. No frame oracle.
 * This still does not compose/publish final raster commands.
 */
u16 PO_NativeGlyph_State(PO_NativeGlyph *glyph,u8 band,u8 scroll,u8 *scratch);
/* General line path: incoming_high is the mapper latch after that line's
 * sprite fetches and before its background prefetches. Unlike State's8x8
 * shortcut, this accepts arbitrary8x16 sprite transfers. The frontend must
 * provide actual OAM/phase state and use the correct sprite-zero viewport.
 */
u16 PO_NativeGlyph_LineState(PO_NativeGlyph *glyph,u8 band,u8 scroll,u8 *scratch,u8 incoming_high);
