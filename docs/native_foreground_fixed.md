# Allocated predecoded foreground and one-pass assembly key (v65)

Goal active/incomplete. These are native frontend components, not a shipped
playable target. Production selection, final fight pixels, physical field469
handoff, full-target flash/SRAM/stack and whole-bout pacing remain unproved.
The release is unchanged; distribution still requires one padded PUNCHOUT.UZE
with dependency-embedded assets and no EEPROM or runtime sidecars.

## Allocated FG64 images

`allocate_native_foreground_fixed.py` replaces the FG62 index and relocates
NR52 lookup segments using the existing bank-contained allocator. All14 images
are exactly131072 bytes. Every other region is byte-identical, including full
opponent ROM data, graphics records/IDs, audio, seed, glyphs, crowd and ring.
The immutable NR52 logical stream and its drawing operands are preserved.
Sandman has3990 free bytes. This is an actual nonoverlapping allocation, not
just an aggregate byte estimate. Its NR52 metadata needs two segments; the
other profiles need one.

FG64 retains full keys and hash chains and uses fixed25-byte vectors: an
8-bit support mask and eight {ID16,signed-origin8} entries. The v64 host probe
already proved2966040 numerical selections for1605 keys against FG62 across
all231 legal anchors and all8 canonical fine rows. Zero ID still usesX88.
A zero support mask is allowed. No runtime accepts FG64 through the old FG62
initializer, and these images cannot use the legacy pose frontend.

## Runtime and assembly

- `PunchOutNativeForegroundFixed.c`: FG64 initializer and checked final IO/
  commit adapter. It validates magic, grammar2, dictionary bounds, vector
  region divisibility/alignment, IDs/zero/count compatibility and epoch.
- `NativeForegroundFixedDecode.s`: public fixed decoder. The first pass checks
  every supported ID and determines placements before output writes. The
  second writes eight results in original-fine order, applying phase rotation.
  Unavailable rows are {65535,0}; no selection/error leaves output unchanged.
  It uses18 saved registers, no local frame/static SRAM, and372 text bytes.
- `PunchOutNativeForegroundFixedDecode.c` and FixedReference.c: independent C
  decoder and exact-key matcher references for tests/host replay. Production
  lookup uses the v64 assembly matcher with its final call bound to the new
  FG64 finish. Checked IO, final commit and Rows_Fill remain C.
- `NativeForegroundKeyFast.s`: one OAM scan when capacity>=249 guarantees the
  largest output fits. It emits temporary absolute positions/phases, then
  normalizes only contributing entries. Invalid/empty inputs and small-buffer
  atomicity retain the old contract; capacity<249 uses the original bounded
  assembly key implementation. Full path saves12 registers, no static SRAM.
  Fast public function410 text bytes plus bounded fallback426 bytes; this is
  not a whole-target flash delta. State/key/OAM/output must remain stable and
  disjoint as required by the original API.

Each compiler passes4388 decoder differentials, including3210 real-key cases,
widths1..16, all fine rotations, mask0, zero ID, signed placement boundaries,
malformed last ID, truncation, nulls and seeded bit flips. Assembly total
2755650 clocks vsC5056688/5099108; maximum834 vsC1390/1439. Observed combined
component stack45/46 bytes includes the C reference. Public decoder output
is unchanged on failure.

The full key semantic/AVR/C suite passes4467 cases per compiler, including
small capacities, nonempty/empty OAM, both heights/flips, invalid inputs and
original display fixtures. No output/OAM/callee-save/stack guard differences.

Each matcher fault suite passes1157 assembly/C differentials, including477
payload-byte epoch interruptions with key-scratch reclamation, a249-byte key,
unknown keys and bounded cyclic chains. Twenty-seven malformed FG64 headers
reject atomically. Minimum real SPI receive lead remains17 clocks. These are
logical epoch faults, not actual preempting ISR/SPI admission.

## Actual AVR stage cost and row equivalence

Both ordinary FG64 and FG64+fast-key variants now compare EVERY one of22
sampled fields against the original FG62 scalar C per-line implementation on
its original allocated image. All432 staged bytes per field match, across all
14 profiles. OAM, guards, other SPI contents and active raster storage remain
unchanged. Six malformed staging layouts still reject before writes.

| Initial field | GCC7 v64 -> FG64 -> fast-key | GCC16 v64 -> FG64 -> fast-key |
|---|---:|---:|
| Joe | 203054 -> 137198 -> 127045 | 208424 -> 141811 -> 131644 |
| Sandman | 230805 -> 159187 -> 147172 | 237649 -> 165094 -> 153062 |
| Macho | 231539 -> 156931 -> 144740 | 238059 -> 162503 -> 150295 |

Sandman improves36.24%/35.59% against v64. Fast-key sample ranges are
115832..189280 /119309..198725 clocks. Only4/22 per compiler fit the optimistic
124440 clocks outside the current ISR. These costs EXCLUDE glyph/actor work,
source-cache fill, command generation/publication, gameplay and outer IRQ.
They do not prove full-speed gameplay or whole-bout pacing.

Component stack maxima123/119 include initialization and scalar benchmark
roots, not nested main+IRQ. The unchanged324-byte workspace and6-byte token
are used; no new static SRAM or SPI staging allocation. Logical cutoff124440
still returns invalid/unready, changing only342/318 private staging bytes.
No real shared-SPI arbitration or old-front expanded-cache safety is proved.

The profiling utility uses its own caller setup; use the stage test above
for authoritative field clocks. Exclusive attribution on Sandman's fast path
finds31550 clocks in key generation,27352 in physical SPI reads,23952/19885 in
Rows_Fill,15900/15998 in the matcher,12824 in the decoder,12348/12544 in checked
read,8731 in writes,5892 in events,4032/4848 in final decode coordination,
and3139 in vector-pointer modulo validation. These are concrete next targets.

## Original-ROM replay scope

The FG64 C frontend model is integrated at the actual A644 Present hook in the
host core. Across14 profiles x2 bound input streams x512 fields =14336 fields,
2064384 foreground scanlines, gameplay RAM/early OAM/display banks,211-byte Mac
PPU shadow and source RGB/placement match executed original-ROM behavior.
The real resident seed and sparse-ROM provider are used. There is no frame/
pose selector, mid-bout resync, RAM repair or invincibility.

This host run executes the C reference frontend, not AVR assembly, and reuses
the v54 bound streams. It is not independent unseen-input/catalog coverage,
final Mac/ref/background composition, live HUD/crowd/palette animation, a
physical469 handoff or a full native bout-speed proof. The assembly boundary
is verified separately by the decoder/key/matcher and real AVR stage tests.

Next work must reduce complete preparation and integrate the full frontend.
Avoid assuming a field-wide visible-sprite mask removes most scans: a read-only
inventory found first-field unions38..54 sprites (Sandman42), versus61 scanned.
Checked IO/coordinator assembly, exact reuse, more efficient index transactions
and source-cache failure safety are stronger targets. A second expanded cache
is still unimplemented; aggregate headroom after3456 bytes would be only534
at Sandman and actual placement/ownership must be proved. A CURRENT full-target
link and final font relocation are still required; historicalv46 69406/61440
bytes is not the current native frontend cost. Do not ship component images.

Authoritative aggregate: `python3 tools/verify_native_v65.py`.
