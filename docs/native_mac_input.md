# ROM-verified assembly Mac input (v83)

`NativeMacInput.s` implements stable controller history ($AFC4) and human
fight action selection ($0B:$8121) as two AVR leaf routines. It preserves the
original two-equal-sample latch, release requirement, changed-direction behavior,
blocking suppression, A/B/Start consumption order, tired punch rejection,
star budget, directional priority and held-direction fallback. No new diagonal
interpretation or input grace interval is introduced.

`NativeMacPackedInput.s` provides the same routines for the port's existing
816-byte packed RAM. The generated body changes only constant game-page
addresses $341/$342 to $141/$142; the existing contiguous star-budget offset
then accesses physical $148. Logical buffer-size guards remain unchanged.
`generate_native_mac_packed_input.py --check` verifies this transformation
against the raw assembly. `NativeMacPackedInputABI.s` also exports the existing
PO_Input_Poll/PO_Input_SelectFight names as zero-byte aliases. Link that object
instead of the C input object when integrating the packed runtime; do not link
both definitions. This is an integration component, not a changed release build.

Both GCC7.3 and GCC16.1 pass32,534 direct ROM/C-AVR/ASM-AVR cases for EACH raw
and packed variant. Of these32,523 execute the original ROM; eleven undersized
buffer cases check the inherited C no-access guard. The mix is13,824 full-byte
button-history calls,3,584 pending-priority calls,6,912 staggered-diagonal calls,
8,192 deterministic state fuzz cases (seed0x4698301) and22 size boundaries.
The diagonal suite includes144 independent histories: both sides, Up/Down,
component offsets -4..4 ticks and normal/tired/guard/busy gates. Invalid-size,
pointer-carry, register ABI, full RAM/canary, SP and accessed-region guards pass.
Raw and packed input-stream hashes are identical across both compilers.

The packed C reference is the original C with RAM lvalues mechanically mapped
through the authoritative PO_PackedIndex. Every retained byte is compared
against the executed ROM. The raw C/ASM comparison includes the unused 6502
stack region too; the ROM comparison excludes its hardware return stack.

| Raw input suite | C GCC7.3 | C GCC16.1 | ASM both |
|---|---:|---:|---:|
| Poll total clocks (14,475 calls) | 2,879,924 | 2,735,210 | 1,784,711 |
| Poll worst clocks | 249 | 239 | 151 |
| Select total clocks (18,059 calls) | 1,427,047 | 1,422,773 | 760,773 |
| Select worst clocks | 173 | 174 | 111 |
| Poll / Select stack bytes | 5 / 8 | 5 / 8 | **0 / 0** |

Across this mix, polling improves38.03%/34.75% and selection46.69%/46.53%.
Both assembly variants take identical clocks. Their combined code is598 bytes,
versus C498/478 including UpdateGroup/Consume in this minimal link: a100/120-byte
flash tradeoff for lower time/stack. These are component measurements, not final
target fit or a frame-rate claim. No static RAM or SPI is used by the ASM input.

`test_native_mac_movement_avr.py` additionally links the actual candidate
MacFrame call site to the ASM selector, then executes input, the unchanged C
Mac sequence engine and original pose resolution against ROM $AFC4/$AA87.
The ELF function range and decoded call target verify the ASM call, including
GCC16's local-label layout. Every update compares all game RAM outside the
6502 stack, alongside an independently linked original C-input reference.
No state is resynchronized between updates.

The final full run covers194 independent96-update trajectories,18,624 matching
updates per compiler:72 staggered diagonals,42 short/sustained direction holds,
two double-Down ducks,46 original-status/contact-wait cases and32 seeded random
streams (seed0x4698302). The input-driven cases must actually reach script
states3,5,7 and14. All twelve isolated side-hold cases must reach the original
endpoint pose97/96 and scroll153/199, then return to normal/tired neutral.
Initializing a state in the separate status suite cannot satisfy these gates.
The original human selector emits3/5;4/6 share their stream pointers but are
not separate human input results. A preliminary coverage assertion demanding
4/6 failed despite exact RAM parity; it was replaced with these observed ROM
pose/travel/return checks. Per-trajectory statuses, poses, positions and final
status are retained. This extends executed-ROM movement-stage evidence, without
assuming a longer hold or a diagonal necessarily selects a different dodge.

Across these18,624 updates, combined polling+MacFrame clocks fall from
12,002,969 to10,081,478 (GCC7.3,16.01%) and12,358,309 to10,706,819
(GCC16.1,13.36%). MacFrame stack falls45->41 /61->57 bytes in this link.
These totals include the unchanged sequence/pose code and omit the remaining
game stages; they do not establish a whole-game speed improvement of16%.

Those trajectories use an explicit renderer acknowledgement on both sides;
the designated contact-wait cases have equal explicit success/miss stimuli.
They do not run the opponent AI, contact/reward schedulers, hardware renderer
or full game core. The sequence data is checked byte-for-byte against the ROM
and is in flash in this test, rather than accessed through production SPI.
The linked movement test uses raw RAM; packed input is tested directly, but
an integrated packed/SPI movement trajectory is still required. Input parity
does not establish exhaustion recovery, every fight reaction or full movement
mechanics in the final cartridge.

The v82 renderer checkpoint remains bound: Sandman setup+rows371,418/373,287
clocks exceeds124,440 before the remaining preparation/core/IRQ work. No
native frontend/Working/Present/fullISR integration, final combined font/flash/
SRAM/nestedIRQ admission, physical field469/live HUD/crowd, complete movement/
content/state coverage or normal/SLOW whole-bout pacing proof is added here.
All performance-critical code is not yet assembly.

Goal ACTIVE/INCOMPLETE. Production stays `PO_NATIVE_VIDEO=0`. No new UZE is
released; `dist/128k/PUNCHOUT.UZE` remains SHA256
`d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea`.
No graphics, game clocks, SPI data allocation, EEPROM or deployment sidecars
changed. Final delivery remains one padded UZE using packrom `dependency=`.
`python3 tools/verify_native_v83.py` binds both compilers' six reports, current
sources, prior proofs, generated packed body, this document and the release.
