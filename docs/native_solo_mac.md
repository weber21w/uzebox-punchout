# Exact solo Mac overlays (v71)

The goal remains active and incomplete. The new native candidate supplies the
twenty missing Sandman Mac rows, fixes the joined producer's physical source/
font coordinate conversion and reduces repeated metadata work. The strict
composed-pixel test still FAILS23 of1884 comparisons. There is no new release,
production frontend selection, field469 handoff or whole-bout pacing proof.

## Drawing and selection

`build_native_solo_mac.py` compiles all1576 fine rows of197 palette-three Mac
glyph classes from the original-CHR templates.1225 rows reuse proven original
or extension A routines.292 new unique shapes take74 clocks in high flash.
The new A entry is just MOVW/ IJMP (three clocks). Both coordinates are equal,
so B preserves the incoming Y and the complete slot remains exactly77 clocks.
All6304 normal/tired/random-color pixel/register tests pass, preserving every
underlying pixel outside Mac's exact nontransparent pattern mask.

The immutable flash catalog has196 vectors,5388 bytes. New drawing code is
5434 bytes and the bridge4 bytes. The assembly LPM selector takes at most63
clocks, saves no registers and introduces no static SRAM or SPI allocation.
All1576 real lookup cases and51 invalid/unsupported cases pass. The calibrated
font is at8000h, mapD000h and bridge7144h; map ends below the61440-byte program
limit. These are COMPONENT calibration placements, not a full-target link or
final font relocation. Original reused font code must still be linked too.

Select `NativeFightRowsOverlay.c` instead of `NativeFightRows.c`, plus
`NativeSoloMacGuard.c`, `NativeSoloMacLookup.s` and generated font/map assembly.
The variant includes the original joined producer. It chooses a pure solo-Mac
overlay when the actual viewport and foreground priority make that exact;
other cases retain the original composed lookup. Front sprites touching the
Mac rectangle require a composed plan. Behind sprites retain their exact
first-owner foreground source; they are not discarded or replaced by a
Mac-only SPI strip.

The Find/Decode adapters are a pair. Virtual descriptors use bit15 plus
glyph/fine, outside physical NR52 metadata. This does not extend the SPI
reader's address domain. A two-byte match/scroll header explicitly describes
an empty foreground with a viewport; bare zero-length input cannot authorize
a new overlay without bounds checks. The physical body buffer's bounds are
checked conservatively before admitting the overlay.

The new physical pixel check caught a previously untested coordinate mismatch:
FG64 source X was computed for a crop16 canvas plus24; the actual body buffer
corresponds to NES crop8. Fallback source X now subtracts16, and generic font
offsets add8. Existing calibrated NR52 SPI overrides retain their own units.
The original pixel engine reads224 buffer pixels at displayX8..231; the test
uses those physical coordinates rather than the old semantic-table convention.
This does not shift graphics to hide a deadline or skip a field.

## Final tested state

The host test now resolves all32256 input/color rows in112 selected captured
displays across all14 profiles, including every previously missing sampled
row. It still uses the original FC67/DP66 images,14x131072 bytes,min485 free.
No image, source-ID pool, ROM, audio or metadata was changed this checkpoint.
Inputs are preserved executed-ROM captures, not fresh ROM execution or proof
of independent unseen glyph/foreground coverage.

Both GCC7.3 and GCC16.1 AVR/SPI tests pass1008 row calls each:1008 accepted,
zero unresolved, two transfer faults and13 invalid inputs. The real sparse
table reader, kernel SPI, assembly sprite mapper and linked LPM catalog run
on AVR instructions. The font and catalog bytes match the independently
tested calibrated font. Inputs, SPI image, ABI and output/work guards pass.
These tests build semantic rows, not a published raster field.

The7168-case deterministic guard fuzz (seed4697102h) selects4426 exact generic
overlays, preserves693 original composed plans and rejects2049 inputs,
including607 front-overlap cases.3213 old accepted plan representations are
replaced by the exact overlay.128 canonical-empty comparisons remain byte
identical. This is bounds/priority fuzz, not fresh executed-ROM movement fuzz.

| Sandman144-row preparation stage | GCC7.3 | GCC16.1 |
|---|---:|---:|
| v70 incomplete row attempt |2260863 clocks|2354434 clocks|
| v71 all144 semantic rows produced |1432867 clocks|1305870 clocks|
| Actual SPI payload bytes |8528|8528|

Normal and tired totals are equal in v71. Payload alone needs at least136448
SPI hardware clocks, exceeding the optimistic124440 allowance before address/
command transfers and CPU work. Glyph/class/vector reuse across fine rows is
still required. The entire pipeline also needs foreground preparation, source/
command preparation, gameplay, audio and physical SPI admission. Full-speed
or original handoff timing is NOT established.

Observed component stack195/174 bytes and allocated component flash24208 /
25232 bytes exclude the reused original font, full game core and remaining
frontend. They are not final flash/SRAM/main+nestedIRQ limits. The coordinator
and guard still contain C; all-critical-ASM conversion remains incomplete.

## Pixel gate still failing, and concrete next fix

`test_native_solo_mac_pixels.py` executes real calibrated drawing instructions
over decoded current-image source records and compares physical224-pixel rows
against independent original PPU fetches and all-sprite ownership/priority.
The reference uses the port's fixed Mac colors and opponent palette projection,
as the existing native graphics tests do. It explicitly tests both requested
normal/tired settings, independently of a capture's already-tired palette.

It compares1884 unique rows, including all1636 previously missing input/color
rows and every row of the first sampled Sandman field under both settings.
1861 match. All forty newly supplied Sandman190..209 comparisons match.
The23 remaining mismatches are retained as strict failures:

-13 tired cases: some FG64 source records reuse a code whose normal RGB is
  opponent black but whose tired lookup changes that channel to Mac gray134.
  Mac overlay geometry/placement is correct; opponent pixels must stay black.
-10 comparisons (five rows x two settings): fixed background pixels at
  displayX8..15/Y80..84 in the original16px-sprite Sandman display have no
  native body-row background producer yet. This is not a complete matching
  fight frame, and the test does not suppress these discrepancies.

`audit_native_foreground_tired.py` checks EVERY referenced FG64 source ID in
all14 current images.116 IDs alias a tired Mac-black slot.29 have an existing
stable shape alias; the other87 can be re-encoded exactly using the existing
stable RGB codes, without changing the codebook. The source-bound
`build/native-foreground-tired-audit-v71/alternatives.json` retains candidate
IDs/padding changes or new22-byte records. Allocation, physical X validity and
replayed normal/tired graphics still need verification. No alternatives were
written into runtime images. Super Machoman needs85 synthesized records and
currently has2592 free bytes; Sandman needs existing aliases only and retains
485 free bytes. The final pool/segment/vector fit must be proved, not assumed.

Aggregate `python3 tools/verify_native_v71.py` verifies this progress AND the
known failing pixel gate; `all_component_tests_passed` and goal completion
remain false. Next implement/allocate stable foreground alternatives, retain
correct physical placement, resolve the background-edge scope against the
existing graphics contract, then reduce glyph/vector reads and integrate
semantic staging, Working/Present, live HUD/crowd/palette and actual deadlines.
Final target link/relocation/SRAM/IRQ, field469 and normal/SLOW whole-bout
verification remain mandatory. Deployment stays ONE padded dependency-embedded
PUNCHOUT.UZE, no EEPROM and no runtime sidecars. Release SHA is unchanged.
