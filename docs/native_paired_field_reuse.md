# Paired renderer and completed-field reuse groundwork (v106)

The previous goal turn made progress with the v105 assembly row memo. This turn
connects the complete renderer to the real paired source ownership/publisher,
fixes segmented packet initialization, and measures a completed-field probe.
The full objective remains ACTIVE / INCOMPLETE. Production PO_NATIVE_VIDEO=0;
no new UZE is released. The renderer component is not the complete application.

The v105 renderer used the standalone 20-byte source cache. The new component
uses the 42-byte paired cache, existing assembly pair Push/owner guard, and
combined command/source publisher. The command state remains 50 bytes and the
row/hash work arenas remain separate 448-byte spans. Checked renderer aliases
now cover the entire pair. The plan initializer checks immutable pair arrays
rather than mistaking the selected back pool for SC57's first pool. The runner
checks the captured source owner as well as epoch/open across its stages.

GCC7/GCC16 valid renderer links allocate 63916/63972 flash bytes. Owner checking,
publication and packet validation use existing code gaps. All eight calibrated
graphics sections match v102 byte-for-byte at the same addresses. Both links
retain the real overlap/range checks. This excludes full core/frontend/boot/
audio/ISR and concurrent application stack; it is not full application fit.

The roster test exposed a real earlier compatibility gap: paired initialization
required one PT52 packet segment, while matches 2, 9 and 12 have two. The original
record reader already supports up to five. generate_native_pair_segments.py
keeps the original source intact and derives initialization that validates every
segment's logical 21-byte-overlap continuity, length/bank/range, physical packet
nonoverlap and nonoverlap with all seven mutable source/command/staging regions.
It also requires agreement with the initialized record reader's size/count.

The real-AVR guard tests pass 968 cases per compiler, both owners/all 14 images:
28 valid, 84 directory corruptions, 714 mutable aliases (seven regions per
segment including single-byte overlaps), 34 each bad begin, zero size, bank
crossing and logical overrun, and six physical packet overlaps. Failed Init
leaves all 42 output bytes unchanged, record inputs and work unchanged, and
performs no SPI writes. Complete state/read traces equal an independent all-C
pair implementation. Digest:
9ad33873ceedf56898af6ed05711929930b46446e94b3c6d441848a84660ec9c.

The final full renderer passes 112 roster preparations and 16 selected referee
preparations per compiler: 18432 semantic rows. Each input is rendered twice
into each source/command buffer, with actual publication between fields. It
rejects the displayed buffer before SPI, preserves old-front pixels/tags/dirty/
commands and published metadata during preparation, then executes the combined
publisher and checks owner/pointer/trim/gap, closed admission, phase and IRQ-I
preservation. Both suites include 21 epoch/close/owner transfer faults. Maximum
stack: roster 239/240, selected referee 274/289. Full commands/cache SPI equal
independent C Push, emit, probe and fill. Expected rows still come from the
source-bound captured-ROM oracle. No fresh original ROM or complete live ISR
execution is claimed here. The initial pre-segment-fix focused reports are
historical and are not current aggregate evidence.

Sandman color0 preparation clocks in final roster order are
1169344,1020276,443890,443893 / 1135141,988063,440956,440944. The second field
fills the other source pool; the last two retain their respective pools. Pair
ownership itself is not a speed win. The field preparation deadline is still
missed, and physical field469/whole-bout pacing remain unproved.

The new CF01 transaction specification reserves a separate completed-field
snapshot for each buffer. Allocation is 24-byte directory + 1664-byte arena,
using 832-byte slots. All 14 images remain exactly 131072 bytes; all original
regions/addresses and other bytes remain exact. Minimum free space is 19103
bytes, Sandman 29070. Each slot has 32 settings/namespace/source addresses,
256 OAM bytes, 211 mutable shadow bytes, checksums, the four-byte descriptor,
and a 288-byte source-tag lease snapshot. Ready is cleared before any new
command writer may run. Commit occurs only after real Finish/source Ready.

Probe matches exact inputs, checks a clean source cohort and exact tags, checks
metadata and only then exposes a descriptor. Epoch/open AND source owner are
checked around each transfer. Init is mandatory for image/font/reader/command
writer lifetime changes. All command writers must Prepare or invalidate first;
source mutation follows paired dirty/tag ownership. This private writer/lifetime
contract is necessary: the prototype does not checksum arbitrary external
command/pixel writes behind a valid ready flag. Source ownership/frontend
integration still must establish that contract for the complete application.

The host protocol model passes both buffers/all14 images, 396 partial IO/epoch/
close/owner fault cases with fresh recovery, 802 persisted single-byte corruption
checks preventing hits, changed OAM256/shadow211/tag288 bytes, and 24 directory
corruptions. Payload digest:
1b17587f7019a1aa203df5e9f2f614b0d57e4eaa83f84fcc55e8bfab2fd2a16d.
Both AVR compilers execute the same portable specification with real kernel SPI:
28 hit cases and 48 provider/epoch/close/owner faults each, same payload digest,
ABI/SP/r1/readonly/bounds checks, maximum stack142. Probe costs
50326..50382 / 51024..51077 clocks. These fixtures simulate already completed
producer data; they do not execute the paired renderer inside this probe test.
The result is a promising component cost below124440, not a full timing gate.
The implementation is still C; conversion of critical code to ASM remains.

A derived complete reuse runner and builder exist, including exact settings,
namespace/span checks, Prepare before fallback, Commit after Finish and closed
publication eligibility on failure. Its C back-buffer hit path reconstructs a
completed paired phase while keeping the hash inaccessible until next Begin.
THIS COMBINED DRAFT HAS NOT RUN: real target links reject 68870/68550 allocated
bytes (3334/3014 over64KiB), with fixed-section overlaps. No overlap checks were
bypassed, no invalid image was executed and no graphics objects moved. The fit
report binds actual rejected maps, logs and generated sources. It is not a
working integrated fast path. Code-size reduction/assembly work is required.

Finally, an audit of all 14336 retained original-ROM field inputs finds 5902
exact matches against the previous use of the SAME alternating buffer, versus
9068 consecutive-frame input repeats. Matching input keys also match all144
semantic rows for both constant color variants. This assumes fixed generation/
color/clear policy and does not prove leases/timing. Digest:
26a467cc4497c2a94fa1751179ebe57a0d855a4c4f19c95720e4607eaaf826af.
The distinction matters: a back-buffer cache cannot claim the consecutive
repeat rate. An explicit keep-current-Present operation could use consecutive
repeats, but needs a separate ownership/publication contract; it must not
silently change the existing requested-buffer API. That operation is not yet
implemented. These counts do not establish full-speed pacing.

Next: reduce/link the actual fast path, consider explicit front re-presentation
using the now-verified immutable-front invariant, and execute it on real paired
fields and changing inputs. Continue the complete target/critical ASM/physical
IRQ/field469/live HUD/crowd/original pixels/all Mac mechanics and all game states/
normal and SLOW whole bouts before shipping one padded UZE with embedded data.
