# Immutable fight-field traversal (v87)

`NativeFightTraversal.c` visits Y80..223 in order using the existing exact row
coordinator. The first row performs the complete checked entry. Later rows use
an internal assembly continuation that shares the same body, stack frame,
mapper, actor selection, decoding, conversion, admission and commit code.
Only invariant entry checks are omitted on those later rows. The source is
copied once, so its address, OAM pointer, geometry and scalar inputs stay fixed;
the local output, reader and workspace addresses also remain fixed.

`generate_native_traversal_rows.py --check` checks the generated variant against
the v82 field coordinator. The public checked row API retains its original
validation and alias behavior. The hidden continuation is absent from the
public header and is called only after the checked first row in `Visit`.
The visitor contract requires immutable OAM/shadow/image/reader configuration
and exclusive SPI preparation. Callbacks cannot reuse row scratch or publish.
The traversal checks its original epoch and open window before and after each
callback, around composition, and after the last callback. A failure returns
zero and forbids publication; earlier private staging may remain partial.
This contract is not physical interrupt exclusion or a field deadline proof.

The assembly coordinator is shared, not duplicated. The field loop and its
ownership checks are currently C. The reference visitor is compiled from the
same C source with every row routed through the checked entry. There is no
movement, graphics-data, clock, sound, input-grace or game-state change.

## Exact compact staging experiment

The test callback reads each real three-byte foreground-table entry over kernel
SPI, then consumes the resulting semantic row through actual SPI writes. The
foreground table itself is prepared by the established host scalar oracle as
a controlled fixture; native foreground Fill is not executed or timed here.
The staging callback is test harness code, not a finished production frontend.

The exact row fits nine bytes: source ID16, actor A16, actor B16, X, AX, BX.
The converter already constrains source IDs below32768, so the two omitted
bytes of the original eleven-byte row are zero. All144 rows occupy1296 bytes
at offset224 in the existing1520-byte inactive command buffer. No new SPI
region, source cache, static SRAM, asset file or drawing format is allocated.
Stack requirements are measured separately below.

There is a useful layout for the future command consumer: read nine bytes for
row i at224+9i before Push. Push emits only command i-1, so its latest possible
write ends at10i. This is below the next unread row at224+9(i+1) for all144
rows. The terminal commands and seed are emitted only after all rows are read.
The verifier checks this address arithmetic. An executed compact-row command
consumer and full source-cache/command publication remain to be implemented;
the arithmetic alone does not prove that integration.

## Verification

Both GCC7.3 and GCC16.1 pass:

- The original2022 checked-row cases, including six clipped-referee fixtures,
  ten transfer/adapter interruption cases, thirteen invalid inputs and six
  invalid mapper-cache cases. Semantic bytes, ABI, OAM, SPI data and guards
  remain exact. The checked entry adds six dispatch clocks per selected row;
  it is a validation/reference entry, not the traversal's repeated hot path.
- The original1603 C-versus-assembly row fuzz cases:1182 accepted,421 rejected,
  1320 warm calls and122 alias/boundary cases. No cases or failure-output
  checks were removed.
- Twenty-eight full-field cases: all14 opponents, normal/tired colors,
  4032 rows per path. Each runs the fully checked visitor and the continuation
  visitor, comparing all staged bytes against the original host producer.
  OAM, source and all SPI bytes outside private staging remain unchanged.
- Six full-field referee clip fixtures,864 rows per path. These fixtures map
  to two distinct captured displays, each tested in both colors; two pairs
  repeat because multiple clip categories occur in the same display. Together
  with the roster suite there are34 executions and32 distinct display/color
  pairs per path per compiler, not34 distinct displays.
- Twenty-four callback aborts per full-field suite: epoch, close and explicit
  callback failure at both phases of Y80/81/151/223. No later row is consumed;
  earlier staging is private. There are48 callback aborts per compiler across
  the roster and referee suites.
- Sandman continuation faults at394 captured-success coordinator instruction
  boundaries, epoch and close at each:788 atomic row-output rejections.
  Referee fields cover393 such boundaries and786 rejections. These are
  captured-success coordinator paths, not every branch, helper or nested ISR.

The initial referee harness reused output filenames for different snapshots;
the binding check rejected the collision. Filenames now include a case index.
Its instruction recorder also needed to clear the previous continuation
snapshot when a new checked first row began. Replay confirmed the failed probe
was in checked-only validation, unreachable from that stale continuation
snapshot. Both harness issues were corrected before the final passing reports;
no graphics or gameplay rule was changed to make the tests pass.

## Timing and resource limits

| Measurement, clocks | GCC7.3 checked | GCC7.3 continuation | GCC16.1 checked | GCC16.1 continuation |
| --- | ---: | ---: | ---: | ---: |
| Sandman Visit, including actual foreground reads and staging writes | 445476 | 420325 | 448066 | 420756 |
| Sandman Begin plus Visit | 485817 | 460666 | 488407 | 461097 |
| All28 roster Visit calls | 12230500 | 11529704 | 12303032 | 11541784 |
| Slowest selected cold referee Visit | 1208956 | 1183805 | 1305786 | 1278476 |

Sandman saves25151/27310 Visit clocks (5.65%/6.10%). The same staged workload
across28 roster fields improves5.73%/6.19%. Both visitors read1394 payload bytes
and write1296 for Sandman; Begin is separately included in the second row.
The staging-inclusive totals are not comparable as a speedup over the older
v82 setup-plus-rows-only371418/373287 measurement, which omitted this staging
work. All remain well above the optimistic124440-clock allowance, before
foreground-table construction, source resolution, command generation, gameplay
and IRQ work. The cold referee case reads6342 payload bytes and writes1296;
its Begin adds38063 clocks. This is a larger uncovered timing gap, not full speed.

Selected traversal stack is186/189 bytes; broader referee traversal is259/280.
Strict public-entry row fuzz still peaks at214/231. Component ELFs retain two
initialized-data bytes and35 BSS bytes; no EEPROM code or data is linked.
The linker still defines its generic EEPROM region-length/end markers.
The visitor/reference/test image has43916/44994 loaded section bytes and extent
60942, including the existing solo/edge/referee fonts and maps. It excludes
the complete game core, original font, frontend/audio/fullISR and concurrent
stack requirements. These are not final-target flash or SRAM fit results.

## Remaining goal and release

Production remains `PO_NATIVE_VIDEO=0`. The actual native Working/Present path,
foreground construction, compact-row Get/Push consumer, source cache and final
command publication must be joined with real admission and verified output.
Further exact reuse/batching is needed, particularly for cold referee work;
all performance-critical paths are not assembly yet. Physical field469,
live HUD/crowd pixels, full game-state coverage and normal/SLOW whole-bout pacing
remain open. The v86 executed-ROM Mac integration/recovery proof is retained,
but this checkpoint adds no new executed-ROM movement cases or raster pixels.

All14 data images remain131072 bytes, minimum20791 free, Sandman30758.
`dist/128k/PUNCHOUT.UZE` remains unchanged, SHA256
`d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea`.
The release must be one padded `.uze` with packrom `dependency=` embedded
assets, no EEPROM and no runtime sidecars. Goal ACTIVE / INCOMPLETE.
