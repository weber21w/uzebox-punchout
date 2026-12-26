#pragma once
#include <uzebox.h>

/* Semantic row inputs, independent of source captures/frames. The caller
 * owns OAM and scratch. These routines allocate no static SRAM or pixels.
 * This is preparation for row dispatch, not composition/publication.
 */
typedef struct {
    const u8 *oam;
    u8 y,height,low_fe,high_fe,match,scroll;
} PO_NativeRowSource;
#define PO_NATIVE_ROW_BAD 65535
#define PO_NATIVE_ROW_KEY_BYTES 7

/* Returns7 or0 for invalid inputs. Origin bytes are in eight-pixel units at
 * the canonical scroll176 position; actual scroll displaces the publisher.
 * Blank actors have origin0. Mac/referee class IDs are0..512, first is the
 * physical tile bias returned by the native glyph classifier.
 */
u8 PO_NativeRow_Key(u8 *to,u16 mac,u16 referee,u8 y,u8 mac_first,u8 referee_first);

/* Returns exact key length,0 for no contributing sprite rows, or BAD.
 * Header match,scroll; then bank,tile,phase,attributes,X in sprite order.
 * phase plus/minus fineY resolves the row; bit7 retains the flip direction.
 * All current-port sprites participate (no eight-sprite limit). On invalid
 * input or insufficient capacity the destination remains byte-identical.
 * Source/destination must not overlap. Actual OAM provider remains caller work.
 */
u16 PO_NativeRow_Foreground(const PO_NativeRowSource *source,u8 *to,u16 capacity);
