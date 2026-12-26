# Assembly row coordination checkpoint (v59)

The public per-row command coordinator now runs in AVR assembly for retained,
blank, immutable masked/raw and unresolved sources. The C implementation is
kept as a differential reference. All14 bout images remain131,072 bytes with
at least1,308 free bytes; neither their contents nor production selection was
changed. This is not a playable native release.

## Selected implementation

`NativeDirectCommandPush.s` implements the normal
`PO_NativeDirectCommands_Push` entry point. It validates the complete32-bit
ID before narrowing, source bounds, drawing PCs, phase, row count, admission
and epoch. It pins a retained source through the previously verified assembly
probe, encodes its physical bank/X, emits the skewed command, sets initial
trim onY81, advances actor state and row count, and checks admission again.
Blank sources use the canonical ID from PN52 header+24.

On a miss it calls a metadata-only adapter, then handles the result in
assembly. RAW/MASKED sources use their exact address and trim. Expanded
sources store the temporary ID/X and set the18-byte pending bitmap; Finish
still patches these sources after every future retained source is pinned.
TheY80 seed is a complete source even when a normal body row could be masked.
This path does not repeat the C coordinator or perform a second probe.

`NativeDirectCommandPushABI.c` asserts every assembly offset for the50-byte
builder,11-byte semantic row,20-byte cache and record reader. It also provides
`PlanMiss`, matching the reference's description/classification contract.
Description and classification remain C conversion targets; moving the
coordinator does not satisfy the entire assembly requirement.

The assembly coordinator uses five temporary bytes and six saved registers,
preserves the AVR C ABI and r1, and creates no static SRAM. The caller batch,
cache workspace, command allocations and source slots are unchanged. The
first implementation delegated misses to the full C coordinator; measured
duplicate work was removed before this checkpoint.

Compile only `PunchOutNativeDirectCommands.c` with
`-DPO_NativeDirectCommands_Push=PO_NativeDirectCommands_PushReference`, and
link the two new source files. Other callers retain the ordinary Push name
and bind to assembly. A global define would redirect callers to C and is
incorrect. The scanout test records and executes this build selection.
The reference is explicitly retained in the test ELF; it need not be rooted
in a future production link. No full-target flash saving is claimed here.

## Differential and scanout verification

`test_native_direct_push_video.py` passes with GCC7.3 and16.1, both LTO.
The existing v58 source-bound proofs, including source lookup/emission and
executed-ROM movement tests from earlier checkpoints, remain unchanged.
Each new compiler run includes:

- 3,584 deterministic assembly/C coordinator cases over all14 images:
  1,489 accepted retained/blank cases,647 accepted cold cases,1,448 failures.
  Sources use each bout's real canonical blank ID, reader/layout and packet
  data, randomized physical cache slots and pin bits. Cases cover all batch
  capacities, row/flush/seed seams, normal/wide erase policies, full-width
  bad IDs, drawing limits, phase, sticky errors, cache state, null pointers,
  admission and epoch faults. Complete owned reader/cache/builder/workspace/
  batch bytes and the entire mutated SPI image match the C reference.
- Eight logical interruption cases: one-shot/permanent epoch or window
  changes during metadata reads or command payload writes. Both versions
  fail with identical owned state and SPI bytes, restore stack/ABI and close
  CS. This is IO-event fault modeling, not concurrent ISR/SPI arbitration.
- Five consecutive real hybrid ISR fields. The candidate commands and
  metadata are produced/published by AVR code; the driver supplies semantic
  fixtures and independently builds only the old nine-byte reference.
  Every RGB value/timestamp, sync edge and audio value/timestamp remains
  exact, with352,833 clocks per192-line field. Nonblank font rows,90 masked
  rows, replacement, wide KO, PCM expiry/wrap and workspace reuse are covered.
- Existing atomic publisher rejection/I-flag checks, memory guards, physical
  stack, completed SPI transfers and minimum17-clock read spacing.
- A124,440-clock logical deadline closes admission during collection. Both
  builds refuse publication, after65/70 completed input rows. This verifies
  rejection, not a safe preparation deadline or actual IRQ preemption.

The scanout fixtures use original Sandman base-pose strips and selected native
font entries. Upper/crowd data are synthetic, and the real glyph/OAM/NR52
frontend remains absent. These are not original-ROM whole-game pixel tests
or field469/whole-bout pacing evidence.

## Measured cost

Preparation includes real description, classification, coordination, SPI,
pending patches, cache commit and atomic publication. It excludes the native
glyph/OAM/NR52 frontend, core gameplay update and outer IRQ cost.

| Sandman fixture | GCC7.3 | GCC16.1 |
|---|---:|---:|
| Cold pose0 |683,460|629,145|
| Repeated pose0 |125,932|125,940|
| Pose26,25 new IDs |389,112|365,003|
| Same wide KO pose26, PCM |247,253|235,054|
| Same wide KO pose26 |247,252|235,055|

The v58 repeated-pose measurements were152,142/134,262: this step saves
26,210/8,322 clocks, about17%/6%. Both repeated-pose results still exceed the
optimistic124,440-clock allowance by about1,500 clocks before any excluded
work. Cold and changed fields remain far over budget. Full-speed playability
cannot be inferred from these improvements.

The isolated preparation/reference test text is10,818/9,688 bytes, with zero
data/BSS and maximum observed component stack172/161 bytes. The reference
and candidate share an isolated ELF at0x8000 above the existing ISR; this is
not a final game flash/SRAM layout.

Per-function profiles still identify record description/classification,
cold fills, tag reconstruction and repeated masked-source metadata as the
remaining critical work. An allocation audit found that every current TR47
packet occupies exactly one physical segment,18–44 KiB per bout. That offers
an assembly record-reader optimization without dropping any game content;
NR52 glyph metadata may still have several segments and must not be confused
with the single-segment TR47 packets.

## Remaining objective

Continue moving measured critical paths to assembly, retaining C references.
Close the complete preparation deadline using exact incremental work and
prewarming derived from executed original handoff inputs. Integrate the real
native graphics frontend and font relocation, prove current flash/SRAM/stack
and interrupt/SPI ownership, then verify original-ROM movement through live
field469 and whole normal/SLOW bouts including round returns.

The full-game assembly option remains authorized if performance requires it.
No new UZE is produced here. The final deliverable remains one padded
`PUNCHOUT.UZE` using packrom `dependency=` with embedded assets, no EEPROM
and no runtime sidecars. Run `python3 tools/verify_native_v59.py` to audit.
