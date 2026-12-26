# Full-target constraints and legacy draw relocation (v120)

The existing native renderer components cannot be packaged as a working game.
This is stronger evidence than the already-known preparation deadline miss:
they exceed packrom's application range and lack executable drawing code at
the legacy addresses their command data references. No shipped UZE is changed.

The repository's `tools/packrom/packrom.cpp` defines MAX_PROG_SIZE as 61,440
bytes, reserving the final 4,096 bytes of ATmega644 flash. Its HEX reader warns
and ignores instructions above that address. The existing release validator
already enforces this 60-KiB limit. The native component builders' 64-KiB
nonoverlap checks are valid component checks, but insufficient shipping gates.
They must not be used to justify a final cartridge.

The selected v119 components occupy 62,854 / 62,128 flash bytes on GCC7/GCC16.
Their highest load ends are 64,858 / 64,688. Foreground fill and reuse code
extend into boot-reserved addresses. Merely appending assets with dependency=
cannot make those executable addresses valid. Actual program fit must include
the game, audio and kernel, not only this producer component.

There is also a required pixel-code dependency. The calibrated solo-Mac map
reuses 1,225 legacy draw rows from the original and extension executables.
Executing these rows confirms the expected pixels and 77-clock drawing ABI.
Their traced closure occupies 13,520 instruction bytes at 6,270 addresses.
The current component .text uses those addresses for unrelated producer code;
almost all calibrated instructions differ. A direct draw witness cannot
execute the expected ABI in either component ELF.

Previous matching command hashes and eight added-font section comparisons
remain valid evidence within their stated component scope. They do not prove
a complete fight raster. Original glyph builds explicitly used a combined
calibration program and marked final relocation/full-target fit unverified.
This audit connects those requirements to the actual current linker layout.
It does not allege a new defect in the unchanged historical release.

`tools/build_native_legacy_font_v120.py` implements the missing relocation
foundation. It extracts the required legacy draw graph, follows static branch
and skip alternatives, resolves all internal targets, and emits a standalone
13,520-byte assembly font. It exports a mapping from original word PCs to new
word PCs, all within the A-program range. The standalone font begins at byte
0x100; its raw binary has that load base and is not a cartridge.

Absolute CALL/JMP instructions retain their original width through literal
opcode plus PM relocations, even with linker relaxation enabled. Relative
branches/calls use relocated labels. This preserves the drawing schedule.
Both compilers pass 4,900 actual AVR pixel/ABI cases: all 1,225 legacy rows at
normal, tired and random colors. Every draw takes 77 clocks, preserves the
specified registers, writes only its original opaque pixels and restores the
physical stack. Relocation maps and binary font bytes match across compilers.

The font is not added on top of the current firmware or integrated yet.
Metadata/maps still reference their original PCs. Linking must allocate the
complete executable dependency graph, relocate/recompile those references,
and verify actual original pixels, not just identical old PC values. The sum
of separate component and legacy instruction bytes is a planning measurement,
not an infeasibility lower bound: code sharing, factoring and architecture
changes can alter it. Feasibility is not disproved by this audit.

Next work needs to address a complete layout and footprint within 60 KiB,
alongside the remaining runtime gap. Callback fusion alone does not establish
that the game fits. The 128-KiB SPI images and existing graphics are retained;
no EEPROM, sidecars, reduced content or changed handoff timing is accepted as
a substitute. Full application SRAM/audio/IRQ fit, Mac movement parity on AVR
against executed ROM/fuzz, field-469 raster output and whole-bout pacing are
still unverified. The goal remains ACTIVE / INCOMPLETE.

Production PO_NATIVE_VIDEO remains zero. The existing padded
`dist/128k/PUNCHOUT.UZE` remains unchanged, SHA256
`d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea`.
Final distribution must remain one padded UZE using packrom dependency= with
embedded assets and no EEPROM/runtime sidecars. Intermediate fonts, ELFs and
relocation maps are development artifacts only.

Verification: `tools/audit_native_shipping_gates_v120.py`;
report: `build/native-shipping-gates-v120.json`. Audit PASS means the findings
were verified; all full-target shipping gates remain failed.
