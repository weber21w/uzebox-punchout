# Resident opponent frame scripts, v134

The actual packed gameplay core now reads opponent frame scripts through the
existing native SPI page map instead of keeping six duplicate arrays in
program flash. Those arrays contain12,767 original-ROM bytes. All their bytes
already exist in each relevant128KiB per-fight image; no data is added or moved.
The source inventory checks94,215 bytes across42 existing images: the v75
core fixtures, v113 immutable producer images, and v122 packed graphics images.
Every source array also matches its corresponding original-ROM bank exactly.

`tools/build_native_resident_frame_core_v134.py` derives the original v86
packed ASM-Mac core build. It replaces the six generated arrays with their
original ROM virtual addresses and pairs their stream factories with a
`PO_TableByte` read in the generated frame-command VM. The existing stream
nonnull/length guards and all command execution code remain. The shared reader
retains its original page translation and16-byte cache. Generic C sources and
public flash-stream VM builds remain unchanged. This private compilation is
for streams made by the six resident ROM bank factories; it is not a generic
replacement for arbitrary public flash-stream inputs.

Actual core scheduling, input, opponent/contact/reward/clock/crowd logic and
compatibility mirrors remain compiled. Mac input and sequence stay assembly.
The frame-command VM and other remaining game logic still use C. Core RAM
stays1172 bytes, including816 packed game bytes. Static data+BSS stays37 bytes.
This work does not link a native video frontend, raster/kernel, full graphics,
HUD/crowd/audio/menu implementation or a shipping cartridge.

| Core-only flash measurement | GCC7 | GCC16 |
| --- | ---: | ---: |
| v86 ASM-Mac core | 43,034 | 43,288 |
| Resident-script core | 30,136 | 30,650 |
| Saved bytes | 12,898 | 12,638 |

The savings differ from the array size because the changed call graph also
changes compiler output and linker relaxation. There are no additional SRAM
or SPI allocations, altered assets, EEPROM or runtime sidecars. A30KiB core
does not establish complete application fit: complete fight graphics alone
still occupy50,328 bytes, and the renderer, frontend and physical kernel must
also be integrated and reduced.

Initial actual-AVR smoke tests pass128 executed-original-ROM updates with
each compiler, covering Joe, Kaiser, Sandman and Tyson. They compare all816
physical game bytes,21 existing scalar/display mirrors, and the complete
44-byte frame-command VM state. Its two-byte stream pointer is normalized
from the flash array address to the original ROM address; both pointer forms
must independently match the current bank and source address. All other VM
bytes compare directly. The CPU executes the real kernel SPI routines, with
no call hooks, invincibility or mid-bout state resynchronization.

The full roster, staggered-direction and recovery suites now pass8,896
executed-ROM update comparisons per compiler:14x160 fresh defense,14x256
staggered directions and6x512 recovery updates for Joe/Kaiser in fresh,
controlled exhausted and one-heart states. Both compilers reproduce identical
case results. Joe's one-heart exhaustion/recovery/visible-neutral updates stay
13/90/98; Kaiser's stay13/278/298. No recovery timing is inferred from pixels.

Across those8,896 updates, core clocks rise from67,458,530 to71,394,564 with
GCC7 (+5.83%) and66,916,788 to70,771,835 with GCC16 (+5.76%). Peak core stack
stays123/132 bytes. The smaller128-update smoke sample's3.5% increase was a
narrower result. The new pressure seed0x46913401 also passes14x256 fresh
updates with both compilers, including the full VM/pointer comparisons.

The final total is12,480 matching ROM updates per compiler,24,960 combined.
All four suites' case results agree across compilers. Across this larger
corpus, old/new core clocks are93,254,767/99,191,858 with GCC7 (+6.37%) and
92,485,938/98,304,491 with GCC16 (+6.29%). Stack remains123/132 bytes. The
saving is a space tradeoff that must be included in the final combined-field
budget. The source-bound audit records the full source and test graph in
`build/native-resident-frame-verification-v134.json`, through
`tools/audit_native_resident_frame_core_v134.py`. All historical v86 runtime,
executable and test bindings are revalidated. One explanatory document,
`docs/native_actor_admission.md`, was revised after v86; its historical hash
is explicitly recorded as superseded by the current version bound in v133.
No historical executable or runtime-source hash is exempted. No whole-field
deadline, full movement/state coverage or whole-bout pacing is established.

ROM comparison uses the established one-time entrance/scenario initializer
and executed original-ROM fight updates, with the established field groups,
heart/request normalizations and sprite-zero busy-wait omission. It does not
claim a fresh physical entrance, every original RAM byte or actual raster
execution. The v113 images are used for the new logic runs; v122 images are
checked for script residency, without a new combined graphics/core raster run.

The original graphics data and single padded `dist/128k/PUNCHOUT.UZE` remain
unchanged. Release SHA256:
`d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea`.
Production `PO_NATIVE_VIDEO` remains0. Perfect1:1 Mac mechanics in the complete
128KiB game, field469 handoff, whole-bout pacing, physical ISR/SPI ownership,
and complete flash/SRAM/stack/deadline fit remain unproved. The full goal stays
active and incomplete. Final distribution remains one padded `PUNCHOUT.UZE`
with packrom `dependency=` embedded assets and no EEPROM or runtime sidecars.
