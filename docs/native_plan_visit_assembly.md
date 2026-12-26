# Assembly row-staging callback (v91)

`NativeFightPlanVisit.s` implements the complete private foreground/staging
callback previously compiled from C in v90. This includes direct three-byte
foreground reads, bounded prefetch at the command-batch tail, semantic-row
validation, nine-byte output packing, flush bounds and SPI window/error
handling. It retains the same public preparation API and 13-byte plan state.
There is no new static buffer, SPI allocation or asset change.

`generate_native_plan_assembly.py` derives `NativeFightPlanAssembly.c` from the
unchanged v90 source by replacing only the private callback with the assembly
entry. The original C callback remains executable in the bound v90 reference
ELF. `NativeFightPlanVisitABI.c` checks every accessed structure offset and
size at compile time. All call-saved registers and the ABI zero register are
preserved. The callback uses eight saved registers and three direct-read
stack bytes. Preparation/Stage/Consume and other metadata paths still have C;
the all-performance-critical-assembly requirement remains incomplete.

Admission checks before and after each transfer preserve v90 behavior. An
epoch/window failure takes precedence over a provider error. A failed callback
invalidates private staging and cannot publish a field. Physical exclusive
SPI ownership, sufficient time and IRQ-safe state remain caller requirements;
these checks do not establish an admission schedule or deadline.

## Differential verification

Both GCC 7.3 and GCC 16.1 pass 11,862 direct callback comparisons against
executed v90 C, including 3,130 rejections:

- All 25 capacities, all 144 rows and both phases: 7,200 cases.
- Row-ID, drawing-PC, canvas-X, count, phase, sticky-error, epoch and Y edges:
  141 cases, including nonzero phases other than one.
- Epoch/close faults at three SPI transfer positions: 300 cases.
- Read-range and write-range failures: 125 cases.
- 4,096 deterministic mutations, seed `0x4699101`.

Each comparison covers return value, complete private plan/row/batch RAM,
the entire SPI image, payload read/write order, transfer count and whether the
fault fired. Descriptor/capacity immutability, input and output canaries,
allowed RAM accesses, call-saved registers, zero register, restored stack and
completed SPI transactions are checked. Mutation inputs keep batch writes
inside the allocated buffer; arbitrary corruption of unchecked internal
pointers is not a supported callback API.

The result digest is identical across compilers:
`506589d270e2822e3f41478e3a75f87e532f9d1abd69627d47462e5ef55cdcd3`.
Measured callback-plus-provider stack peaks are 29 versus 45 bytes on GCC 7.3,
and 23 versus 34 on GCC 16.1. These are callback measurements, not complete
application stack bounds.

The complete native foreground-to-command pipeline is also rerun on each
compiler: all 14 match configurations in both colors cold/warm (56 fields),
four referee display/color pairs cold/warm (eight fields), Sandman bus and
segmented-packet fault replays (four fields), and all 25 capacities cold/warm
(50 fields). There are 354 full-preparation failure checks per compiler.
Foreground bytes, 144 compact row plans, the entire final command/cache SPI
image, and field metadata match the references. Main-suite outputs and all
capacity transfer traces match v90. No foreground table is supplied by the
host. The previous packet-guard proof remains source-bound and current.

## Performance and integration limits

| Sandman, capacity 90, clocks | GCC 7.3 cold | GCC 7.3 warm | GCC 16.1 cold | GCC 16.1 warm |
| --- | ---: | ---: | ---: | ---: |
| v90 total preparation | 1,357,219 | 709,969 | 1,309,846 | 698,755 |
| v91 total preparation | 1,340,726 | 692,191 | 1,297,521 | 684,942 |
| Clocks saved | 16,493 | 17,778 | 12,325 | 13,813 |

The warm component improvement is 2.50%/1.98%. Assembly callback self time is
56,968 clocks per field on both compilers, compared with 66,912/63,928 for
the former C callback; separate C callback-helper overhead also disappears.
Complete profiles sum exactly to root clocks. Unchanged source code elsewhere
can have different generated timing when LTO changes its layout.

SPI traffic is unchanged: Sandman cold 17,210 byte transfers, warm 7,482;
their 16-clock serial floors are 275,360/119,712. Warm actual preparation
still greatly exceeds the optimistic 124,440-clock window. No full-game speed,
physical field-469 handoff or whole-bout pacing claim follows from this gain.
Further repeated-work/traffic reduction and assembly conversion remain needed.

At capacity 90, the two-pass row-plan lifecycle alone writes and rereads
1,296 bytes, using 21 stage-write and 144 consume-read transactions. That
accounts for 3,252 byte transfers, or a 52,032-clock serial floor. Removing
that lifecycle could materially reduce traffic, but requires proving a new
workspace/cache lifetime or an exact reuse scheme; it is not implemented by
this callback conversion. Even that hypothetical traffic reduction would not
prove the complete CPU deadline.

Loaded component sections are 63,976/63,546 bytes; binary extents are
65,528/65,128, with two initialized data bytes and 35 BSS bytes. Native fonts,
maps and bridges remain byte-identical at their calibrated addresses. These
64-KiB component links omit the complete game core, original font, actual
frontend/audio/full ISR, deployment/boot constraints and concurrent stack.
They do not prove final target fit. Production still selects `PO_NATIVE_VIDEO=0`.

All 14 resident images remain 131,072 bytes, minimum 20,791 free and Sandman
30,758 free. The source-bound original-ROM Mac movement proof remains current;
this checkpoint adds callback fuzzing, not new ROM gameplay or raster pixels.
Full Working/Present/full ISR/SPI admission, complete target fit, original
rendered graphics/live HUD/crowd, physical field 469, complete game-state
coverage and normal/SLOW whole bouts remain to be verified.

Goal ACTIVE / INCOMPLETE. Release `dist/128k/PUNCHOUT.UZE` is unchanged, SHA256
`d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea`.
Final distribution remains one padded `.uze` with packrom `dependency=`
assets, no EEPROM and no runtime SD sidecars.
