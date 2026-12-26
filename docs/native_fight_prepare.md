# Native foreground through complete command preparation (v89)

`NativeFightPrepare.c/.h` joins native FG64/FC67 foreground Fill/Ready, mapper
Begin, immutable row traversal, compact staging, source-cache Begin and command
Push/Finish. Its21-byte caller-owned job references the existing states and
448-byte workspace. Foreground construction, row planning and the source hash
reuse that workspace in order. No static buffer, SPI allocation, asset payload,
game update, input handling or field clock is added.

The runner invalidates old private plan/command readiness once the job is
validated and admitted. Final failure leaves the caller's field metadata
unchanged. It never calls Publish. Immutable state, exclusive inactive-buffer
ownership, a sufficient preparation window and surviving IRQ state are caller
requirements; the runner does not establish physical admission or deadlines.

The foreground table now comes from actual AVR execution, rather than the host
table injection used by v88. Tests compare all432 foreground bytes against the
resident FG64 host reference, itself cross-checked against the legacy scalar
plus stable-color/collection mappings. They also compare all144 compact row
plans and the entire final SPI command/source-cache image against the direct C
Push/Finish reference. That reference executes from its separate bound v88 ELF;
its data/global initialization is restored for the same resident image. No
candidate drawing code or data is patched by the reference.

## Resident packet compatibility fix

The first combined roster run correctly failed on opponent index2. The older
foreground staging validator assumed one contiguous PT52 source packet. Some
current v75 layouts instead have two physical segments with21-byte logical
overlap. The old foreground cache guard rejected those valid resident images
before any foreground write.

`generate_native_resident_foreground.py` derives a resident producer and cache
variant from the old implementations, changing only packet validation. The
new `NativeForegroundPacketGuard.inc` validates1..5 segments, logical coverage,
21-byte joins, physical/bank bounds, and disjointness of every physical segment
from the writable pose table or FC67 snapshot tail. The cache checks the tail
against each segment separately. It no longer treats the logical packet size
as one physically contiguous span. Record content and glyph/priority/graphics
selection are unchanged. The old source files and their earlier proofs remain
bound; generated source derivation is checked explicitly.

Both compilers execute6504 direct guard cases against an independent Python
header/range/overlap oracle:2420 accepted,4084 rejected. Cases include all14
resident packet layouts and their table/tail targets, all five segment counts,
every header-byte value, each segment's overlap edges, bank boundaries and4096
seeded mutations (seed0x4698901). ABI, input guards, sticky-error behavior and
stack pass. Result SHA256 matches across compilers:
`b12081b933afc5f80c81bd7d8936e47da598119c1e98e9a6005811dbcda899cd`.
This tests the private placement guard, not arbitrary TR47 record decoding;
the existing record initializer separately validates the resident packet.

## Native pipeline verification

Both GCC7.3 and GCC16.1 pass:

- 56 full preparations:14 opponents, normal/tired colors, cold and same-epoch
  warm;8064 row plans per compiler.
- 8 referee preparations:four distinct display/color pairs, cold/warm;
  1152 row plans per compiler.
- A separate Sandman bus/profile replay and an opponent-index2 guard replay,
  two preparations each. These repeat inputs, not new game-state coverage.
- 12 epoch/close faults per suite, at foreground reads/writes, staging
  reads/writes and consume reads/writes. The guard replay adds second-segment
  collisions with the pose table and snapshot tail, plus four invalid job
  cases. They reject before unsafe foreground writes and preserve field output.

Every cold foreground pass performs683 payload writes:432 table bytes,249
snapshot bytes and two valid-marker writes. Every same-input warm pass writes
zero foreground bytes even though the previous command pass replaced the
workspace with its real source-cache hash. This verifies the existing exact
input cache in the joined lifecycle, with no forced epoch or RAM repair.

Final command/source-cache SPI bytes match the direct C reference, both command
buffers and narrow/wide policies. Original source/OAM remain unchanged. These
are preparation tests, not newly drawn raster pixels, whole bouts or newly
executed ROM gameplay. The source-bound v86 ROM Mac mechanics/recovery proof
remains current. Production still selects `PO_NATIVE_VIDEO=0`.

## Complete-pass profile and a hardware constraint

Instruction costs cover the entire runner and sum exactly to its measured
clocks. Kernel SPI and source-write routines lacking ELF sizes are attributed
through their real source bodies up to RET. Phase spans include the small
intervening runner checks; they are not isolated function-only benchmarks.

| Sandman capacity90, clocks | GCC7.3 cold | GCC7.3 warm | GCC16.1 cold | GCC16.1 warm |
| --- | ---: | ---: | ---: | ---: |
| Entry checks |302|305|303|300|
| Foreground through mapper entry |168018|19240|164577|18443|
| Mapper through stage entry |42248|42245|42060|42057|
| Stage through consume entry |469236|469255|449596|449615|
| Consume through final return |703652|205053|663212|197812|
| Total |1383456|736098|1319748|708227|

The slowest selected referee total is1965547/2000465 clocks. Roster stack peaks
at206/211 bytes, referee at283/299. The private guard peaks at32/28.

The actual SPI bus trace is identical across compilers:

| Sandman |Read payload|Write payload|Read commands|Write commands|All byte transfers|16-clock serial floor|
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Cold |6471|6423|919|280|17690|283040|
| Warm |3410|2816|402|32|7962|127392|

Every command adds four opcode/address transfers. The trace checks the complete
transfer count against payload plus headers. Under the actual16-clock SPI model,
even the warm transfer floor127392 exceeds the optimistic124440-clock window,
before gameplay or any other CPU work. Faster instruction selection alone
cannot make this full-rebuild traffic fit that window. The next optimization
must reduce transfers (for example exact reuse, incremental commands or larger
batches), or establish a different full raster/admission schedule. Warm CPU
hotspots also include the shared row coordinator94187/94196 clocks, the C
visitor57930/45146, ordered foreground43078 and mapper Begin40341. Assembly and
less repeated work remain necessary; the hardware bound does not excuse those
costs or allow dropping updates/graphics.

## Code placement, remaining goal and packaging

The combined component uses calibrated native fonts/maps at their original
addresses. Generic preparation code is placed in unused gaps. All original
solo/edge/referee font/map/bridge bytes are unchanged; no C Push reference is
linked into the candidate. Final layouts have63714/63416 loaded section bytes,
extent64868/64468, two initialized-data bytes and35 BSS bytes. Layout-only probe
ELFs created while resolving overlaps are invalid diagnostic artifacts and were
never executed or treated as passing builds.

These component links use a64KiB program model and exclude the complete game
core, original font, actual frontend/audio/fullISR, deployment/boot constraints
and concurrent stack. They prove neither final target flash/SRAM fit nor a
shippable application. The job adds21 caller-owned bytes; the existing plan
adds13, index22 and foreground descriptor6, separately from measured stack.
No EEPROM code or data is linked. Most game/metadata/coordinator paths still
contain C; all-critical-assembly is incomplete.

All14 SPI images remain131072 bytes, minimum20791 free and Sandman30758.
`dist/128k/PUNCHOUT.UZE` remains SHA256
`d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea`.
The final release must remain one padded `.uze` with packrom `dependency=`
embedded assets, no EEPROM and no runtime SD sidecars.

Goal ACTIVE / INCOMPLETE. Next work must reduce actual preparation traffic/work
and join real Working/Present/fullISR/admission with a fitting complete target.
Original rendered output, physical field469, live HUD/crowd, all movement/game
states/content and normal/SLOW whole-bout pacing still require full-scope proof.
