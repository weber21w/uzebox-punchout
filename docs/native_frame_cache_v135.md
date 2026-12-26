# Owned frame-script cache and assembly reader, v135

The resident-script core now keeps its opponent frame-script block separate
from the Mac/table reader's shared cache. The hot lookup is assembly. This
recovers most of v134's CPU cost while retaining its removal of duplicate ROM
script arrays from flash. Generic C sources and the production cartridge stay
unchanged; this is a verified component checkpoint.

The private configuration requires `PO_ATLAS_RENDERER=1` and
`PO_DIAGNOSTICS=0`. In that configuration, frame VM capture bytes 20..43 have
no compiled consumers. Bytes 20..39 hold a ready tag, the complete owner byte,
the full aligned virtual address, and 16 immutable original-ROM bytes.
Bytes 0..19 remain active VM state, and 40..43 remain untouched. The original
Clear/Reset still clears all 44 bytes. No additional static SRAM, caller RAM
or SPI allocation is needed; the gameplay core stays 1,172 bytes and its
static data+BSS stays 37 bytes.

The ownership test separately compiles the exact ABI constants, accepts only
the required configuration, and rejects four unsupported configurations.
Preprocessed frame capture is empty and contains no capture-field accesses.
Core debug capture also has no frame-capture accesses; its unrelated belly
timer assignment remains intact. All six stream factories remain paired with
the private reader. This does not replace the generic public flash-stream VM.

The reader checks null/length conditions before reading. It uses exact block
and owner comparisons, with no hash-only or pose shortcut. Misses invalidate
the tag, read the original page map and 16-byte ROM block through the existing
epoch-retrying SPI reader, verify the owner, and publish ready last. They do
not alter the shared Mac cache or its page translation state. The cache's
exclusive VM storage and immutable ROM content allow valid bytes to survive
frame epoch changes. Owner changes cause a miss; changes during fill reject
the result without publishing the cache. This is CPU/SPI modeling, not physical
ISR preemption or proof of whole-frame atomicity after arbitrary owner changes.

Direct tests pass 33,665 cases per compiler: every one of the 31,405 resident
script bytes across all 14 images, 1,966 interleaved Mac cache hits, stream and
domain guards, image/owner changes, all 256 owner-byte values, epoch changes
including wrap, and owner rejection with fresh recovery. Actual linked
reference/ASM readers and kernel SPI execute. Returns match the reference and
original ROM; ready stays zero throughout every physical transfer. Live VM
bytes, shared Mac cache, ABI, zero register, stack and memory guards pass.
There are no SPI writes or source-image changes. Direct reader stack peaks at
26/GCC7 and 22/GCC16 bytes. The shared semantic digest is
`95a1d354f390f8a6018c193841119ec665675f80e9038848ae2cc4c48142f919`.

The complete gameplay suites pass 12,480 executed-original-ROM update
comparisons per compiler, 24,960 combined. Inputs and outcomes match v134:
all 14 opponents in defense and staggered-diagonal streams, Joe/Kaiser fresh,
exhausted and one-heart recovery, and pressure seed `0x46913401` across all 14.
Both compilers produce identical case results. All 816 packed game bytes and
21 scalar/display mirrors compare. Active VM bytes and the normalized script
pointer compare directly; only cache bytes 20..39 are excluded from the old
representation, and their complete owner/address/payload is independently
checked against the original ROM after every update. Four unused capture
bytes still compare unchanged. No invincibility, call hooks or mid-bout state
resynchronization is supplied.

| Measurement | GCC7 | GCC16 |
| --- | ---: | ---: |
| Core flash | 30,610 bytes | 30,888 bytes |
| Saved vs flash-script core | 12,424 bytes | 12,400 bytes |
| Flash cost vs v134 | 474 bytes | 238 bytes |
| v134 core cycles over 12,480 updates | 99,191,858 | 98,304,491 |
| New core cycles | 94,955,779 | 94,043,638 |
| Cycles saved vs v134 | 4,236,079 | 4,260,853 |
| CPU reduction vs v134 | 4.27% | 4.33% |
| Remaining CPU cost vs flash scripts | 1.82% | 1.68% |
| Full observed core peak stack | 123 bytes | 132 bytes |

An initial candidate unnecessarily rejected owner values above 13. Before
freezing this checkpoint, that restriction was removed to retain the original
reader's full byte namespace. The first full gameplay runs were deliberately
cancelled for that source revision, not because of observation timeouts. Final
builds, direct tests and all gameplay suites were rerun against the revised
code. An early include-path conflict was fixed before runtime testing. The
ownership test's parser was corrected to ignore preprocessor line markers and
retain the unrelated belly timer statement; neither correction changed the
runtime source.

The source-bound audit is `tools/audit_native_frame_cache_v135.py`, writing
`build/native-frame-cache-verification-v135.json` and retaining the v134
checkpoint. These are core-only CPU/SPI results using existing v113 images
and the established original-ROM reference with cached entrance/scenario
initialization and its prior field normalizations. No new physical entrance,
actual raster, native frontend, field-469 handoff or whole-bout pacing is
proved. The renderer still exceeds its optimistic preparation window, and
complete code/graphics/HUD/crowd/menu/audio/kernel flash, SRAM, nested-stack
and deadline integration remain unfinished. Remaining critical C code also
needs work. A smaller core is not proof of complete application fit.

`PO_NATIVE_VIDEO` remains 0. No new game release is produced. The unchanged
`dist/128k/PUNCHOUT.UZE` SHA256 is
`d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea`.
The full goal remains active and incomplete. Final distribution still requires
one padded `PUNCHOUT.UZE` with packrom `dependency=` embedded assets and no
EEPROM or runtime SD sidecars.
