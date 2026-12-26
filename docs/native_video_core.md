# Native core graphics handoff (v50)

Current follow-up: [direct resident records (v52)](native_direct_records.md)
documents the PN52 images and the production storage reader used by the host
core replay. The full-ROM host-reader and unallocated-table limitations below
describe the original v50 checkpoint. A live AVR renderer and field timing
remain unverified in v52 as well.

The `PO_NATIVE_VIDEO=1` path connects the actual C890 producer and Mac tile
consumer to `PunchOutCore`. It is verified with a host frontend and executed
original-ROM NMIs. **It is not selected by the playable AVR frontend, and
does not establish a shippable build or full-speed rendering.**

The core now calls C890 after opponent frame-command processing even if no
command was dispatched. It also consumes the intermediate guard-height pose
corresponding to the ROM's C51B call before the next frame command can replace
it. The C4E7 VM has restored the guard-defense bytes by then; C890 does not
read those bytes. Neutral initialization retains the original 8x16 PPU control
bit. The feature uses caller-owned OAM, with no new core fields or static OAM
allocation. `PO_NATIVE_VIDEO` defaults to zero.

At the early field boundary the native Mac tile consumer runs before the new
gameplay update. Mac pose requests resolve their real destination and stream
pointers instead of just changing the ready flag. The presentation hook runs
after queue consumption and before gameplay can mutate working sprites.
Its caller must finish preparing commands or snapshot the required data before
returning; a pointer into mutable working OAM cannot be used by a later raster.
HUD, crowd, palette, mapper traversal, raster publication, and full field
timing are still the frontend's responsibility.

## Findings from original execution

`probe_native_video_handoff.py` runs complete original entrances, then normal
and pressure inputs for 512 updates against each of 14 opponents. Its 14,336
updates prove the observed early ownership boundary at ROM A644: working OAM
equals DMA-visible OAM there, and visible OAM, nametable/palette data, hardware
CHR banks, and hardware control remain stable afterward within those NMIs.
Prior scroll and prior low-FE shadow match the displayed context; the final
high-FE shadow matches the committed hardware bank.

Waiting until the first C890 call is unsafe in **41 observed fields**. The
star-animation stage has already changed working OAM by then. Also, the
geometry byte `$80` disagrees with displayed sprite height in **122 fields**.
The display height must use the committed PPU control bit, rather than the
geometry interpreter's current stride. These are observations over this
corpus, not an exhaustive statement about all future NMI paths.

The reference executes original control flow and data but omits the existing
offline sprite-zero busy wait. It is not a cycle-accurate NES emulator, and
does not prove physical scanline timing or the Uzebox's field-469 handoff.

## Bugs exposed and fixed by the combined replay

The original star-animation code writes `$0208` and `$02FC..$02FF` before
C890. `PO_NativeRewards_StarsFrame` previously wrote the obsolete RAM sprite
page. Its `PO_NATIVE_VIDEO` path now writes the caller's persistent working
OAM. Piston Honda pressure tests first exposed the missing tail sprite.
Default-mode stores still use the original logical RAM mapping.

The get-up input path at B4EC/B4F0 submits a pose and immediately calls the
Mac pose resolver. Merely setting the queue to ready kept the previous pose's
tile pointers. The native-video path now submits `$81` and resolves the new
destination/stream immediately. Kaiser and Sandman low-health replays exposed
this defect. The old UI path is preserved when the feature is disabled.

## Current verification

`test_native_video_core.py` compiles the current core, native OAM, star
animation, pose resolver, and tile decoder together. The host frontend seeds
OAM and graphics registers once from the original entrance, then never
resynchronizes RAM, OAM, or the persistent tile shadow. It compares gameplay
and graphics registers, all 256 working-OAM bytes, all 256 displayed-OAM bytes,
display bank/height/scroll, and every byte of the 211-byte Mac/referee shadow
after every update.

| Report | Cases | Exact updates |
| --- | ---: | ---: |
| `native-video-core-final-v50` | 28 | 14,336 |
| `native-video-core-final-exhausted-v50` | 28 | 14,336 |
| `native-video-core-getup-v50` | 2 | 1,536 |

The first two cover all 14 opponents with defense and pressure inputs; the
last covers Kaiser and Sandman starting with one health. Total: **30,208**
exact updates, without invincibility or mid-bout state replacement. Fixed
seeds, entry RAM, entry PPU data, controller bytes, generated harness, source
bindings, and executable hashes are retained. Earlier smoke, star-only, and
pre-fix reports are historical; interrupted roster runs are incomplete.

This combined verification uses full logical host RAM and a direct ROM-data
reader. The standalone C890 component's real AVR/SPI and physical 816-byte
packed-RAM tests remain separately valid. The combined core, callbacks,
sprite buffer, and IRQ have **not** run together on AVR. Exact PPU/OAM state
does not by itself prove that the incomplete renderer emits matching pixels.

An isolated default-mode packed `StarsFrame` link using LTO and the existing
optimization flags has no text growth with either compiler: GCC 7 is 420
bytes before/after, GCC 16 is 406 before/after. This is not a full target link.
Without LTO the GCC 16 helper can grow; retain the target flags or revisit
inlining when integrating the final frontend.

## Embedded handoff seed allocation

`allocate_native_video_seed.py` adds exact seeds to copies of all fourteen
131,072-byte PN45 component images. The reserved extension at `EXTRA+480`
stores an NV50 directory: magic, 16-bit logical size, segment count, then
three-byte physical address/two-byte length per segment. Transfers never
cross an SPI bank. The original PN45 magic and NR45 lookup stay unchanged.

The VH50 seed is 292 bytes: four-byte magic, 32 graphics-register values in
the tool's fixed order, then 256 working-OAM bytes. It contains no gameplay
snapshot. Allocation preserves old pixel/audio/table bytes and addresses,
apart from the formerly zero reserved directory. Seed regions cannot alias
any mapped ROM page. A persisted-directory round trip checks every seed byte.
The production loader has not yet consumed this format.

`native-video-seed-allocated-v50` has a minimum of **251 bytes free** in
Sandman. It is a component candidate, **not selected production data**. The
previous PN45/NR45 selection still has 543 free. The missing observed OAM
table pages remain unallocated: Sandman needs 3,072 bytes, so including the
seed leaves a 2,821-byte gap. TR47 savings remain a possible source of space,
but its old direct-record consumer must be replaced before adoption.

Next steps are the actual seed reader/ownership implementation, resident
table allocation, and a retained-row or native-command frontend with measured
cold costs and complete main-plus-IRQ memory/timing. The rejected unconditional
full-body framebuffer rewrite must not return. Full foreground coverage,
later rounds, field 469, HUD/crowd, and normal/SLOW whole-bout/campaign pacing
remain required. Only after these pass may one padded `PUNCHOUT.UZE` with
packrom `dependency=` embedded assets be released; no EEPROM or runtime
sidecars are permitted. No new UZE was produced here.
