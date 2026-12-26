# Complete packed assembly Mac sequence (v85)

`NativePackedMacSequence.s/.h` implements the complete existing packed Mac
command processor in AVR assembly, including every primary/secondary/special
command, initialization, countdown, input/guard branches, contact waits,
call/return/jump, compare, RNG, sound, refill, pose/motion, byte-index wrap,
zero-result fallthrough, sticky error and256-command limit. There is no C
command fallback. Script bytes still use the original sparse SPI reader.
`NativePackedMacSequenceFrame.s` selects it inside the verified packed frame
dispatcher; the C reference remains separately linked for testing.

Y points to RAM+64, making hot $50..$7F fields directly addressable. Twelve
saved registers hold logical size, interpreter operands, sticky error, remaining
command budget and temporary word across reader callbacks. No new static RAM,
SPI allocation, script bytes, graphics, game clocks or input rules are added.
Literal discarded writes have no retained effect; dynamic zero-page writes
retain the C semantics. READ checks logical size before the ROM window, maps
the existing816-byte layout/$410 alias, returns zero for discarded RAM and
preserves errors for other invalid reads. The optional dispatch trace retains
the original handler addresses; $4C9 is outside the packed layout.

The preceding measured24-update profile justified this target: candidate
TableByte1,375,098 clocks, C sequence1,102,495, SPI/libgcc529,234, dispatcher
216,849 and pose183,500. It is a profile of the previous implementation,
not a claimed whole-game breakdown.

Both AVR GCC7.3 and GCC16.1 pass the full sequence and linked movement tests
with dispatch trace off AND on (eight final reports):

- Each direct suite has14,982 exact C/ASM cases:2,048 all-command-byte cases,
  1,536 sound-byte cases,4,096 RNG/threshold cases,240 guard histories,32
  contact/wrap cases,512 zero-page writes,56 zero/index fallthrough cases,
  256 countdowns,256 inactive states,4,096 seeded command fuzz cases, four
  explicit command-budget loops,1,792 start statuses across all14 allocated
  SPI images,40 logical-size cases and18 READ address-domain cases.
- Of these13,079 execute and match the original ROM, including all36 unique
  nonzero command handlers. All14,982 compare C/ASM results and ALL816 physical
  RAM bytes, including the alias and dispatch bytes excluded only from the
  original-ROM comparison;
  result codes are13,113 OK,1,844 bad-command,20 bad-memory and five limits.
  Thirty-two injected map initialization corruptions retry. ABI, bounds,
  stack, chip select, transfer completion and unchanged images pass.
- The1,903 C-only cases include invalid commands, error/limit/API domains and
  synthetic pointers outside retained memory. Exactly two otherwise successful
  synthetic streams read unretained RAM ($602/$200); the oracle detects those
  domains before comparing results and does not count them as ROM parity.
  An initial wrap fixture jumped into unretained RAM. Its contact fallthrough
  fixture now encodes a valid retained-RAM target. No runtime divergence was
  hidden by this test correction; C/ASM comparisons still cover every vector.
- Each linked movement suite passes18,624 original-ROM updates,194 independent
  trajectories, the previous actual endpoint/neutral gates,13 API/error-bank
  cases, all14 actual allocated images,78 epoch/corruption retries and94,084
  SPI payload receives at a minimum17-clock gap. Input and result hashes are
  identical to v84 for each trace mode. No state resynchronization is used.

The direct test's synthetic command streams live in retained RAM $500..$5FF;
actual status/script tests use the real allocated SPI images. No script-reader
mock or new runtime payload is substituted. Trace-off comparisons exclude the
existing unused $EE/$EF dispatch scratch; trace-on tests compare those too.
Both retain the existing $410->$62 packed alias exclusion. This is coverage of
the supported packed representation, not arbitrary full NES RAM states.

| Trace-off movement stage | GCC7.3 | GCC16.1 |
|---|---:|---:|
| v84 input/dispatcher ASM, sequence C, total clocks | 15,212,471 | 15,015,938 |
| v85 input/dispatcher/sequence ASM, total clocks | **13,923,719** | **13,624,328** |
| Additional improvement | **8.47%** | **9.27%** |
| v84 / v85 maximum MacFrame stack bytes | 74 / **51** | 70 / **51** |
| v85 maximum MacFrame call clocks | 5,079 | 4,952 |

Totals include the same18,624 updates,13 API calls and194 resets per target.
The new assembly callback reference changes LTO visibility/link layout; actual
TableReset total increases by194 clocks per target and is included. Trace-on
additional savings are10.20%/10.53%. These are stage benchmarks, not whole-game
speed. Direct full-suite stack is45 bytes versus C68/64 without trace and
C70/66 with trace. Worst calls include deliberately hitting the256-command
budget: ASM57,570 clocks without trace,68,834 with trace. The ASM sequence body
is1,606 bytes, or1,702 plus92 trace-table bytes when tracing is enabled.

`measure_native_mac_sequence_link.py` first reproduces the exact bound dual
binary from its objects, then measures isolated links after dropping the test
reference. Trace-off stage flash falls4,538->3,646 bytes (GCC7.3,892 saved) and
4,412->3,644 (GCC16.1,768 saved); data+BSS37->36. The dual test ELF grows because
it contains both interpreters (text6,824/6,660, trace7,194/7,036). The isolated
dead-stripped links are budget experiments, not separately executed cartridges
or final font/core/frontend/ISR fit proofs. The original drawing code/assets
are unchanged. Final direct suites use the fully bound movement ELFs; the
initial GCC7 smoke binary is also checked identical to the full movement ELF.

Goal ACTIVE/INCOMPLETE. Pose, sparse reader, other core/fallback paths and the
complete frontend remain to be integrated/optimized. Renderer preparation
remains371,418/373,287 clocks, exceeding124,440 before remaining work. Original
graphics in the complete cached renderer, physical field469/live HUD/crowd,
exhaustion recovery/all reactions/full movement states/content, full target
flash/SRAM/nested IRQ admission and normal/SLOW whole-bout pacing are unproven.
Passing these component tests does not complete the full goal.

Production remains `PO_NATIVE_VIDEO=0`; no new release or deployed sidecars.
No EEPROM, graphics, palettes, clocks or allocated SPI images changed.
`dist/128k/PUNCHOUT.UZE` remains SHA256
`d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea`.
Final delivery remains one padded UZE with packrom `dependency=` embedded
assets. `python3 tools/verify_native_v85.py` binds final reports, the measured
profile, current sources, prior proofs, this document and unchanged release.
