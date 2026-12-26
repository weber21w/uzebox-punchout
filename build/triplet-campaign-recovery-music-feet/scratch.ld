SECTIONS {
 po_driver_request = ABSOLUTE(0x800586);
 po_driver_ready = ABSOLUTE(0x800587);
 po_driver_input = ABSOLUTE(0x800588);
 po_driver_max_gap = ABSOLUTE(0x800589);
 po_driver_limit = ABSOLUTE(0x80058a);
 po_sd_reads = ABSOLUTE(0x80058a);
 po_missed = ABSOLUTE(0x80058c);
 po_driver_stall_count = ABSOLUTE(0x80058e);
 po_driver_last_epoch = ABSOLUTE(0x80058f);
 .triplet_storage 0x800b38 (NOLOAD) : { *(.triplet_storage) }
 .triplet_lines 0x800da5 (NOLOAD) : { *(.triplet_lines) }
 .noinit 0x800f65 (NOLOAD) : { *(.noinit*) }
 .triplet_ui (NOLOAD) : { __triplet_ui_start = .; *(.triplet_ui) __triplet_ui_end = .; }
 __heap_start = .;
 ASSERT((ADDR(.bss) & 65535) + SIZEOF(.bss) <= 0xb38, "Diagnostic globals overlap scratch")
} INSERT AFTER .bss;
