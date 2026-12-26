# Streaming foreground and shared full keys, v126 prototype

This is a structural prototype and a C reference for subsequent assembly
work. It is not selected for production. The active game goal remains
incomplete. The previous v125 checkpoint made progress; this work changes
the preparation dataflow and tests its original semantics rather than
claiming a finished game or a speed improvement.

The foreground prepass previously produced 144 packed ID/X rows in a
432-byte SRAM arena. Row composition later selected the priority-aware
foreground key again. The prototype replaces that private table with a
versioned streaming arena. A row callback selects foreground only when its
OAM event group changes, preserves the ordered full key, normalizes a
separate compact key for the original foreground-vector lookup, and returns
the actual fine-row ID/X. Composition consumes the retained full ordered key
through its existing checked memo. This does not reuse a prior frame's
foreground, compare only hashes, discard priority for composition, or
substitute compact keys for full keys.

The private arena is explicitly different from the public foreground API:

| Arena offset | Meaning |
| --- | --- |
| 0..306 | Full priority-aware key, maximum 307 bytes |
| 307..330 | Eight original fine-Y vector entries, three bytes each |
| 331..332 | Full key length |
| 333..334 | Immutable current-job pointer |
| 335..336 | Current interval start/end |
| 337..340 | Epoch, owner, ready tag, valid-fine mask |
| 341..348 | Eight-byte source descriptor |

The struct is 349 bytes and stays within the existing 432-byte allocation.
Its ABI tag is 214; it does not pretend to produce the old 144x3 table.
The compact key temporarily occupies work34..282. The composition key then
occupies work34..340 as before. Work18..19 holds the arena pointer only after
glyph classification: glyph loading owns work0..33 beforehand. The row body
installs the pointer after classification on every selected row. Keeping it
there across rows is invalid and was caught by the instruction bounds test.
Mapper/latch fields and the existing reader cache retain their allocations.
Events are copied into the existing stream's 18-byte vector before glyph work.
No new static SRAM, caller allocation, SPI bytes, images or runtime files are
introduced. The source, OAM, job and catalog remain immutable during a Run.

Both full and partial runners initialize the new arena. Partial phase0 uses
the actual selected assembly callback, not its unused C reference. The
generator asserts that full runner, partial runner, partial assembly callback,
row body and foreground memo are all replaced together. Phase1 batching,
dirty-mask admission, sparse skip guards, snapshot commit, final owner/epoch/
window checks and ready-last publication retain their original contracts.
The original viewport is resolved by the original row body and applied to
the composition header; sprite records retain original order and priority.

The C coordinator is deliberately retained as a functional reference. Key
normalization and the partial callback bridge are assembly, but the group
coordinator and full-key handoff still need assembly implementation and
timing verification before this prototype can replace v125. The initial
Sandman measurements are slower: GCC7's 32-row updates take
171439..185591 cycles versus 165994..179903 in v125; GCC16 buffer0/erase0
takes 170424..184496 versus 165468..179313. The C version adds 5445..5688
cycles G7 / 4956..5183 G16 on those updates. Cold paths also regress. It is
not a speed optimization selected on the strength of passing semantic tests.

The renderer verifier observes every successful streaming callback's actual
ID/X at a linked instruction label before composition changes the row. It
compares those results against the original host-C foreground oracle for
every successful preparation, including sparse updates and recoveries.
Initial complete rows also match the original-C semantic row stream, and
the command stream and temporal patch addresses remain independently checked.
The oracle never supplies foreground rows to the AVR model. The old SRAM
table comparison is replaced with the new ABI's actual per-row result
comparison; it is not silently removed.

Both compiler runs retain the v125 producer test scope: five G7 and 20 G16
base fields over profiles 0/11/13 and tired0, G7 buffer0/erase0 and G16 both
buffers/both erase modes. They execute 42/168 canonical preparations and
9/36 prior sparse recoveries; every previous fault counter matches. All
covered semantic and command hashes, modes, masks, transfer byte counts,
source pixels and old-front bytes match v125. Full producer maximum stack
stays 409 G7 / 452 G16. The small `foreground_clocks` value now measures
initialization only: the actual lookup work moved into row callbacks and
must not be presented as a foreground speedup.

Because lookup is now interleaved with row composition, a late foreground
format/error failure can leave private back-command writes where the old
prepass failed before those writes. No failed run may publish them or alter
the caller field. The non-header full-key-copy interruption test exercises
this mid-stream case and verifies fresh cold recovery.

The normalizer's separate tests retain 2023 original-AVR/independent-Python
comparisons, including all attribute bits, both sprite heights, 61 sprites,
clipping edges, 512 deterministic fuzz cases, all body Y values and 691
original-ROM display keys. They additionally verify that all bytes of the
retained full ordered priority key stay unchanged. These reuse existing
original-ROM display captures and do not execute the ROM anew.
The common normalizer result digest is
`75a145760146660a8d5747d6a1ad84e7b035d36c55879f1370dc0ee21cb953b3`.

Targeted fault tests inject epoch/window-close/owner changes after a group
ready store actually lands, during a non-header full-key copy, and at the
successful row-result return point. Every selected site must execute.
Failure preserves old front, publication metadata and caller field; Publish
rejects. Every fresh-epoch recovery executes the exact full cold command
stream and all 144 actual foreground results match the original C oracle.
These are logical state changes while executing linked AVR instructions in
the repository's CPU/SPI model, not physical video ISR preemption or a real
Uzebox run.

Selected prototype files are `src/NativeStreamingForeground.h`,
`src/NativeStreamingForeground.c`, `src/NativeStreamingForegroundRow.s`,
`tools/generate_native_streaming_foreground_v126.py`, and
`tools/build_native_streaming_foreground_v126.py`. The test drivers are
`test_native_streaming_foreground_v126.py`,
`test_native_streaming_normalize_v126.py`, and
`test_native_streaming_faults_v126.py`, all under `tools/`.

Prototype build flash is 61898 G7 / 61330 G16, only 78/70 bytes less than
v125. The eight calibrated graphics sections retain the same bytes and
addresses. This still uses old v119 PC maps/v113 images for comparisons,
without the complete relocated legacy shader dependencies. The v121/v122
complete/packed graphics component remains separate and cannot be mixed with
these images/maps. Highest load ends remain in boot-reserved addresses;
an allocated-byte sum under 61440 is not a correctly linked complete game.
Full game/graphics/renderer/HUD/crowd/menu/audio/kernel fit is unproved.

Production `PO_NATIVE_VIDEO` remains 0, and the v125 selected backend is
unchanged. No new `.uze` is shipped. Original-ROM perfect Mac mechanics,
physical field469 handoff, complete raster, full preparation deadline and
whole-bout pacing remain unverified. Final distribution still requires a
single padded `PUNCHOUT.UZE` with packrom `dependency=` embedded assets,
no EEPROM and no runtime SD sidecars.

Run `PYTHONDONTWRITEBYTECODE=1 python3 tools/audit_native_streaming_foreground_v126.py`
to verify the existing source/artifact bindings and checkpoint reports in
`build/native-streaming-verification-v126.json`. This audit does not rerun
the CPU tests. The next performance step is an assembly implementation of
the streaming coordinator and key handoff, checked against this retained C
reference and the independent original foreground/row/command oracles.
Complete graphics and application footprint reduction remains separately
necessary; a faster coordinator alone cannot establish the full goal.
