#pragma once
/* Experimental custom video entry; no C ABI and no production selection.
 * Immutable15-byte bitmap copied in reverse onto the owned hardware stack,
 * above the caller's return address. Tail JMP/IJMP into Active: a CALL here
 * would put a return address above the masks. X:nonzero literal pairs in
 * uniform low-nibble-first order. YH:256-aligned256-byte low-nibble palette.
 * r24:25:disjoint76-byte maximum RX; r16=15; r6=64,r7=4;
 * r2=background semantic color0, r3=final black, r4=SPI dummy.
 * Incoming SPI byte0 complete, stream holds76 bytes, IRQ disabled, all owned.
 * Mask popcount MUST match stable literal storage; no runtime validation.
 * r1 may change during execution and returns0. Preserves r2..4,r6..15,
 * r18..19,YH. Consumes15 stack mask bytes and120 pair positions; advances
 * X by popcount and r24:25 by acquired count1..76. No new static SRAM.
 * Entry setup12 clocks; video callbacks18+6*x, black1453; return1463.
 * SPI acquisition count varies with current masks, no transfer pending on
 * return. This does not establish that enough NEXT-row data was acquired.
 */
