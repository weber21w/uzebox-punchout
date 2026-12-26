#pragma once
/* Experimental v143 custom video ABI; no C API or production selection.
 * Same state/ownership and explicit underflow behavior as NativeMaskStream.h,
 * except r4 is64 OR128: it is both SPI dummy and field-slot stride. Caller
 * selects a slot that holds each complete encoded packet; larger packets
 * use128, never truncation or global64-byte content admission. SPI reads may
 * run twelve bytes into the following64-byte slot; that prefix is discarded
 * and the next command restarts at its exact address. All read addresses must
 * remain in the owned128KiB image. Receive buffers still hold76 bytes.
 * Twelve mask LD/PUSH pairs overlap command-transfer waits. The remaining
 * three precede an explicit48-cycle CPU work window. Current code waits in
 * that window: no live packet producer is implemented. No SPI use is allowed
 * there; row/palette/state pointers and the15-byte mask stack remain owned.
 * Pixel/sync/audio/stack and total cadence must remain identical to v142.
 */
