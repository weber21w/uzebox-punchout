# Native foreground source coverage (v61)

The live native frontend cannot assume that the opponent's displayed OAM is
one complete legacy atlas pose. The executed-ROM display corpus contains
2,588 fields whose full foreground silhouette/color placement matches no
single stored pose after translation. The row resolver must use the live
sprite composition. This checkpoint adds missing source rows, not that resolver.

The goal remains incomplete. No new cartridge is released or selected by the
production game. Field 469, whole-bout native graphics/pacing, full target flash
and SRAM fit, and preparation deadlines are still unverified.

## Audit

`audit_native_foreground_atlas.py` consumes the source-bound v54 captures:
14 opponents, two deterministic 512-field input profiles each, 14,336 fields
and 7,806 distinct displayed snapshots. The captures were taken at A644 after
DMA, following natural original-ROM entrances without mid-bout repair.

The independent source renderer uses committed OAM, hardware sprite height,
low/high FE CHR registers, horizontal/vertical flip, and first-sprite ownership.
It intentionally preserves the port's all-sprite graphics rather than adding
the NES eight-sprite pixel dropout. Reserved OAM entries 0–2 are omitted.
It retains the already verified `native_port_palette` projection onto the
existing atlas colors. It does not introduce another color approximation.

An independent forward owner walk renders `foreground_key` inputs. All
1,124,064 unique-snapshot scanline observations agree with the reverse OAM
painting renderer; 63,032 distinct `(fineY, foreground_key)` inputs have no
pixel alias. This is a host input/ownership check, not a timed AVR frontend.
The row coverage viewport is NES X 16–239, Y 80–223. The whole-pose diagnostic
also includes sprite pixels outside that vertical viewport; it is not a
production pose selector or placement proof.

The old resident pool lacks 473 distinct cropped foreground strips in that
viewport. They affect 417 fields and 34,137 weighted scanlines. Of those
scanlines, 9,799 match an existing strip only when mirrored. All tested Joe,
Kaiser, and Sandman foreground strips were already available; their unresolved
live selection/timing issues must not be labeled missing source art.

There are also 108 fields with a hardware palette differing from the steady
fight palette. This checkpoint records that fact but does not verify native
palette animation, priority against Mac/background, HUD, or crowd composition.
Nor does this 512-field corpus prove source coverage for every future bout,
round, reaction, or fuzz input. Unknown live semantic inputs must remain
explicitly unsupported until resolved from the original ROM.

## Lossless source additions

`probe_native_foreground_supplement.py` tries all legal blue padding positions
within a 64-pixel source. It uses exact resident triplet colors and the final
pixel's blue XOR. It appends TR47 IDs while preserving every old ID and its
22 bytes. The literal pool is overlap packed again, and every old/new record
is independently reconstructed.

| Opponent profile | Added rows | Packet growth |
| --- | ---: | ---: |
| 3, Don Flamenco I | 164 | 1,305 bytes |
| 4, King Hippo | 17 | 268 bytes |
| 8, Soda Popinski | 90 | 1,119 bytes |
| 9, Bald Bull II | 4 | 17 bytes |
| 10, Don Flamenco II | 82 | 715 bytes |
| 12, Super Macho Man | 116 | 1,423 bytes |

The other eight profiles are byte-identical to v57. Total growth over the
fourteen separately loaded images is 4,847 bytes; it is not simultaneous RAM.

All but one strip encode with the existing RGB tables. Macho Man's remaining
15-pixel mirrored strip needs triplet `(23,164,23)`. Code 246 is unused by every
old TR47 source and every previously added source. Its first-column color is
already 23; only its second/third-column entries change. The complete first
RGB page is unchanged, as are every old record's decoded 64 pixels. No palette
page or runtime allocation is added. The supplemental row uses the existing
full-source path when its last byte prevents masked direct scanout.

`allocate_native_foreground_supplement.py` produces
`build/native-foreground-allocated-v61`: fourteen 131,072-byte candidate images,
still PN52/PT52/NR52/NV51/SC57 with ten-byte commands and 144 source slots.
Every TR47 packet remains one bank-contained segment. NR52 metadata is moved
as needed while preserving its complete logical stream and all font operands.
The SC57 record count is updated. Hippo's initially empty pixels/tags move to
other existing holes; their physical addresses are updated in SC57. There is
no extra framebuffer, cache slot, or SRAM requirement. The minimum free space
is still 1,308 bytes, in unchanged Sandman.

All retained opponent ROM pages, Mac/referee glyphs, pose programs, ring,
crowd, sound effects, PCM/music, seed, and other immutable regions remain at
the same addresses with the same bytes. Changed regions are strictly checked.
An allocated source ID is not yet selected from live OAM by the renderer.

## Verification and continuation

The confirmation audit repeats the original displayed fields against the
new allocated source pool. Every audited foreground strip is now available
at its exact existing port colors. It still does not select source IDs at
runtime, establish their runtime X positions, or render a complete fight.

The v60 assembly descriptor is exercised against all 38,526 new/current IDs
on both compiler fixtures, including independent reconstruction of each
22-byte record, full ABI/state equivalence, synthetic windows, segmented
fallbacks, malformed inputs, and epoch/corrupted-receive faults. The existing
source-cache test also runs against all new images, covering all records on
the host and actual SPI cache preparation for all fourteen AVR profiles.

Keep the v60 timing limits explicit: repeated preparation was already over
the optimistic field budget before the missing glyph/OAM/NR52 frontend and
gameplay costs. New asset coverage provides no speed or deadline proof.

Next, connect live OAM row resolution and mapper/glyph state to command
preparation, with exact unknown-input handling and placement checks. Reuse
the added source IDs; do not install a snapshot/frame-index replay as the
runtime renderer. Obtain a fresh full-target link early, then implement the
critical resolver/preparation paths in assembly and prove original field-469
handoff and whole-bout normal/SLOW pacing before packaging one padded `.uze`.
