#pragma once
#include <uzebox.h>

/* RM01 is a semantic recipe memo, never a physical source-pointer cache.
 * Source pinning/resolution is still required every field. The allocator
 * reserves this region separately in each complete131072-byte image. */
#define PO_ROW_MEMO_DIRECTORY 130464UL
#define PO_ROW_MEMO_DIRECTORY_BYTES 24
#define PO_ROW_MEMO_HEADER_BYTES 512
#define PO_ROW_MEMO_RECORD_BYTES 12
#define PO_ROW_MEMO_ROWS 144
#define PO_ROW_MEMO_BYTES 2240
#define PO_ROW_MEMO_MASK_BYTES 18
#define PO_ROW_MEMO_HEADER_OAM 16
#define PO_ROW_MEMO_HEADER_SHADOW 272

/* Private helpers: caller supplies owned inputs and a disjoint18-byte mask.
 * They only OR dirty bits, Y80 in bit0, through Y223 in bit143. No SPI,
 * allocation or publication. Validate spans/admission in the eventual memo
 * runner. All byte-valued positions/scrolls are allowed. Invalid height
 * conservatively dirties every row. Readonly input spans may coincide.
 * Nine config bytes:match,height,lowFE,highFE,top,bottom,tired,generationLo/Hi.
 * Top/bottom are handled by MarkView; all other changes dirty the whole field.
 * The generation/Init protocol must also bind font/reader/image identity.
 */
u8 PO_NativeRowMemo_ConfigChanged(const u8 *old,const u8 *current);
void PO_NativeRowMemo_MarkOAM(const u8 *old,const u8 *current,u8 height,u8 *mask);
void PO_NativeRowMemo_MarkShadow(const u8 *old,const u8 *current,u8 *mask);
void PO_NativeRowMemo_MarkView(u8 old_y,u8 old_top,u8 old_bottom,
                             u8 current_y,u8 current_top,u8 current_bottom,u8 *mask);
void PO_NativeRowMemo_MarkLatch(const u8 *old,const u8 *current,u8 *mask);
