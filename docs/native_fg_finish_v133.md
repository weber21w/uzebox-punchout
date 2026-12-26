# Private streaming foreground finish in assembly, v133

The private streaming matcher now tail-calls `PO_NativeForegroundStream_Finish`
in `src/NativeForegroundStreamFinish.s`. The generic C finish and all frozen
v132 sources remain unchanged. This is a verified component checkpoint;
production remains off and no game release is created.

The new continuation preserves the vector-start and 25-byte alignment checks,
the existing checked SPI read, the complete original fixed-vector decoder,
the final epoch check, and the delayed copy of all eight selections. Errors
and failed lookups leave the result vector unchanged, as in the C reference.
After a successful final epoch check, the copy has the same interruption
contract as C; the enclosing producer still rejects epoch/window/owner changes
before publishing a field.

The validated streaming caller supplies output at arena+307. The matcher's
scratch becomes dead at its tail handoff. The finish reuses bytes349..373 for
the raw25-byte record and374..397 for the temporary24-byte decoded result.
Persistent state stays349 bytes, and peak arena use becomes398 of the existing
432-byte allocation. Full keys, output vectors, and live job/source/cache
metadata remain disjoint. There is no additional static SRAM, caller or SPI
allocation, persistent cache, asset format change or runtime sidecar.

The exact unsigned16 alignment check computes the low16 bits of `n*23593` in
13 cycles. That value is below2622 exactly when `n` is a multiple of25. The
linked instruction sequence passes all65536 unsigned16 inputs with both
compilers, including preservation of the AVR zero register.

Direct linked C/ASM comparison passes971 cases per compiler:144 placement,
phase and arena-boundary combinations; all256 masks;512 deterministic payload
mutations; malformed index/key/offset/physical spans; and18 actual read/decode
epoch interruptions, including wrap and interruptions after an invalid decode.
Returns, index state, all live arena bytes, output bytes and actual SPI read
addresses match. Every injection executes. All failed calls leave output
unchanged; caller registers, physical stack and arena bounds pass. No SPI
writes or image changes occur. The direct semantic digest is
`f925b8f9d91d879e97217718e8558199c0787d6520dc383190e894b0df7c76a4`.
The finish's maximum physical stack falls from79 to28 bytes. This is a path
measurement, not a51-byte reduction in the whole application's peak stack.

Both compilers also pass the frozen974-case matcher corpus, comparing the
v132 C-finish matcher with the new ASM-finish matcher. Captured queries save
235..241 cycles with GCC7 and293..299 with GCC16. Return masks, index state,
live arena metadata and SPI read counts match; only scratch349..397 may differ.
The matcher semantic digest is
`6fa439f5684ac32e426d844422e611f0b4d8a03b3816a9b28085a02981475219`.

Both builds preserve all eight calibrated graphics sections, their addresses,
58 bytes of static data, and nonoverlapping component ranges. Flash grows by
18 bytes to62236/GCC7 and61666/GCC16. Both exceed the real61440-byte application
limit, and the old fixed placement still uses boot-reserved addresses.

The unchanged full producer verifier passes five GCC7 and20 GCC16 base fields,
profiles0/11/13, tired0, GCC7 buffer0/erase0, and GCC16 both buffers and both
erase modes. These include42/168 canonical preparations and9/36 sparse-fault
recoveries. Every actual streamed foreground result before composition matches
the original host-C oracle. Semantic rows, exact command bytes and order,
read and write counts, modes, dirty counts, source images and front buffers
match v132. All old fault counters remain exact; identical-input hits retain
the same cost. All measured changed preparations improve.

| Measurement | GCC7 | GCC16 |
| --- | ---: | ---: |
| Changed-preparation savings vs v132 | 718–3,815 cycles | 892–4,743 cycles |
| Sandman32-row preparation | 159,121–173,084 cycles | 158,415–172,337 cycles |
| Sandman32-row savings vs v132 | 952–1,191 cycles | 1,184–1,481 cycles |
| Full producer peak stack | 409 bytes | 452 bytes |

Twelve targeted producer faults per compiler cover finish entry, the actual
sixth raw byte, the final temporary-selection byte, and first output commit,
crossed with epoch, window-close and owner changes. Every injection executes;
failed fields and publication are rejected, caller output/front metadata and
commands stay unchanged, and12 fresh-epoch cold recoveries reproduce all144
original foreground rows and commands. The earlier general and sparse-fault
checks also execute. Unchanged coordinator/metadata proofs remain bound.

This is actual AVR/kernel-SPI execution in the CPU model, without physical ISR
preemption. The best measured Sandman update remains33,976 cycles above the
optimistic124,439-cycle component window, with cold/heavy fields much further
above it. Whole application fit, integration of complete packed v122 graphics,
physical raster/deadline timing, fresh original-ROM Mac fuzz in this renderer,
field469 and whole-bout pacing remain unproved. Matching calibrated graphics
and command bytes does not prove the missing complete raster implementation.

The source-bound audit is `tools/audit_native_fg_finish_v133.py`, recording
`build/native-fg-finish-verification-v133.json`. It binds the v132 checkpoint,
new source and generated code, ELF symbols, all direct/matcher/producer/fault
results and the unchanged release. The audit retains all full-goal gates as
unproved and does not select a production build.

The unchanged release is `dist/128k/PUNCHOUT.UZE`, SHA256
`d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea`.
`PO_NATIVE_VIDEO` stays0. The full goal remains active and incomplete. Final
distribution still requires one padded `PUNCHOUT.UZE`, embedding its assets
with packrom `dependency=`, with no EEPROM or runtime SD sidecars.
