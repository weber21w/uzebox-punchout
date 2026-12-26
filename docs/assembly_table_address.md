# SPI table-address assembly

Gameplay scripts use `PO_TableByte` to read tables through the existing
16-byte SPI cache. Its address calculation now uses an inline AVR multiply
sequence in `src/PlayableStorage.c` instead of a repeated four-byte shift.
The directory traversal, range checks, cache key, cache invalidation, error
handling and interrupt-epoch retries remain in C.

Each directory entry contains a 16-bit base in units of eight bytes. Adding
a 16-bit offset gives at most `65535 * 8 + 65535 = 589815`. The calculation
therefore requires at most twenty bits, while its C result and cache key remain
four bytes. A three-byte cache-key experiment increased the compiled code size
and was not retained.

The assembly multiplies the two base bytes by eight separately. The middle
byte's terms occupy disjoint bit fields, so they can be combined with OR.
Ordinary add-with-carry instructions then add the offset, including carries
across the 64 KB SPI-bank boundary. The inline block restores the AVR zero
register and declares both multiplication scratch registers and condition
codes. It neither accesses memory nor disables interrupts. The helper stays
visible to the compiler through `always_inline`; the host uses the C formula.

Including operand setup and lower-bound subtraction, this calculation takes
17 clocks instead of 29. Both versions occupy the same flash space. These are
address-calculation timings, excluding directory traversal, cache checks and
SPI transfers; no whole-game speedup is claimed.

`tools/test_table_address_assembly.py` executes the linked instructions and
their C-generated setup. It checks all 65,536 base values at both extreme
offsets, all 65,536 offsets at two critical bases, and 4,096 cases with nonzero
lower bounds. These include unsigned offset wrap, carry boundaries and the
largest encodable address. The test checks the complete four-byte result,
unchanged memory, other registers and the zero register. An optional previous
ELF compares the original compiled calculation:

```
python tools/test_table_address_assembly.py [prior-Playable.elf]
```

The test is part of future playable builds. Final artifact hashes, sizes and
live verification are recorded in
`default/playable/table-address-assembly-release-validation.json`.

The published cartridge remains at 60,594 flash bytes with 846 free, and
3,778 static SRAM bytes with 318 before stack. All 266,240 calculation cases
pass, including 261 comparisons with the preceding compiled C calculation.
The live referee/star/Honda fixtures pass: no referee trails, one star effect,
Honda reaction selectors C8/CA and uppercut selector 1A, and 1,820-clock
scanlines without overruns. These fixtures are not full-fight TAS verification.
Packaged SD resources are byte-for-byte unchanged. Hardware remains untested.
