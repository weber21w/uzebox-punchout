#ifndef PO_TRIPLET_CROWD_CACHE_H
#define PO_TRIPLET_CROWD_CACHE_H
#include <stdint.h>
#include "TripletAssets.h"

/* Legacy packaged images retain their1024-byte slots. PN44 component images
 * require an explicit704-byte build, after the all-pose capacity proof. The
 * cache still has eight entries and the same keys/replacement policy. */
#ifndef PO_T3_CROWD_SLOT_BYTES
#define PO_T3_CROWD_SLOT_BYTES 1024
#endif
#if PO_T3_CROWD_SLOT_BYTES != 1024 && PO_T3_CROWD_SLOT_BYTES != 704
#error Unsupported crowd cache slot layout
#endif

static inline uint16_t PO_TripletCrowdSlot(uint8_t index){
    return (uint16_t)PO_T3_CROWD_CACHE+(uint16_t)index*PO_T3_CROWD_SLOT_BYTES;
}
static inline uint8_t PO_TripletCrowdSlotIndex(uint16_t address){
    return (address-(uint16_t)PO_T3_CROWD_CACHE)/PO_T3_CROWD_SLOT_BYTES;
}
#endif
