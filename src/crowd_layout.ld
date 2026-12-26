/* Augment the device script; this symbol aliases existing SRAM. */
SECTIONS
{
    po_ring_lookup = (po_storage + 255) & 0xffff00;
    ASSERT((po_storage & 255) >= 32 && (po_storage & 255) <= 64,
           "Crowd scratch requires po_storage at page offset 32..64")
    ASSERT(po_palette == 0x800100 && po_commands == 0x800200,
           "Fixed raster palette/command pages moved")
    ASSERT(po_crowd_front == po_storage + 536,
           "Crowd front-buffer alias moved")
    ASSERT(po_window == po_lines + 265,
           "Resident inflater window alias moved")
}
INSERT AFTER .bss;
