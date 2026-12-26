#pragma once
#define PO_PAIR_RASTER_PIXELS 240
#define PO_PAIR_RASTER_SOURCE_BYTES 120
#define PO_PAIR_RASTER_PALETTE_BYTES 512
#define PO_PAIR_RASTER_RECEIVE_BYTES 61
/* Experimental video-engine entry, not a C ABI call or selected video mode.
 * Y:120 immutable packed pixel-pair bytes; X:61-byte disjoint receive buffer.
 * ZH:first page of caller-owned 512-byte palette, aligned256. r17 MUST be10;
 * r18:SPI dummy TX; r24:black DAC byte. Incoming SPI payload byte0 must be
 * complete; at least61 bytes must remain in the selected sequential stream.
 * Interrupts disabled; caller owns the bus/palette/buffers for the full call.
 * Alternating pairs swap nibbles; see generate_native_pair_raster_v139.encode.
 * Clobbers r17,r19..21,X,Y,ZL,SREG. ZH restored. r1 unchanged. No internal
 * stack allocation. OUT instructions start at5+6*x, black OUT at1440, and
 * return at1448. End-of-instruction I/O callbacks report6+6*x and1441.
 * Prefetches61 upcoming bytes, leaves no transfer in flight. It does NOT
 * produce/decompress the next120-byte source row or establish a field budget.
 */
