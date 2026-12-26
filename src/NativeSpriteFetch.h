#pragma once
#define PO_SPRITE_FETCH_JOB_BYTES 15
#define PO_SPRITE_FETCH_RECORD_BYTES 5
#ifndef __ASSEMBLER__
#include <uzebox.h>
typedef struct {
    const u8 *oam, *indices;
    u8 *records;
    u8 count,y,height,latches,low_fd,low_fe,high_fd,high_fe,table8;
} PO_NativeSpriteFetchJob;
/* Experimental owned metadata planner. Outputs count records in selected
 * order: attribute, X, logical CHR byte address low/mid/high. Both planes use
 * this bank; the second plane is address+8. V flip is already in the address;
 * original attributes retain H flip, palette and background priority for later
 * composition. Banks are0..31, not SPI locations.
 * The source snapshot, indices, job and records must be disjoint and stable.
 * count0..8, y0..240, height8/16, latches0..3, table8=0/1 for8-pixel
 * sprite pattern table (16-pixel sprites select their own). Row0/count>0 rejects.
 * Indices must come from the matching schedule and are checked<64/active.
 * Returns updated latches0..3, or255 on invalid arguments. A bad later index
 * may follow partial output: publish only success. No static RAM/SPI/EEPROM.
 * Records resolve the pre-trigger bank before later metadata latch changes;
 * pattern data is not fetched by this leaf. All four caller bank values are
 * trusted0..31; no scene bank restriction is introduced.
 */
u8 PO_NativeSpriteFetch_Plan(const PO_NativeSpriteFetchJob *job);
/* Prerender has no new sprite evaluation. Supply the matching OLD secondary
 * OAM snapshot and indices selected for row240, not the new DMA snapshot.
 * y and records are ignored. Applies triggers at both wrapped-offset plane
 * addresses and the empty8x16-slot FE effect. Returns latches or255 as above;
 * no output writes. This models latch effects only, not dummy data bytes. */
u8 PO_NativeSpriteFetch_PreRender(const PO_NativeSpriteFetchJob *job);
#endif
