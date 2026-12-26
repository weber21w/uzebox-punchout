#pragma once
#include "PunchOutNativeVideoSeed.h"

/* Select NativeVideoSeedCompressed.c instead of PunchOutNativeVideoSeed.c.
 * NV51/VH50 remains accepted. NZ75 stores an encoded size2..584, count1..4,
 * match, and the same bank-contained physical segment descriptors. Payload:
 * byte-run/literal tokens over VH50+32regs+four64-byte OAM columns. Tokens
 * 0..127 copy1..128 literals;128..255 repeat the next byte1..128 times.
 * Exactly292 decoded bytes and no trailing encoded bytes are required.
 * A validation pass precedes OAM writes; RAM commits only after complete,
 * coherent decoding. Same private OAM, bounded retry and no-static contract.
 * This is match initialization, never a running-bout resynchronization API.
 */
#define PO_VIDEO_SEED_COMPRESSED_MAX_BYTES 584
