# Assembly streaming coordination, v127

This checkpoint implements the v126 streaming row coordinator and full-key
handoff in assembly. The original C reference and all v126 proofs remain
unchanged. This is progress toward the active goal, not a new game release.
The backend is not selected as a universal replacement for v125 because its
cold preparations still regress against v125.

`src/NativeStreamingCoordinator.s` implements both functions with the same
private arena ABI214. Cached rows save six registers; only event-group misses
save the extra call-live anchors. The event search advances a bitmap pointer
and shifting bit instead of repeating the indexed test for every candidate.
Group misses execute the original checked full OAM selector, exact compact
normalization and foreground vector lookup. Epoch, owner, open-window,
vector-fine, source placement and error behavior match the retained C.
The full-key handoff retains the complete ordered priority key and applies
the original row body's viewport header. Its short copy loop accepts every
bounded length2..307, not only well-formed2+5N keys, matching the C behavior.
Admission still runs before and after private result writes.

The initializer's validation remains C. No new static SRAM, caller allocation,
SPI allocation, image format or runtime file is introduced. The foreground
arena still allocates432 bytes and uses349. Glyph loading owns work0..33;
the existing row body installs the arena pointer at work18..19 only after
classification. Compact and priority-aware keys remain distinct. The
initialization-only `foreground_clocks` value must not be interpreted as the
whole foreground cost: row callbacks now contain lookup work.

The direct differential executes linked C and assembly for1,722 cases per
compiler. It compares return values, complete owned arena/index/frame/work/
output state, source/OAM/job preservation, helper-call order and key bytes,
saved-register ABI, zero register and hardware-stack semantics. The mapper,
full selector and normalizer execute their actual AVR instructions.
Foreground-vector resolution is a deterministic logged mock in this unit;
kernel SPI and original foreground results are checked separately below.

| Direct unit cases | Count |
| --- | ---: |
| Dense61-sprite rows, all attributes and both heights | 512 |
| Every bodyY, both heights | 288 |
| Cached rows at every bodyY, both heights | 288 |
| Empty groups, including long intervals | 8 |
| Deterministic OAM fuzz | 256 |
| Row argument/cache/source/error/interruption guards | 28 |
| Nonempty group with an invalid long interval | 1 |
| Every bounded full-key length2..307 | 306 |
| Full-key argument/cache/namespace guards | 23 |
| Epoch/close/owner interruption at four copy positions | 12 |

Both compilers produce the same semantic digest:
`67c78494d772e3ea2fb09d7ca3bb58ac0fd05ab2779ccc3b74aaaddb6a66b5e2`.
Cached-row execution is224 clocks versus409..444G7 /406..441G16 in the C
unit. Every measured unit category is faster than C. The handoff saves157G7
/155G16 clocks for every bounded length. Unit row stack peaks at28 bytes
versus27G7/25G16 for the C entry; handoff stack falls15->12. This is not a
claim that every stack path improves. Full-producer maximum remains409/452.

The unchanged v126 streaming verifier observes actual foreground ID/X before
composition mutates each row, and compares every successful preparation with
the original host-C foreground oracle. It also retains original semantic
rows, exact commands, temporal patch addresses, input/source/front preservation
and ready-last publication checks. Scope remains five G7 /20G16 base fields,
profiles0/11/13,tired0, G7buffer0/erase0, G16bothbuffers/botherase. These execute
42/168 canonical preparations plus9/36 prior sparse recoveries. All previous
fault counters are retained. Nine additional epoch/close/owner fault cases
per compiler cover landed group-ready state, non-header full-key copy and
successful row-result return, each with fresh cold recovery and independent
foreground results. No oracle rows are supplied to AVR execution.

These tests execute linked AVR and real kernel SPI routines in the repository
CPU/SPI model. They do not run a physical Uzebox or preempt with a real video
ISR. Existing original-ROM display captures are reused; no new original-ROM
mechanics execution occurs.

Relative to the slower v126 C prototype, measured changed preparations save
4263..28879G7 /3869..26729G16 cycles; identical-input hits are unchanged.
The comparison with v125 is mixed: G7 ranges from10817 extra to3430 saved,
G16 from12706 extra to3376 saved. All covered cold cases remain slower.
Sandman32 updates do improve over v125 by658..793G7 /604..739G16 cycles,
reaching165201..179245G7 /164723..178783G16. The best is still40284 cycles
over the optimistic124439-cycle component window. Cold/referee paths remain
much slower. This does not prove full-speed gameplay or whole-bout pacing.

Component flash is61986G7 /61414G16:10/14 bytes more than v125, and88/84 more
than the v126 C prototype. Static SRAM remains58. Graphics bytes and addresses
in all eight calibrated sections remain exact; SPI command/transfer counts
and original-C results match the covered references. This producer still uses
old v119 PC maps/v113 images and lacks complete relocated legacy shaders.
The complete/packed v121/v122 graphics component remains separate and must
not be mixed with these maps/images. Matching command hashes do not prove
the missing complete raster.

The G16 allocated-byte sum is26 below61440, but its highest load end still
lies at64688 in boot-reserved addresses (G7:64858). Complete game/graphics/
renderer/HUD/crowd/menu/audio/kernel fit is unproved. Do not substitute a
component sum for a correctly linked entire application. Production
`PO_NATIVE_VIDEO` stays0; current physical field469 handoff, perfect1:1 Mac
mechanics, full raster, full deadline and whole-bout pacing remain unverified.
The goal remains active and incomplete. The padded release is unchanged:
`d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea`.

Builder/source selection: `tools/build_native_streaming_asm_v127.py` and
`tools/generate_native_streaming_asm_v127.py`. Direct unit:
`tools/test_native_streaming_asm_v127.py`. Producer/fault tests use the frozen
v126 drivers. The audit `tools/audit_native_streaming_asm_v127.py` binds these
results, source files, prior checkpoints and unchanged release in
`build/native-streaming-asm-verification-v127.json`; it validates existing
results rather than rerunning CPU tests.

Next work must reduce per-row coordination and repeated data movement with
explicit caller/lifetime contracts, and resolve whole-application graphics
and memory fit. Simply removing guards from the checked API or selecting
the new backend because some updates improve would not establish the goal.
Final distribution remains one padded `PUNCHOUT.UZE` using packrom
`dependency=` embedded assets, no EEPROM and no runtime SD sidecars.
