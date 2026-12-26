# NR52 lookup assembly (v108)

`src/NativeRowLookup.s` now implements both `PO_NativeRowLookup_Find` and
`PO_NativeRowExtended_Find`. The original C sources remain unchanged as the
oracle. This reduces actual renderer flash usage without changing metadata,
calibrated graphics, dictionary rules or public selection behavior. It is a
component checkpoint; production remains PO_NATIVE_VIDEO=0 and no UZE ships.

The shared assembly backend handles class/origin/fine checks, foreground input
validation, the extended-Mac overlap guard, signed extent/clipping, direct roots,
complete entry scanning (including duplicate rejection), foreground dictionary
exceptions, sparse vector masks, blank vectors and bounded atomic selections.
All reader calls use the original C NR52 reader and real kernel SPI provider.
There is no new static RAM or SPI allocation. A 40-byte private frame plus saved
registers replaces C temporaries. Required-read failures restore the original
frame directly; dictionary equality retains the soft read/error distinction of
C before deciding whether to fall back to the ordinary vector.

## Direct original-C comparisons

`tools/test_native_row_lookup_asm.py` independently builds the unchanged C and
new ASM entry points on both GCC 7 and GCC 16. Each runs against the same
original storage code and real kernel SPI instructions. Every comparison checks
status, all 28 reader bytes, all 16 cache bytes, the seven-byte selection, exact
physical SPI read addresses, provider count and observed epoch event. It checks
ABI-preserved registers, r1, SP, read/write bounds, immutable keys/foreground,
canaries, no SPI writes, idle SPI at return and atomic selection on every miss.

The 4,399 deterministic cases per compiler include 1,792 allocated semantic
queries, 336 extended solo queries and 1,344 extended occlusion cases across all
14 real images. Additional structured metadata exercises every flags byte,
every fine-Y byte, table/exception/dictionary/vector corruption, actor/foreground
boundaries, NULLs, prior reader state, actual provider failures and beyond-end
failure-index controls, and physical-byte epoch changes with reader retries.
The structured fixture is a complete semantic table inside an actual NR52
segment, not a mocked logical read function. Its header declares one real
dictionary key and the reader is freshly initialized from that header. Explicit
controls require exact exception, ordinary vector, exception fallback and blank
selections. This corrects the initial fixture, which reused Sandman's zero-key
reader and could agree with C on an error instead of exercising a valid match. The provider-failure cases assert
that the chosen call actually failed; beyond-end controls are labeled separately.

The final direct digest is
`f1f10c86de6c7add18f673a677a820449c6dd0e827e1992f104b34d5cf9baf63`
on both compilers. Maximum direct-suite stack is C127/ASM121 bytes on GCC 7
and C133/ASM131 on GCC 16. Both ELF sets are retained with source bindings. This is a finite metadata/API
proof. It is not fresh execution of the NES ROM or a proof of all Mac mechanics.

## Linked full paired renderer

`tools/build_native_lookup_paired_avr.py` selects the new backend in the verified
v106 paired renderer. It links normally at 63,076 / 63,298 allocated bytes.
All eight graphics sections equal v102 byte-for-byte at the original addresses;
all flash ranges are checked for capacity and overlap. This component includes
actual source pair ownership, command preparation and combined publication, but
excludes the complete game/frontend/audio/ISR.

The unchanged `test_native_paired_renderer.py` executes the full roster (112
preparations) and selected referee inputs (16 preparations), per compiler. The
four alternating preparations per input use two cold pools and then two warm
pools. Every one of 18,432 semantic rows per compiler is checked against the
retained executed-ROM-input oracle; full commands/cache SPI match independent C.
Tests preserve old front sources/tags/dirty/commands and published metadata,
reject a front-buffer job before SPI, publish through the real combined
publisher, and exercise epoch/admission/source-owner faults in all seven pipeline
regions. These are selected fields, not a whole-bout timing test or a live ISR.

`tools/audit_native_lookup_performance.py` compares all 128 preparations with
v106, requiring exact command and semantic hashes, field metadata and SPI traffic.
Direct query timing is mixed. Extended-Mac occlusion checks improve; some general
lookups regress due to helper-call overhead. The ASM conversion is a code-size
win and is not represented as an across-the-board speed win. The full-field measurements show 120 improved preparations and eight selected
referee regressions on GCC 7 (25..944 saved clocks, up to 4,870 extra clocks).
GCC 16 has 120 unchanged preparations and eight selected referee regressions
(up to 12,002 extra clocks). All commands and SPI traffic remain identical.
Sandman color0 cold/cold/warm/warm costs are
1,168,464/1,019,396/443,865/443,868 on GCC 7 and
1,135,141/988,063/440,956/440,944 on GCC 16. These remain above 124,440;
cold/warm field costs still require substantial optimization for full speed.

## Completed-field reuse still does not link

The actual CF01 combined build selects both v107 transactions and the new
lookup, with all normal checks. The font/map input objects and requested eight
graphics addresses equal the valid paired build. All following links still fail;
no invalid binary is run.

| Combined renderer | GCC 7 | GCC 16 |
| --- | ---: | ---: |
| v107 allocated flash | 67,228 | 67,166 |
| v108 allocated flash | 66,388 | 66,486 |
| Bytes saved by lookup conversion | 840 | 680 |
| Still above 65,536 | 852 | 950 |
| Separate shared-C-helper experiment | 66,670 | 66,030 |
| Experiment still above 65,536 | 1,134 | 494 |

The C-helper experiment remains unselected and unexecuted. The actual rejected
maps/logs/objects are bound in `build/native-lookup-fit-v108.json`. This component
fit gap is not the complete application's flash budget: the full game, UI,
audio, ISR and their concurrent SRAM/stack still require integration and proof.

Next work is to remove the remaining real gap (checked paired Init and
predictor decoding remain useful ASM targets), place code around the identical
graphics, then execute the real CF01 cached/fallback fields. Lookup helper-call
overhead is also a concrete speed target; changing it needs renewed C/API and
full-field comparisons. Never drop checks or skip game/HUD/crowd/input ticks.

The full goal remains active/incomplete: perfect Mac movement against executed
ROM with deterministic fuzz, full game content, all critical assembly, physical
field-469 handoff/HUD/crowd, original raster graphics, full application fit and
normal/SLOW whole-bout pacing remain unproved. Keep the existing single padded
`dist/128k/PUNCHOUT.UZE` unchanged, with packrom dependency= embedded assets and
no EEPROM or runtime sidecars. No new playable/full-speed claim is made here.
