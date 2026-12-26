# Transactional semantic row memo foundations (v104)

This checkpoint is a component implementation and proof. Production remains
`PO_NATIVE_VIDEO=0`; it is not an integrated renderer or a shipping speed claim.
The existing padded UZE is unchanged. The preceding goal turn completed the
user-authorized cleanup; this turn verifies and extends the memo implementation.

`allocate_native_row_memo.py` reserves a 24-byte RM01 directory at 130464 and a
2240-byte arena separately in each of the 14 complete 131072-byte images. Each
arena is in one bank and outside every old region. Old region addresses and
bytes, and all bytes outside the two new regions, are unchanged. The additional
2264 bytes leave at least 18527 bytes free (28494 for Sandman). Allocation alone
does not select the images in production or prove the final application fits.

The arena has a 512-byte header and 144 twelve-byte semantic row records. Header
ready is cleared before mutation. Config/generation, old OAM, and old shadow
keys are checked; all rows must complete in natural order before ready commits.
Rows contain semantic IDs and word PCs, never leased physical source pointers.
Record metadata includes incoming high latch and resolved viewport. Failure
invalidates the current phase; the next Begin forces a complete rebuild even
when a failed commit physically wrote its ready byte. Init must run on every
image, reader, and font lifetime change. Caller spans must be owned and disjoint.

Five assembly invalidation helpers match independent C and Python on 15526
cases per compiler. This includes all 14308 retained display transitions with
7654 distinct input pairs, all slot/byte/split boundaries and seeded arbitrary
states. Digest: c3fb74a5c00af68f9baacb3ebbfa0298adb248d07d8ac6c285695823308deed2.
These are retained executed-ROM inputs; there was no fresh ROM capture here.

The portable transaction specification passes all 14 cold/warm images, one
changed field (117 hits, 27 misses), 1503 partial IO/epoch/close cases, 24
corrupted directories, 467 corrupted header input bytes, 12 corrupted record
bytes, and seven phase/namespace checks. Complete memo digest:
a1f36c241316cc270c0647c6b704ee149e0f3941ea5a2414e59c2103b44d08c9.
A host test fixture initially used a global named step that collided with libc;
GDB identified the test-only symbol preemption and it was namespaced. Those
failed test runs are not passing evidence or a production defect.

Both AVR compilers execute the specification, assembly mask helpers and real
kernel SPI on all 14 images, with 11 provider/epoch/close faults, exact host
payloads, memory guards, callee-saved registers, SP and r1. Actual CPU costs
exclude the harness intercall padding: C Load cold 188612/184099 and warm
201446/195495 clocks, maximum stack 103/93. Earlier totals that included the
32-clock intercall pad are superseded by the final reports.

`NativeRowMemoLoad.s` replaces cached Load with an exact assembly implementation.
Cold becomes 173204/165811 and warm 159506/155427 clocks; Begin/Store/Commit remain
C in this checkpoint. Complete image payload and 11 fault cases are unchanged.
Another 4096 C-versus-ASM direct cases per compiler compare complete state,
output, status and read trace, including invalid/null arguments, bank/range
boundaries, corrupted metadata, PCs, ID namespace, mask, phase, epoch and IO
errors. Status counts are 3617 reject, 283 miss and 196 hit. Five early misses
use no frame or SPI. Direct digest:
3cb9a05ed437fdc25cabb7fef861af79675a2c7a33104a090f638a4805f6bef8.

The final reports and all their file bindings remain current; no PunchOut test
process is live. The environment no longer exposes the original launching
handles for the final direct-fuzz runs; no exit code is invented. The standalone
aggregate verifier validates these completed reports and their dependencies.

This still exceeds the optimistic 124440-clock preparation window before
command construction. Remaining work includes faster setup/batched transport,
actual renderer integration, per-field source pinning/lifetime, Working/Present
admission, complete target flash/SRAM/concurrent stack fit, real IRQ deadlines,
physical field-469 live HUD/crowd/original pixels, and normal/SLOW whole bouts.
Neither a complete-game speed claim nor a new release is justified.
