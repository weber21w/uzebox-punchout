/* v107 timing harness, included by an AVR .S wrapper. Not a video mode yet.
 * Parameters are IN/OUT I/O addresses, not data-space addresses.
 * Entry: Z = first flash tile-row byte address; Y = 30 little-endian row
 * pointers (29 successors plus a safe sentinel); X = 67-byte RX buffer.
 * r18 = SPI dummy TX byte; r24 = black DAC byte. SPI byte 0 must already
 * be complete. Clobbers r19-r23, X/Y/Z. Interrupts must be disabled.
 * Flash rows contain eight direct DAC bytes, with no palette indirection.
 * Each OUT to video_io occurs at cycle 5 modulo 6, including tile boundaries.
 */
.macro PO_SPI_BG_ACTIVE video_io, spi_io
    .rept 30
        /* Pixel 0: receive byte, launch its successor, then emit background. */
        in r19, \spi_io
        out \spi_io, r18
        lpm r20, Z+
        out \video_io, r20
        /* Pixel 1: store received byte. */
        st X+, r19
        lpm r20, Z+
        out \video_io, r20
        /* Pixels 2/3: prefetch next tile-row pointer while drawing this tile. */
        ld r22, Y+
        lpm r20, Z+
        out \video_io, r20
        ld r23, Y+
        lpm r20, Z+
        out \video_io, r20
        /* Pixels 4/5: second SPI byte. */
        in r19, \spi_io
        out \spi_io, r18
        lpm r20, Z+
        out \video_io, r20
        st X+, r19
        lpm r20, Z+
        out \video_io, r20
        /* Pixel 6: spare two clocks. */
        nop
        nop
        lpm r20, Z+
        out \video_io, r20
        /* Pixel 7: fetch final byte before switching to the successor row. */
        lpm r20, Z+
        movw r30, r22
        nop
        out \video_io, r20
    .endr
.endm

/* Fixed 67-byte stress case only: active code leaves byte 60 in flight.
 * Blank immediately after active video. Each tail slot is 21 clocks so the
 * read is at least 20 clocks AFTER launch, not merely 20 between reads.
 * Do not launch byte 67: this macro ends with an idle SPI bus.
 */
.macro PO_SPI_BG_WORST_TAIL video_io, spi_io
    out \video_io, r24
    .rept 6
        in r19, \spi_io
        out \spi_io, r18
        st X+, r19
        .rept 17
            nop
        .endr
    .endr
    in r19, \spi_io
    st X+, r19
    .rept 18
        nop
    .endr
.endm
