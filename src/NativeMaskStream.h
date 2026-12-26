#pragma once
/* Experimental custom video-engine ABI, not C and not production selected.
 * r8:9=initial front packet, r10:11=RX/back packet (disjoint owned buffers);
 * r12:13=next SPI slot address low/mid, r18=bank0/1, r19=rows0..255;
 * r14:15=immutable SRAM lengths table, one byte per upcoming packet;
 * r2=semantic color0, r3=black, r4=128 (SPI dummy AND padded-slot stride),
 * r6=64,r7=4,YH=256-aligned palette page. r1=0; IRQ disabled, CS initially
 * high, idle bus. This calls the unchanged HSYNC/APU, which owns r0/Z.
 * Row format is15 bitmap bytes + low-first pair literals, length15..135.
 * Initial front is complete. All masks/literals/length metadata are trusted.
 * SPI packets occupy128-byte slots; selected stream may overread into padding.
 * For each active row the caller provides true next-packet length. The acquired
 * count2..76 must cover that length; otherwise return0 BEFORE swapping front.
 * The last row also prefetches/checks/publishes a terminal packet. No truncation
 * or content admission is performed. A length>76 is an explicit underflow,
 * requiring a future producer/cache protocol, not a cropped representation.
 * Back capacity>=76; initial front covers its whole135-byte maximum; both
 * must safely become RX. Length metadata/palette/stack cannot alias buffers.
 * Returned r24=1 on all requested rows,0 on underflow; r1=0, CS high, busidle.
 * Success advances length pointer, swaps front/back and advances SPI128/row
 * modulo128KiB, r19=0. Failure keeps front and address; length pointer advances
 * past the failed check, r19 includes the just-rendered row. Other v141 clobbers
 * apply; r8..19 are stream state. This allocates no static SRAM.
 */
