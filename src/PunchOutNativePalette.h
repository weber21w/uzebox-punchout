#ifndef PO_NATIVE_PALETTE_H
#define PO_NATIVE_PALETTE_H
#include <uzebox.h>

#define PO_NATIVE_PALETTE_BYTES 204
#define PO_NATIVE_PALETTE_BAD 256

/* Preloaded immutable PH48 table and the three resident RGB lookup pages.
 * State/table/pixels/output must survive video interrupts. The IRQ may patch
 * RGB slots240/241; fixed lookups never read those slots. No publication,
 * scratch ownership, SPI transfer or interrupt masking is supplied here.
 */
typedef struct {
    const u8 *table,*rgb;
    u8 tired;
} PO_NativePalette;
typedef struct {
    u16 key[2];
    u8 count;
} PO_NativePaletteSlots;

/* Invalid setup leaves state unchanged. The asset builder proves the hash
 * assignments; Init validates only the header/range, not all RGB table cells.
 */
u8 PO_NativePalette_Init(PO_NativePalette *to,const u8 *table,u16 bytes,
                         const u8 *rgb,u8 tired);
/* Exact semantic triplet key: first | second<<4 | third<<8. Returns a fixed
 * code0..255 (excluding240/241) or BAD. RGB plus fingerprint verification
 * distinguishes colors that coincide in normal mode but differ when tired.
 */
u16 PO_NativePalette_Find(const PO_NativePalette *source,u16 key);
/* Encode0..80 triplets of local color IDs to scratch codes, preserving the
 * row's existing private slots and appending at most two. Success commits
 * slots; failure leaves slots unchanged but MAY CHANGE scratch output.
 * In-place output==pixels is supported; other source/output overlap is not.
 * A failed in-place encode destroys its source scratch: rebuild before retry.
 * Never point output at a published/live row, state, table or RGB pages.
 */
u8 PO_NativePalette_EncodeSpan(const PO_NativePalette *source,const u8 *pixels,
                              u8 triplets,PO_NativePaletteSlots *slots,u8 *output);
#endif
