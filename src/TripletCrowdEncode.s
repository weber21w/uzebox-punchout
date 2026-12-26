/* Keep the tested compact hash algorithm in persistent foreground pages. */
#define CompactCrowdEncode PO_TripletCrowdEncode
#define po_lines po_triplet_dispatch
#define po_crowd_lookup po_triplet_crowd_hash
#include "CompactCrowdEncode.s"
