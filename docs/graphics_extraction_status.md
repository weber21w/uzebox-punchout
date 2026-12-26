# Graphics extraction status

## v102 status

The live-fight bridge now carries the persistent MMC2 low-pattern FE bank
selected through `$A9 -> $C000`. Dual incoming-`$A9` probes classify the
negative-`$A0` path for all 556 valid selectors: 397 explicitly set a bank and
159 preserve the previous value. The valid set values are `$00` and `$08-$1F`.
Positive nonzero `$A0` takes a reduced `$C890` path that skips the record CHR
command, so the runtime resolves it as a keep regardless of `$A1`.

The ordered v101 corpus now commits `$A9/$69` with OAM. Its 939 validated
renderer calls comprise 435 effective sets and 504 keeps, producing 25 low FE
banks (`$05` and `$08-$1F`). The reset value is `$05`; high-pattern FE shadow
`$69` stays `$1D` in every valid probe and committed state. The generated C
state, `PunchOutRenderState`, and debug screen expose the current low FE bank.

ROM-free validation covers both `$A0` paths, every selector action, ordered
before/after continuity, all 489 OAM/bank states, high-bank invariance, and all
host C translation units. CHR tile conversion, low-pattern scene placement,
ring/HUD reconstruction, common OAM composition, and the final renderer remain
open.

## v101 status

The proven live-fight stream corpus now has ordered persistent-OAM execution.
All 167 frame-code bindings run through repeated original `$C550` dispatches;
every nonzero `$A0` immediately invokes the original `$C890` renderer against
the preceding command's OAM. The result is 1,412 ordered dispatches, 940
renderer calls, and 489 unique exact OAM images including reset. The renderer
mix is 477 family-0, 63 family-1, and 400 family-2 calls.

Of the 167 traces, 164 close a reachable reset/profile command-cursor cycle.
Three frame `$1B` bindings sharing `$8DAE` stop explicitly where zeroed live
combat RAM chooses an invalid branch. A total of 939 renderer calls match the
v100 complete selector maps; one Mike Tyson `$A1=$FA` return is retained and
labeled as an out-of-map baseline artifact rather than promoted to a pose.

The new ROM-free host test validates all cursor links, cycle boundaries,
selector matches, exact 256-byte OAM images, byte deltas, visibility counts,
and the reset latch sprites. This captures ordered opponent-profile OAM effects,
not the full NMI: Mac, referee, latch/effect layers, elapsed `$92` timing,
CHR-bank decoding, ring/HUD assets, and the Uzebox renderer remain open.

## v100 status

The live-fight selector corpus now covers all three graphics families behind
all 15 confirmed Rev-A fight profiles. Eleven shared maps contain 563 candidate
slots: 556 execute the original `$C890` renderer successfully and seven remain
explicit renderer-invalid holes. Valid coverage is 428 family-0, 28 family-1,
and 100 family-2 selectors. All 90 graphics-writing first-dispatch rows
cross-check exactly against the expanded corpus.

The generated runtime stores the shared maps once and aliases the 15 profile
keys onto them. It accepts all validated later-stream selectors and rejects
odd, out-of-range, invalid-hole, and unknown-profile values without changing
the persistent pose. `$FFFF` marks invalid slots because two validated records
legitimately resolve to pose pointer `$0000`.

Host validation covers 167 proven first dispatches, 556 unique selectors, 769
valid profile-expanded lookups, every aliased invalid hole, persistence rules,
generated freshness, and warning-clean compilation of every C source.

## v99 status

The runtime bridge now resolves graphics writes reached after the first command
of an active `$C550` stream. The 90 exact writing rows in the v97 manifest form
68 conflict-free `(body bank, matchup, $A1)` selectors. When handlers 0, 1, 4,
5, 6, or 7 write live graphics state, the core publishes the current
`$A0/$A1/$B0/$B1` values and resolves the profile-local `$A1` selector to the
exact `$C890` family and pose-record pointer.

An unknown profile/selector returns a distinct unresolved result and leaves the
last valid presentation state intact. First-dispatch coverage remains all 167
proven bindings (90 updates and 77 no-writes); v99 extends when those known pose
selectors can be applied rather than claiming additional extracted records.

Validation covers all 167 first-dispatch lookups, all 68 live selectors,
persistence across no-write/unproven/unresolved results, generated-file
freshness, and warning-clean host compilation of every C translation unit.

## v98 status

The exact v97 first-dispatch manifest is now connected to the Uzebox runtime.
The generated bridge recognizes all 167 proven profile/frame-code keys, stores
full records for the 90 graphics-writing states, and uses compact profile masks
for the 77 proven no-write states. Runtime presentation state persists across
no-write and unknown lookups, matching the renderer ownership rule instead of
blanking the active pose.

The bridge publishes `$C890` family, pose-record pointer, and
`$A0/$A1/$B0/$B1` through `PunchOutRenderState`. This is runtime integration of
the current extraction coverage; it does not increase the 44 unique live pose
records or make their persistent-OAM layers self-contained.

Validation now includes all 167 generated lookups, persistence semantics, stale
generated-file detection, and host compilation of every C translation unit with
warnings treated as errors.

## v97 extraction result

The graphics pipeline now covers six distinct layers:

- complete raw 128 KiB CHR inventory in 32 MMC2-sized 4 KiB banks;
- validated static MMC2 setup/profile metadata, including active-fight base
  quartet `05/05/00/1D`;
- exact runtime fight palettes and opponent-presentation palette patches;
- exact opponent-presentation OAM expansion for both pose records in all 16
  profiles;
- exact profile-specific presentation background writes and BG/OAM composites;
- exact frame-code-to-live-renderer state and pose-record mapping for the current
  proven fight corpus.

v97 executes the original `$C550` frame-command dispatcher for 167 proven
opponent frame bindings, then resolves `$A0/$A1/$B0/$B1` through the original
`$C890` live-fight graphics dispatcher. It resolves 90 first-dispatch graphics
states and 44 unique bank-local pose records with zero emulation errors.

The pass also establishes that many live records mutate persistent OAM rather
than defining self-contained metasprites. Reset-baseline previews are therefore
exact diagnostic write footprints, not finished boxer pose sheets.

## Live-fight graphics state bridge

The exact path is:

```text
proven frame code + stream pointer
  -> $C550
  -> $A0/$A1/$B0/$B1
  -> $C890
  -> opponent header graphics root
  -> family pointer table + selector
  -> bank-local pose record
```

Coverage:

- 15 fight profiles;
- 167 proven frame-code bindings;
- 90 first-dispatch graphics-writing states;
- 77 valid no-write first dispatches;
- 44 unique bank-local pose records;
- 75 family-0 full-expansion states;
- 15 family-2 relative/overlay states;
- zero emulation errors;
- 15 representative reset-baseline OAM diagnostics.

Generated metadata:

- `docs/live_fight_graphics_headers.csv`
- `docs/live_fight_frame_graphics_states.csv`
- `docs/live_fight_reset_baseline_oam_sprites.csv`
- `docs/live_fight_graphics_states_summary.txt`
- `docs/live_fight_graphics_state_bridge_notes.md`

The extractor checks Rev-A signatures at `$C550` and `$C890` before executing the
fixed-address routines.

## Presentation OAM expansion

The record pointer at `+$02` selects a two-entry pose table. Setup calls `$C85C`
with offsets zero and two. The extractor maps the original ROM banks and executes
the fixed-bank expansion chain directly:

```text
$BEED  apply the record's post-structure OAM patch list
$C85C  select and initialize a pose record
$C978  expand relative positions
$CC8B  expand attributes
$D176  expand tile numbers
```

The `$AF4F` OAM entries 0-2 are also installed because tiles `$FD/$FE` are used to
control MMC2 latch state. Those hardware/latch sprites are excluded from visible
pose counts.

Results:

- 16 profiles and 11 canonical asset groups;
- 32 profile-pose rows;
- 21 unique pose pointers;
- 382 detailed visible-sprite rows across all profiles;
- 276 visible sprites across both poses of the canonical groups;
- 1-30 visible sprites in a canonical pose.

Generated metadata:

- `docs/presentation_oam_poses.csv`
- `docs/presentation_oam_sprites.csv`
- `docs/presentation_oam_poses_summary.txt`
- `docs/presentation_oam_pose_notes.md`

## Presentation background expansion

The record pointer at `+$00` selects a background command pointer table. Setup
always runs selectors 1 and 3 through `$C105`; selector 2 is conditional on
`$03D1>=2`. The extractor emulates `$2002/$2006/$2007` and records every write
made by the original compressed interpreter.

Results:

- 16 profile rows and 11 canonical groups;
- 942 ordered PPU writes across all profiles;
- 28-110 final visible portrait tiles per canonical group;
- profile regions at approximately X=160-239, Y=32-127;
- recognizable private BG+OAM composites using exact A/B palette patches.

Generated metadata:

- `docs/presentation_background_profiles.csv`
- `docs/presentation_background_ppu_writes.csv`
- `docs/presentation_backgrounds_summary.txt`
- `docs/presentation_background_notes.md`

The profile background uses the initial low/FE `$C000` CHR bank. Pixel zero is
transparent in previews because `$3F00` and the common frame are loaded by the
larger presentation setup, not by profile `+$00`.

## Existing palette result

The confirmed fight palette path remains:

```text
$AC22  map selected opponent body bank
$AF5B  select header palette pointer at +$06+$03
$BED9  copy 32 bytes to $0480-$049F
$AF0B  upload to PPU $3F00-$3F1F
```

All 15 confirmed fight profiles use 9-12 distinct NES colors after six-bit
masking, so the core fight scene remains compatible with a 15-color Mode 13
palette before optional overlays.

## Existing MMC2 mapping

The active-fight base configuration remains:

```text
$B000/$C000/$D000/$E000 = 05/05/00/1D
```

The fixed setup catalog contains 12 resolved rows and 10 unique quartets. The
presentation table contains 16 records, 11 unique asset groups, and four initial
MMC2 configurations. NMI-driven `$A9 -> $C000` and `$69 -> $E000` writes still
require per-animation tracing for complete live-fight composites.

## What remains

1. Execute common Mac, opponent, referee, and effect OAM layers in original frame
   order to reconstruct complete live-fight poses.
2. Trace live-fight dynamic MMC2 FE-bank changes per action/animation.
3. Reconstruct ring, HUD, menu, and other nametable/attribute data.
4. Decode the common presentation frame/text setup around the profile layer.
5. Choose final Uzebox palette indices, convert assembled assets, and replace the
   diagnostic renderer.

## Practical completion estimate

- Raw CHR inventory/extraction: complete.
- Static MMC2 setup mapping: substantially started.
- Fight palettes: complete for all confirmed fight profiles.
- Presentation palette patches: structurally complete.
- Presentation OAM overlay extraction: complete for the 16 known profiles.
- Profile-specific presentation background reconstruction: complete.
- Common presentation frame/text reconstruction: not started.
- Live-fight frame/state-to-pose-record bridge: complete for the current 167
  proven first-dispatch bindings and all 556 renderer-valid profile selectors.
- Complete live-fight OAM pose composition: started; persistent layer ordering
  and dynamic banks remain open.
- Ring/HUD/background reconstruction: not started.
- Uzebox conversion and runtime renderer: not started.

Overall graphics extraction/reconstruction remains roughly **50% complete**.
The complete validated selector maps are now usable by the runtime, but the
next highest-value extraction step remains full live-fight OAM composition
with dynamic MMC2 tracing, followed by ring/HUD background reconstruction.
