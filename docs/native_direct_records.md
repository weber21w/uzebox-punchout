# Direct resident records (v52)

The PN52 candidate closes the resident data gap without dropping opponent
ROM tables, pixels, audio, or poses. All 14 images occupy exactly 131,072
bytes. The smallest free region total is **6,091 bytes, for Sandman**. Each
image includes its opponent's complete original 8 KiB ROM bank, not only the
table pages encountered by an observed input sequence.

These are development images, **not the selected playable frontend**. The
shipping UZE is unchanged. A complete renderer, flash budget, main/IRQ buffer
ownership, field-469 timing, HUD/crowd presentation, and whole-bout pacing
remain unproved for this candidate. Development JSON and BIN files are build
inputs; final deployment must still require only one padded PUNCHOUT.UZE with
packrom `dependency=` assets and no EEPROM or runtime sidecars.

## Layout and operand changes

`build_native_packed_layout.py` first replaces the old 22-byte row pool with
lossless TR47 records and fills every missing opponent bank page. An initial
RP52 wrapper retained old numeric row addresses using a searchable index.
That version reproduces the records, but searching can cost about 30,000 AVR
clocks per decoded row. It is not the intended renderer path.

`build_native_direct_layout.py` removes that wrapper and rebinds **every pose
and predictive row program** to direct TR47 record IDs. Pose coordinates and
calibrated actor operands remain unchanged. The bounded pose forest is then
recompressed with maximum parent depth three. `native_row_rebind.py` decodes
each predictive payload, changes only its SPI references, rebuilds pointers
and deduplication, and verifies the inverse transformation of every row.

The PN52 image retains the original virtual ROM page map, crowd ABI, mutable
tile shadow, audio, and NV51/VH50 graphics seed. New records use:

- **PT52**, at EXTRA+437: magic, logical stream size u16, segment count u8,
  match u8, then up to five `(logical u16, physical u24, size u16)` entries.
- **TR47**: a 12-byte header, three-byte directory entries, and a shared pool
  of exact literals with implicit zero prefix and tail.
- **NR52**, at EXTRA+398: the existing predictive lookup grammar with direct
  record IDs, reencoded payloads, and rebuilt offsets. The segment directory
  has room for at most six parts before PT52.

PT52 adjacent logical segments overlap by 21 bytes. Every literal of at most
22 bytes can therefore be read from one physical span, even at a split. No
physical span crosses a 64 KiB SPI bank boundary. Current images each need
one packet segment; synthetic tests exercise split layouts.

## Production C consumers

`PunchOutNativeDirectRecords` owns 16 caller-supplied bytes, no cache, and no
static SRAM. It shares the physical SPI and epoch provider in
`PlayableNativeRows.c`. `Init` validates PN52/PT52/TR47 and the selected match.
`Decode` produces one atomic 22-byte record. `Describe` returns its physical
literal address, zero prefix, and length without decompressing a full row.
Blank records return address zero, prefix 22, and length zero.

The ID argument is deliberately 32 bits: a malformed old 17-bit address must
not truncate into a valid new ID. Invalid IDs leave the output unchanged;
IO/format failures remain sticky until initialization. Interrupted physical
reads retry at most three times. State, stack, and output must survive IRQs;
the source image must remain immutable. Component tests do not prove those
ownership conditions for a future combined renderer.

`PO_NativeDirectMetadata_Init`, declared in `PunchOutNativeDirectMetadata.h`,
explicitly selects PN52/NR52 in the existing 28-byte row storage reader with
its caller-owned 16-byte cache. The ordinary initializer still accepts only
PN45/NR45. Lookup and prediction algorithms are unchanged; their SPI results
are IDs and must go to the direct consumer. **Never pass NR52 IDs to the old
physical-address `PO_NativeRowCommand_Build` or old raster.** A new command
ABI and timed consumer are still required.

The handoff seed reader accepts both PN45 and PN52, while still requiring
NV51's explicit match tag and VH50's exact graphics register/OAM payload.

## Verification and limits

Both GCC 7.3 and GCC 16.1 AVR runs exhaust all **38,053** normal/tired records,
using actual kernel SPI instructions and a completed-transfer timing model.
Decode and Describe each reproduce the original bytes, including synthetic
segmentation, invalid wide IDs, malformed initialization, and epoch faults.

| AVR component | GCC 7.3 | GCC 16.1 |
| --- | ---: | ---: |
| Maximum Decode clocks over every resident record | 1,884 | 1,798 |
| Maximum Describe clocks over every resident record | 903 | 871 |
| Linked test text, bytes | 2,590 | 2,654 |
| Maximum component stack, bytes | 100 | 119 |

Each compiler run also verifies 99,184 logical metadata bytes and 313,944
host selection queries against the previous PN45 reader, substituting IDs
only in the independent expected result. Of these queries, 249,302 resolve
successfully. Actual AVR tests sample 896 selections across all 14 profiles,
including rejections; this is not exhaustive AVR lookup coverage. The row
selection can still cost about 56,000 to 61,000 clocks and needs band reuse or
another measured optimization before a live frontend can call it frequently.

`test_native_video_core.py --seed-layouts ... --resident-reads` links the
actual `PlayableStorage.c` mapper/cache and the SPI Mac sequence mode. Its
physical provider copies only from the chosen 128 KiB image; there is no
full-ROM fallback in the port executable. The independent reference still
executes the original ROM. The host comparison covers gameplay/graphics RAM,
working and displayed OAM, committed sprite height/banks/scroll, and all 211
Mac/referee tile-shadow bytes. It does not emit Uzebox scanlines or prove
AVR whole-bout speed. `test_native_resident_diagonal.py` reuses this bound
executable for simultaneous and staggered directional transitions, restarting
between short chunks so an ended bout cannot hide untested later inputs.

Current resident-image core replays match **17,408 updates**: all 14 profiles
with defense/pressure inputs (14,336), Joe/Kaiser/Sandman exhausted under
pressure (1,536), and Kaiser/Sandman starting with one health (1,536).
The resident diagonal replay adds **10,380 exact updates in 30 independent
chunks** for Joe, Kaiser, and Sandman, fresh and exhausted. Each stream covers
28 directional blocks with component arrival offsets from -3 through +3 input
polls. This new resident-reader diagonal run covers those three opponents;
the earlier full-ROM diagonal campaigns have a separate, broader scope.

The authoritative current results and exact source/image/executable bindings
belong in `build/native-motion-verification-v52.json`. Older v51 reports that
bind the changed seed reader or test orchestration are historical; their
exact baseline files remain under `build/native-metadata-baseline-v51/`.
