/* Resident triplet SRAM ABI. Aliases consume no additional SRAM. */
SECTIONS
{
    po_palette = ABSOLUTE(0x800100);
    po_commands = ABSOLUTE(0x800200); /* Legacy declaration; no resident command array. */
    po_triplet_rgb1 = ABSOLUTE(0x800200);
    po_triplet_rgb2 = ABSOLUTE(0x800300);
    po_triplet_crowd_hash = ABSOLUTE(0x800400);
    po_triplet_inverse = ABSOLUTE(0x800500);
    po_triplet_dispatch = ABSOLUTE(0x800540);
    po_triplet_meta = ABSOLUTE(0x800580);
    po_triplet_mutable = ABSOLUTE(0x800583);
    po_command_front = ABSOLUTE(0x800584);
    po_ring_lookup = ABSOLUTE((po_storage + 255) & 0xffff00);
    po_crowd_front = ABSOLUTE(po_storage + 536);
    po_window = ABSOLUTE(po_lines + 265);
    ASSERT((po_storage & 255) >= 32 && (po_storage & 255) <= 64,
           "Triplet scratch requires storage at page offset 32..64")
    ASSERT((po_ring_lookup & 65535) >= (po_storage & 65535) &&
           (po_ring_lookup & 65535) + 298 <= (po_storage & 65535) + 536,
           "Triplet input/state overlap persistent crowd state")
    ASSERT((po_lines & 65535) >= (po_storage & 65535) + 620,
           "Triplet raster scratch overlaps persistent storage")
    /* Compare physical SRAM offsets: this AVR linker gives section-relative
     * ADDR comparisons different semantics from absolute-symbol comparisons. */
    ASSERT((SIZEOF(.data) == 0 || (po_command_front & 65535) + 2 <= (ADDR(.data) & 65535)) &&
           (SIZEOF(.bss) == 0 || (po_command_front & 65535) + 2 <= (ADDR(.bss) & 65535)),
           "Triplet palette/metadata pages overlap data")
}
INSERT AFTER .bss;
