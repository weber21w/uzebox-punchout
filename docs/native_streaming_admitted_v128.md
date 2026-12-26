# Validated-field streaming continuation, v128

This checkpoint adds an internal assembly continuation for already validated,
exclusively owned full and partial fields. The original checked row entry and
the frozen C reference remain intact. Production selection remains off; this
is progress toward the full goal, not a new release.

`NativeStreamingAdmittedRow.s` uses the same stream/Y/private-row ABI. Only
the generated full and partial callbacks select it. The existing field
validator and streaming initializer establish disjoint nonnull allocations,
immutable job/stream/index/source links, valid source configuration and arena
lifetime. Traversal supplies a private row and Y from 80..223, and checks epoch and
the preparation window around callbacks. These are internal preconditions;
the continuation is not a general replacement for the checked API.

The continuation retains frame readiness, group interval, fine-valid bit,
selected record bounds, X bounds and final epoch/window/owner checks. A
group miss repeats dynamic admission and enters the original group body with
its original saved-register frame already installed. Generation adds only a
label to that frozen body. Malformed selected records fall back to the
checked entry and its exact failure behavior. Cached rows may modify private
row staging during a late interruption; traversal, command and final
publication checks must reject the field. No front-buffer writes or gameplay
updates are authorized by this continuation.

The direct differential executes 3,106 cases per compiler. It retains all
1,722 v127 checked-entry/key cases and adds 1,352 valid row cases through the
internal continuation, 17 selected-vector/readiness/fallback guards and 15
interruptions during cached row stores. Those interruptions cover every ID
byte and X, crossed with epoch change, window close and owner change. Dense
cases cover all attributes, both sprite heights and all 61 eligible sprites;
all bodyY values and 256 deterministic OAM fuzz cases are retained. Returns,
owned state, ordered keys, helper-call order, input preservation, caller ABI,
zero register and physical stack behavior are compared with executed C.

Both compilers produce semantic digest
`1180fe9bceb59e6ff3e86e04f4131045d158836281f6eb1490fcb9e7a1c959e8`.
The unit executes the real AVR mapper, full selector and normalizer, with
a logged deterministic vector-lookup mock. It does not exercise kernel SPI;
that is covered by the separate producer tests.

| Measured operation | v127 | v128 |
| --- | ---: | ---: |
| Cached checked/internal row, cycles | 224 | 151 |
| Same uncached row group | baseline | 42 cycles saved |
| Foreground allocation/state, bytes | 432/349 | 432/349 |
| Component static data, bytes | 58 | 58 |
| Full-producer maximum stack, G7/G16 | 409/452 | 409/452 |

The unchanged full-producer verifier covers five G7 /20 G16 base fields,
profiles 0/11/13, tired 0, G7 buffer 0/erase 0 and G16 both buffers/both erase modes. It
checks 42/168 canonical preparations plus 9/36 sparse-fault recoveries. Actual
foreground ID/X is observed before composition and compared with the
original host-C oracle for every successful preparation. Original semantic
rows, command bytes/addresses/order, modes, dirty counts, transfer counts,
source bytes and old front buffers remain exact. Input-equal hits remain
unchanged. This preserves the measured scope; it does not cover every game
state or prove the complete raster.

Nine previous targeted streaming faults and their nine cold recoveries are
retained in each compiler. Three additional producer faults interrupt the
actual X store of a cached row after its ID stores have landed, one each for
epoch, window and owner. The hook first asserts that the internal entry is
using a ready cache interval. Each injection must be reached, the field must
fail, publication must reject, caller output and front metadata/commands must
remain unchanged, and a fresh epoch 92 full cold recovery must reproduce all
144 original foreground results and commands. Additional legacy fault checks
run too. These are logical mutations in the AVR/SPI model, not physical ISR
preemption or a hardware run.

Sandman's 32-row updates now take 162963..177040 cycles in G7 and
162485..176578 in G16. They save 2205..2238 versus v127; savings versus v125
are 2863..3031 G7 /2809..2977 G16. The best remains 38046 cycles above the
optimistic 124439-cycle component window. Cold and larger-update paths remain
far above that window. Against v125 the aggregate comparison is still mixed;
the new continuation is not a universally superior production backend.

Component flash is 62270 G7 /61698 G16, 284 bytes more than v127. Both exceed
the actual 61440-byte application limit even before complete application fit
is established. Highest load ends remain 64858/64688 in boot-reserved space.
All eight calibrated graphics sections remain exact. This producer still
uses old v119 PC maps/v113 images and lacks the complete relocated legacy
shaders. The separate v122 packed graphics/maps/images are not integrated.
Matching semantic and command streams do not establish missing raster pixels.

No new static/caller/SPI allocation, EEPROM, runtime SD file or image-format
change is introduced. The current release remains unchanged, SHA256
`d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea`.
Final distribution still requires one padded `PUNCHOUT.UZE` with packrom
`dependency=` embedded assets. Complete game/graphics/HUD/crowd/menu/audio/
kernel fit, actual field 469, full-bout pacing, full deadlines and perfect Mac
mechanics verified by fresh original-ROM execution remain unproved. The goal
is active and incomplete.

The remaining timing gap needs less repeated mapper/input-snapshot work and
data movement, with explicit mutation/lifetime ownership. The larger cold
and graphics/application-fit gaps need structural integration, not only a
faster checked leaf. A 22-byte source record represents 64 RGB pixels through
the triplet palette codec; it is not 22 raw pixels. Any alternative renderer
or codec needs a measured pixel, storage and real raster-cycle proof.

Sources and evidence: `tools/generate_native_streaming_admitted_v128.py`,
`tools/build_native_streaming_admitted_v128.py`,
`tools/test_native_streaming_admitted_v128.py`, the frozen v126 producer/fault
drivers and `tools/test_native_streaming_admitted_faults_v128.py`.
`tools/audit_native_streaming_admitted_v128.py` binds results and prior frozen
proofs in `build/native-streaming-admitted-verification-v128.json`; it checks
existing results without rerunning the CPU tests.
