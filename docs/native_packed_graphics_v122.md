# v122: smaller immutable fight lookup maps

The previous v121 goal turn was progress. This turn also makes concrete
progress: the current fight graphics component shrinks by **1,792 bytes**,
with paired assembly readers and all prior drawing tests retained. The full
goal remains **active and incomplete**. This is not a new game release.

Selected builder: `tools/build_native_packed_graphics_v122.py`.
Encoding/assembly generator: `tools/generate_native_packed_graphics_v122.py`.
Outputs: `build/native-packed-graphics-{avr,gcc16}-v122`.
Leaf ABI/rejection/timing tests: `tools/test_native_packed_graphics_leaves_v122.py`,
with outputs `build/native-packed-leaves-{avr,gcc16}-v122`.
Checkpoint: `tools/audit_native_packed_graphics_v122.py`.
All selected jobs completed successfully; no running jobs remain.

## Storage and readers

| Section | v121 bytes | v122 bytes | Saved |
|---|---:|---:|---:|
| Mac map | 5,388 | 4,604 | 784 |
| Edge map | 1,550 | 1,220 | 330 |
| Referee map | 2,488 | 1,746 | 742 |
| Selector instructions | 522 | 586 | -64 |
| Total current fight graphics component | 52,120 | 50,328 | **1,792** |

Mac has 196 distinct eight-row vectors. Each PC is positive and below 32768,
and each origin fits five bits. Two rows now share five bytes instead of six.
Both PCs remain byte-aligned: their spare high bits carry the low origin bits,
and a shared byte carries the two remaining origin nibbles. The 15-bit PC
retains bit14, so the existing A/B classification and public five-byte lookup
result are unchanged. The root directory and widths retain their semantics.

The edge map has 219 distinct PCs but 768 root entries. A byte per root now
selects one of 219 word PCs. All original calibrated drawing addresses remain
unchanged, including the blank entry.

Each profile's 22 heavy referee source IDs are consecutive. Its old 66-byte
table is replaced by a two-byte base ID plus 11 packed origin bytes. Origins
use a bias of eight for ordinals0..10 and24 for ordinals11..21; every encoded
value is checked to fit a nibble. The assembly reader restores the same signed
origins and exact source IDs. The light referee vectors are unchanged.

All three readers are assembly. Their public signatures, rejection behavior,
caller register preservation and five-byte/word results remain unchanged.
There is no new static SRAM, stack frame or SPI allocation. This changes flash
tables and selector instructions only. The 14 SPI images are byte-identical
to v121, each131072 bytes with minimum2617 free; no additional runtime files or
EEPROM are introduced. These packed maps require their matching readers.

## Instruction verification and timing tradeoff

Both compilers pass all **202,186** v121 graphics checks, including **58,280**
actual drawing cases. Six drawing code/bridge sections are explicitly checked
byte-for-byte and address-for-address against v121. Every tested drawing call
still takes **77 clocks**, with the same pixels, write masks, transparent
background preservation, required register ABI and maximum four-byte physical
draw stack. The pixel result digest is unchanged:
`5d107444eaf0aec880dc0ec7f12e7b218f031fffc7f673fcccff78db7e91e975`.

Each compiler also passes **14,302** old/new selector comparisons, including
all referee classes/profiles/fines, Mac boundaries and root holes, edge branch
boundaries, null destinations and1,024 deterministic fuzz inputs per selector.
Output bytes, rejection results, caller ABI and write addresses/order match.
The aggregate is **216,488 checks per compiler**. Both compilers produce
identical graphics binaries, maps, images and test result digests.

Packing has a measured preparation-time cost; this is a space optimization:

| Lookup | Old maximum | Packed maximum | Largest per-call increase |
|---|---:|---:|---:|
| Mac | 63 | 79 | 16 clocks |
| Edge | 57 | 65 | 8 clocks |
| Referee | 87 | 96 | 9 clocks |

An initial contiguous20-bit Mac representation cost up to25 extra clocks.
The selected byte-aligned layout removes nine clocks from its worst path and
also reduces selector code size. Invalid Mac high-byte rejection is one clock
faster; other unchanged or slightly slower rejection paths are recorded in
the leaf reports. No whole-frame preparation, physical ISR, field469 or bout
timing result is inferred from these per-call measurements.

## Unselected compiler experiment

`tools/build_native_joint_mac_v122.py` extracts full physical drawing recipes
and virtual Mac rows with explicit palette provenance and tries to compile
them together as77-clock single-A shaders. This draft is **not selected**.
Its12-step and60-step candidates allocate32,154 and30,856 bytes respectively,
versus29,788 bytes for the existing legacy-plus-solo drawing sections. Both
also place some A entries outside the16384-word A limit. The builder stops
before its pixel/ABI loop; neither attempt is a passing rendering proof.

Even if a later variation becomes smaller, changing a row's drawing origin
also needs the original actor-coordinate admission contract checked. A local
pixel-equivalent normalized shape is insufficient proof of identical live
admission, placement or gameplay. Do not integrate this draft on the strength
of its extracted catalogue or successful assembler link.

## Remaining full-goal work

The selected graphics component occupies50,328 bytes and ends at byte60,612;
all ranges are nonoverlapping and below packrom's real61,440-byte application
limit. Aggregate room for everything else is only **11,112 bytes**. The actual
renderer, gameplay, HUD/crowd/menu dependencies, audio and physical interrupt
kernel are not yet linked with this component. The complete application still
has no proved fit. Do not subtract this saving from an old component total
and call the result a linked, packageable full target.

The last measured sparse producer (v119) already missed its optimistic CPU
preparation window; v122 does not establish an improved full-frame deadline.
Structural reductions in the remaining renderer and shader pipeline, plus
complete application integration, are still required. Perfect whole-game Mac
mechanics, actual field469 handoff and whole-bout pacing remain unverified.
No new ROM execution is claimed. Earlier ROM/mechanics evidence stays bound.

Production `PO_NATIVE_VIDEO` remains zero. No new `.uze` is shipped. The
existing padded `dist/128k/PUNCHOUT.UZE` is unchanged:
`d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea`.
The final deliverable remains one padded `.uze`, with embedded assets through
packrom `dependency=`, no EEPROM, and no separate runtime data files.
