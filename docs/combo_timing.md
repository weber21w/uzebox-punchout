# Combo/recovery TAS checkpoint

The playable adapter now qualifies A/B/Start on the following held poll, matching
original Buttons1Status. Direction is sampled on dispatch, so the TAS's B then
B+Up selects a head punch. Releasing a one-poll press cancels it. LAG COMP still
shortens windup only; zero preserves native timing. D-pad actions now use the original two-poll
qualification; dodge movement duration is unchanged.

The $C291 guard-height update runs before Mac selects a new action. Defense
reaction follows the original E5 request: five updates after left-body dispatch,
six after right-body or either head punch, instead of reacting immediately.

Landed normal-punch recovery lasts 17 updates for left body, 19 for right body,
and 21 for either head. Mac then holds completion ($51=83) until the opponent
also finishes; both request neutral together. Native recovery poses 19 and 28
are included in the Mac atlas. Recovery rendering uses time since contact,
independent of windup/lag compensation.

Validation: tools/test_combo_timing.py replays 2,040 logical updates against the
native BK2 capture. With RNG/frame/input seeded once at the entry boundary,
health, hearts, stars, opponent poses, clock and RNG accumulator agree throughout. Mac/opponent script
states and Mac recovery completion agree through update 2040; the first 21 hits (including the knockout)
land at the original updates. No per-frame correction or outcome-based realignment
is used. This is a host-core comparison, not cycle-exact AVR movie playback.

Star awards now follow $8974: contact queues $343=80 and clears the stale
$344 origin. The opponent script provides a fresh origin; the next update
starts the twenty-update award timer. Fighters cannot release recovery while
that timer is positive. Completion queues $341=1, credited on the following
update. Uppercuts likewise queue $341=FF and spend their star next update.
This models the award timing; the sprite popup itself is not added here.
The reference award begins at 756, releases recovery at 776, and credits at 777.

D-pad qualification matches ROM $B001 for all 65,536 combinations of previous
direction, history byte, and new direction. The group must be stable for two
polls; it must be released for two polls to rearm. Changing directly between
held directions does not rearm it. Pending presses survive recovery until
consumed or cancelled by a direction change/release. Right has priority over
Left when both are held. Update 819's one-poll tap is now correctly ignored.
Tests also cover held guard, second-Down duck, queued dodge, and lag settings.

Fatal contact now retains the original reaction request: a scripted $BA knockout
uses $8D plus the punch slot; a normal lethal star uses $82. The referee consumes
$BA before it is cleared. Mac completes his connected punch while normal combat
input is locked, then requests $C1 and enters $41 retreat on the next update.
The retreat start age is held in the adapter's unused Mac-script byte $53.
The fatal uppercut has 33 recovery updates regardless of LAG COMP windup.
Pose 88 supplies the six-update transition before backward steps 84 through 72.
The referee entrance retains its original absolute timing (contact +193).

The compiled runtime pose selector matches the native uppercut/retreat/referee
entrance (updates 855-1130) and Mac's victory sequence (1659-2039): 657 updates.
Intermediate referee gestures reuse the existing atlas. Count sounds match
1186 + 39*n (n=0..9), KO at 1633, and crowd at 1697. The KO call uses the existing
SPI speech overlay, beginning at victory age 70. tools/test_ko_poses.py compiles
the real selector and checks these poses and sound cues.

Update 1635 was a count-out/victory mismatch, not a get-up: Joe's script sets
$BA=FF on the fatal hit. Preserve Mac's $41 script through victory, finish the
tenth-count gesture before celebration, and use the count-out-specific cadence.
Combat/script checks match through update 2040. Get-up and third-knockdown TKO
retain their separate paths. Mutable RNG output still differs on script-consumption
updates. Without matching initial RNG, the first health difference is update 705.
This is not full TAS synchronization or all-opponent parity.

Identical sound-effect streams share storage without changing any of the 45
effects. Descriptor packing shares runs wholly contained within other poses.
Intro packing tests additional pixel-group sizes and aligned history windows.
The decoder, fixed SPI addresses, and total resident allocation are unchanged.
Additional exact referee gestures were not included: their larger resident
package failed both the intro fit and safe in-place expansion constraints.

The next mismatch was Mac's victory loop at update 1858 (celebration age 295).
ROM $9F3B executes F5 05: reset the loop counter and return for this update.
The previous pose (87) therefore lasts one additional update; pose 86 begins
at 1859. The count-out selector now preserves this pause. All victory poses
from 1659 through 2039 match the capture, and both versions enter results at
2040. Preserve Mac's $41 script on that transition rather than rewriting it to
neutral; this final-state exception applies only to Mac's count-out victory.
The permanent core regression now covers 2040 updates without later realignment.

Post-bout results after update 2040:
- Native BK2 frame 3968 is the $00=FE transition. Fight presentation continues
  through 3980, fades, and the next match index is installed at 4047. The result
  card appears at 4051. Its PUSH START prompt appears after the $ADD1 64-field
  hold; this TAS presses Start at 4115 and reaches the next profile afterward.
- Count ten selects the KO card (resource 17), not the third-knockdown TKO card
  (15). Core outcome enums are unchanged; presentation distinguishes count ten.
- Resources 15..17 now use the full original $B957 background and sprites,
  replacing custom YOU WIN/PRESS START overlays. Ranking/circuit variants and
  finish-time/round patches are original-ROM pixels stored in SD/SPI RAM.
  $BCB0 supplies the original seven fractional clock display values.
- PUSH START is added at scene field 64; earlier Start edges cannot bypass the
  hold. A one-shot stream terminator leaves the finished screen safely idle.
- test_result_scenes.py checks 74 original-ROM renderings and, when present,
  the captured native frame 4100. Its 240-column crop has zero differing pixels
  after a bijective NES-palette-to-RGB332 color mapping. This is a pixel-layout
  comparison, not identical physical display colors.
- capture_postbout_reference.py reproduces native frames 3940..4400 without
  changing movie input. test_result_emulator.py checks live SPI pixels, early
  Start rejection, prompt termination, raster timing and Kaiser profile routing.

Remaining after that earlier step: the fight-to-results fade/black interval, victory-music continuity,
next-profile scrolling/timing, championship-specific result flow and loss cards
are not established as TAS-identical by this change. SD load time is still
excluded from presentation timing. Do not extend the 2040-update core parity
claim to these whole-scene transitions.


Post-bout fades, music and next-profile scroll (2026-10-14):
- Native update 2040/frame 3968 starts song 6. Its four palette changes occur
  at frames 3975, 3983, 3991 and 3999. The port seeds the fade phase from
  core.fight_frame (the unused $1E RAM mirror is not the frame counter).
  Palette brightness steps follow the captured NES color-index subtraction,
  mapped to RGB332. This includes HUD, opponent, Mac and cached floor pixels.
- Results retain the playing victory tune: the resident stream contains a
  byte-identical 54-field prefix and the decoder relocates into the complete
  scene stream without resetting held records or oscillator phases. SD loading
  still pauses stream advancement and holds the current tone. This is musical
  position continuity, not uninterrupted wall-clock playback during loading.
- Black waits use GetVsyncCounter, because the rendered-frame WaitVsync flag
  is not set with rendering disabled. The transition includes the native
  16-field black tail and 35-field result setup interval, excluding SD time.
- Result Start fades on the native eight-field boundaries. Next-profile setup
  stops the music and restores the original PUSH START graphic. Profile Start
  scrolls upward four pixels per field for 56 fields, then holds ROUND 1 for
  64 fields before fading to the next bout intro. The framebuffer offset moves
  over a prepacked second page; scrolling reads no SD data and preserves live
  profile statistics without copying the framebuffer.
- test_postbout_transitions.py checks the twelve native fade boundaries, the
  round-card capture (frame 4250, zero geometry differences after palette
  mapping), scroll/hold lengths and byte-identical music prefix.
  test_postbout_transitions_emulator.py checks real AVR fades, black floor,
  continued audio controls, silent profile, scroll without SD, next intro and
  1820-cycle raster timing. test_spi_ring_pixels.py checks HUD pixel values,
  six-clock spacing and loop branch flags and runs in the normal build.
- The 320-byte fade map is stored in flash and copied into disposable core
  transfer/VM scratch only after combat stops. Keeping it in resident SPI RAM
  overflowed Sandman's package; the flash version keeps all 14 packages within
  128 KiB (Sandman has 214 bytes free). The new HUD palette uses spare bytes
  in its existing SRAM page; no third SRAM page is allocated.

These presentation checks do not extend the established 2040-update gameplay
parity claim into the second fight. Championship-specific result routes, loss
cards, and complete next-fight RNG/timing parity remain separate work.

Final cartridge: 61,076 flash bytes (364 free), 3,852 static SRAM bytes
(244 before stack); tested TKO minimum stack gap 93 bytes. Release evidence:
default/playable/postbout-transitions-release-validation.json.


Kaiser entry and first duck/counter (2026-10-14):
- Read-only BizHawk 2.3.1 BK2 capture now extends through emulator frame 6500,
  with completed updates sampled at $A6D4 after frame 4300. The next bout clock
  starts at frame 4846; both entrance scripts finish at frame 4869. Its 23-field
  tail, nine sampled poses/positions and fractional clock match the generated
  Kaiser entrance. No movie inputs or native RAM were changed.
- First gameplay mismatch was update 325: the port ended the second-Down duck
  eight fields early, causing an erroneous hit at 331. The ROM keeps script
  $0E through update 332, releases via $81 at 333, and initializes neutral at
  334. The duck adapter now retains that duration and neutral handoff.
- The counter at 345 is a live combo follow-up: use profile $5C5 damage (three
  for Kaiser), keep $51=$80, and return without the ordinary freeze/wait-for-
  opponent handshake. Original $8319 measurements give return lengths 10
  fields for left body, nine for right body and fourteen for either head.
- Combo return scripts pause the clock for their last return poses: timer
  3..2 for body, 7..2 for head. Existing Mac artwork now follows those return
  durations; test_combo_recovery_poses.py checks 47 ROM pose/clock samples.
  A ducked attack also clears $B4/$B5, like the native avoided-hit path.
- test_next_bout_timing.py replays 1,000 Kaiser updates with one initial RNG
  alignment and no subsequent correction. The first 361 updates match health,
  hearts, stars, both action scripts, opponent pose and the fractional timer.
  Mac begins the TAS uppercut at 361. Joe's established 2,040-update replay
  still passes, including damage, recovery handshakes and post-bout outcome.
- Next known differences: Kaiser leaves his hurt pose at 362 rather than 363;
  his first count/get-up health differs at 860. These are not fixed here.
  Native title/menu RNG continuity is not established: the host diagnostic
  seeds frame phase, $19 and prior buttons once at entry, while the cartridge
  still resets these on match start. Mutable $18 differs after consumption.
- The older test_playable_player.py currently fails its first one-poll input
  fixture on both pre-change and changed source. That fixture predates the
  neutral-entry/pending-input behavior; it is not counted as a passing check.

Reference and replay evidence: build/fidelity-reference/tas-next-bout/ and
build/tas-next-bout-comparison/next-bout-validation.json. This is host-core
TAS parity at an aligned entry, not cycle-exact whole-cartridge TAS playback.

Kaiser-fix cartridge: 61,342 flash bytes (98 free), 3,852 static SRAM bytes;
TKO stack margin 92 bytes. Cartridge double-Down and post-bout/TKO tests pass.
Release evidence: default/playable/next-bout-release-validation.json.


Kaiser hurt-stream ordering (2026-10-14):
- The native NMI calls the opponent stream at $A6A8 before the bank-$0B Mac
  stream. Run PO_OpponentFrame and Bank0FramePathFrame before MacFrame so an
  opponent branch observes the previous Mac update, rather than fresh input.
- Kaiser hurt stream $908D begins F2 50 0D 09, testing Mac's uppercut script.
  Previously it took that branch at 361 and left pose $22 at 362. It now takes
  the branch at 362 and changes pose at 363, matching the native capture.
- test_next_bout_timing.py now checks combat values, scripts, opponent pose
  and fractional clock through 636; additionally it checks hurt-stream
  position/timer bytes $92..$95 and pose over updates 345..404. Joe's 2,040
  update regression still passes. The next opponent pose mismatch is 637
  (native $34, port $36); get-up health still diverges at 860.
- Comparison uses one RNG alignment at entry, without subsequent corrections;
  it does not establish whole-cartridge TAS or title/menu RNG continuity.
- Rebuilt AVR cartridge passes double-Down and Joe TKO emulator checks,
  including 1,820-cycle scanlines, no SD reads during celebration, and a
  92-byte measured stack margin. Flash remains 61,342 bytes (98 free), static
  SRAM 3,852 bytes. Resident intro validation retains 214 minimum free SPI
  bytes across the roster. No artwork or additional runtime state was added.
- Current evidence: default/playable/kaiser-hurt-release-validation.json.


Kaiser count/get-up pose handoff (2026-10-14):
- Update 637 was an early referee release, not a missing opponent frame.
  Native Kaiser holds pose $34 until 648, writes $BB=3 at 648, and enters
  pose $36 at 649. The previous port signaled and entered $36 at 637.
- Recoverable knockdowns now finish the first count at fall age 244; subsequent
  count gestures use the native 39-update spacing. Existing KO/TKO startup
  timing remains separate. The native $9DB2/$9F9C count stream and captured
  $52..$55/$61/$BB transitions support this timing; no Kaiser ID special case
  or TAS update number is used in game logic.
- Run the opponent fall stream before RoundFlow's referee handshake, matching
  the native opponent-before-Mac script order. This preserves $BB=3 on update
  648 with the opponent reacting on 649, rather than reacting in the same
  update. No new state, graphics, or SPI allocations are needed.
- test_next_bout_timing.py now matches combat values, scripts, poses and clock
  through update 845. For 404..845 it also checks opponent script position,
  timer, coordinates and $BB. Joe's 2,040-update regression still passes.
- Next differences: opponent pose at 846 (native $C4, port $08), get-up health
  at 860, and later clock/recovery completion. This remains an entry-aligned
  host replay with one initial RNG seed, not whole-cartridge TAS parity.
- Built cartridge: 61,414 flash bytes (26 free), 3,852 static SRAM bytes.
  Release evidence: default/playable/kaiser-getup-release-validation.json.

Kaiser get-up build emulator checks: KO and TKO transitions pass, with stable
1,820-cycle scanlines, no SD reads during celebration and 92-byte measured
TKO stack margin. No physical hardware validation was performed.


Live-input combo opener regression (2026-10-14):
- The first successful hit into an opening ($4A nonzero, $4B still zero)
  incorrectly selected ordinary recovery and waited on the opponent's FF.
  Mac locked with $51=$83 while the opponent remained in its combo stun loop.
  Previous tests directly injected later hits and missed the input lock.
- Use the live opening for Mac's free combo return; retain $4B's separate
  role in selecting follow-up damage. The ROM $8319 sequence gives return
  lengths 10/9/14/14 for left body/right body/left head/right head during an
  opening, versus 17/19/21/21 with no opening. Ordinary hit recovery still
  uses its existing both-fighter completion handshake.
- test_combo_openers.py checks all four opener types across thirteen standard
  combo opponents, actual input-driven follow-ups across Joe/Kaiser/Honda/Don I,
  and eight original-ROM recovery paths. Hippo's special opening is unchanged.
- Cartridge input test starts a stun opening then lands four alternating head
  punches: health 96 -> 91 -> 88 -> 85 -> 82. Scanlines remain 1,820 cycles.
- Kaiser 845-update and Joe 2,040-update aligned TAS regressions still pass.
  Flash is 61,418 bytes (22 free); static RAM remains 3,852 bytes.
  Release evidence: default/playable/combo-opener-release-validation.json.


Kaiser final movement duration (2026-10-14):
- At update 846, move-to-target opcode A reached the destination and the port
  immediately dispatched the branch target, dropping the final four-update
  pose. Native OppBigMove ($C61E) stores the duration in $92; $C640..$C645
  stores the target PC and returns rather than dispatching it immediately.
- HandlerA now returns WAIT at the destination. Kaiser retains pose $C4 over
  846..849 and changes to $08 at 850. This is a shared interpreter correction,
  not an opponent-specific delay or artwork change.
- The aligned host regression now passes through 859, including the fall/rise
  script timer, position, coordinates and handshake bytes. Opponent pose
  matches through 881. Next differences remain get-up health at 860 (native
  48, port 0), walk-in pose at 882, and clock at 927.
- Joe's 2,040-update replay and the live combo-opener regression (52 opener
  returns, twelve input-driven follow-up hits and eight ROM checks) pass.
  Whole-cartridge TAS parity and title/menu RNG continuity remain unverified.
- Release evidence: default/playable/kaiser-movement-release-validation.json.

Movement-fix cartridge checks: four consecutive input-driven head punches and
TKO celebration pass, with 1,820-cycle scanlines and 92-byte TKO stack margin.
Flash remains 61,418 bytes (22 free); static SRAM remains 3,852 bytes.


Kaiser get-up health timing (2026-10-15):
- Native $9D16 starts an eight-field wait on update 852 after the rise
  handshake clears at 851, then invokes $84C4 ($039E -> $0398) at 860.
  The port previously restored health only after the walk-in completed.
- Move the existing refill into the center-wait phase, nine updates after
  the rise handshake. Clock, count lock and animation continue as before;
  the later handoff no longer refills a second time. No match-specific
  update number or extra state is used in game logic.
- Kaiser now matches compared gameplay fields through 881 and health through
  965. Assert zero health at 859, 48 at 860, and count/clock locks through 881.
  Next mismatch remains walk-in pose at 882; later clock and hit damage differ.
- Joe 2,040 updates and all combo-opener tests pass. These remain host TAS
  replays aligned once at entry, not full-cartridge TAS parity. The existing
  port health helper updates current/display mirrors immediately; the native
  health-bar update begins on the following field, which is not claimed exact.
- Built flash: 61,312 bytes (128 free), static RAM 3,852 bytes. Moving the
  existing call changed compiler optimization; no assets were removed.
  Evidence: default/playable/kaiser-health-release-validation.json.


Kaiser walk-in handshake (2026-10-15):
- The shared recovery center wait released the opponent two updates late and
  used $BB=5 instead of the native $9D49 write of $BB=1. Use a 28-update wait;
  keep the health refill nine updates into that wait (timer 19), so the
  previous update-860 correction is preserved.
- In the aligned Kaiser replay, $BB becomes 1 at 879, clears at 881, and the
  walk-in pose $80 starts at 882. Script PC, duration, pose and coordinates
  match the native reference through 947. Compared gameplay fields including
  clock subcounters match through 925; later clock and pose differences remain.
- Regression coverage checks the entire return stream, not just pose 882.
  These are host replays seeded once at entry; full-cartridge TAS parity and
  title/menu RNG continuity remain unverified.

Walk-in release checks: Joe 2,040 updates, all combo-opener checks, cartridge
get-up refill, live combo inputs and pause menu pass. Raster remains 1,820
cycles. Flash is unchanged at 61,434 bytes (6 free), static SRAM 3,852 bytes.
No physical hardware validation. Evidence:
default/playable/kaiser-walkin-release-validation.json.


Kaiser clock resumption (2026-10-15):
- The port held the round clock until the opponent return stream completed.
  Native Mac script $9D54 runs eleven four-update walk steps and a two-update
  wait after releasing $BB. It clears $05 at $9D62, then enables the clock at
  $9D65 on the next update. Kaiser therefore clears the fall latch at 924,
  releases time at 925, and first increments the fractional clock at 926.
- Track this fixed Mac sequence with the existing recovery timer. Tick the
  clock according to its enable/pause flags even while the opponent is still
  returning. Keep the opponent animation/combat handoff separate.
- The entry-aligned host TAS now matches compared gameplay fields through
  947 and clock seconds plus both fractional bytes through all 1,000 checked
  updates. The next opponent pose difference is 948; hit damage differs at
  966. Full-cartridge TAS and title/menu RNG continuity remain unverified.
- Shared get-up bookkeeping preserves both Mac and opponent completion paths
  while reducing duplicate flash code. No assets or audio are removed.

Clock release checks: Joe 2,040 updates, all combo-opener checks, cartridge
clock resumption, health refill, live combos and pause menu pass. Raster remains
1,820 cycles. Removing initialization duplicated by StartRound and sharing
recovery cleanup allows flash to fall to 61,416 bytes (24 free); static SRAM
remains 3,852 bytes. No physical hardware validation. Evidence:
default/playable/kaiser-clock-release-validation.json.


Kaiser get-up idle dispatch (2026-10-15):
- On update 948 the count path advances the opponent stream to its completed
  state. Unlocking normal logic then dispatched the opponent a second time,
  replacing the final $82 pose with the idle $C0 pose one update too early.
- Skip the normal opponent/profile pass only on the opponent-get-up handoff.
  The existing completion handshake still requests idle for both fighters;
  native $B651 runs after the single opponent animation pass, so idle starts
  on the following update. No opponent-specific update number is used.
- Compared gameplay fields and the return stream now match through 949;
  explicit checks preserve $82 / idle request at 948 and $C0 / timer 6 at 949.
  Clock remains matched through 1,000 updates. The next opponent state/pose
  mismatch is 950, involving the post-get-up attack pattern. These are host
  TAS replays seeded once at entry, not full-cartridge TAS parity.

Idle-handoff release checks: Joe 2,040 updates, all combo-opener checks,
cartridge recovery clock, live combos and pause menu pass. Raster remains
1,820 cycles. Flash is 61,420 bytes (20 free), static SRAM 3,852 bytes.
No physical hardware validation. Evidence:
default/playable/kaiser-idle-handoff-release-validation.json.


Kaiser post-knockdown pattern (2026-10-15):
- Opponent get-up selected the normal pattern ($36=0 / $37=$80), but native
  $B112..$B12B selects post-knockdown set 1 when $36 bit 0 is set. Restore
  $36=1 at opponent get-up. Mac get-up retains its separate set-7 selector.
- Kaiser now loads $93C1 at update 949 and remains idle at 950, rather than
  dispatching the normal-pattern attack. The damage at 966 also matches (46).
- Compared gameplay fields match through 1033, opponent animation stream and
  coordinates through 1034, health through 1087, and fractional clock through
  1088. Next compared gameplay discrepancy is at 1034; pose differs at 1035.
  Pattern offset and Mac internal timing are not claimed exact. This remains
  an entry-aligned host TAS replay, with RNG seeded once, not cartridge TAS parity.

Post-knockdown-pattern release checks: Joe 2,040 updates, combo-opener tests,
cartridge action-set selection, live combos and pause menu pass. Raster remains
1,820 cycles. Flash is unchanged at 61,420 bytes (20 free), static SRAM 3,852
bytes. No physical hardware validation. Evidence:
default/playable/kaiser-getup-pattern-release-validation.json.


Kaiser missing-star recovery at 1034 (2026-10-15):
- Native emulator trace at frame 5879/update 1010 shows $18=9C after RNG
  generation, 13 after the crowd address choice, and C2 after the $910B star
  check. The port omitted the crowd draw and the reward routine's RNG rotation.
- Retain the normal $8CD8 RNG cadence as four pause bytes and store the captured entrance phase in reserved fighter-header bytes. These live in SPI
  tables. Run its RNG consumption before contact, including through counts.
  Share the three-ROR primitive with guards, star probability and get-up rules;
  preserve the no-roll paths for a guaranteed award, pending award or no stars.
- The second star queues at 1010, holds completed reactions through 1043,
  and is credited at 1044. Compared Kaiser combat fields and opponent stream
  now match through 1044. Next state discrepancy: 1045; pose: 1047.
- Scope: diagnostic replay seeds RNG and crowd timer/offset ONCE at entry.
  NES PPU sprite-upload contention can stall crowd bytecode; this port still
  omits those hardware stalls, and crowd phase/full RNG is not claimed exact.
  No update-number special cases or per-update outcome corrections were added.
- All 4096 star chance/seed combinations match ROM $910B. Joe's 2040-update
  regression, combo tests, and cartridge star hold, get-up pattern/clock,
  live combos and pause pass; raster remains 1820 cycles. New packaging check
  validates the crowd pause table and entry-header phase in all 14 packages.
- Flash savings use fixed zero-page access and shared AVR rotate operations;
  no frames/audio removed. Flash 61426 (14 free), SRAM 3852, minimum
  resident SPI headroom 214. No physical-hardware verification.
Evidence: default/playable/kaiser-star-rng-release-validation.json and
build/fidelity-reference/kaiser-star-rng/trace.txt.


Kaiser early uppercut reaction at 1045 (2026-10-15):
- The port requested $90=$83 immediately when Mac selected his star punch.
  Native Mac script E5 ($8459) posts $99 at offset 34 and the next update's
  $C2F7 guard dispatcher consumes it. Delay the uppercut defense reaction
  until remaining action timer 42 (77 minus 35), rather than Start acceptance.
- Compared Kaiser combat fields and opponent stream/coordinates match through
  1067. Next state/pose discrepancy is 1068, a separate opponent action during
  windup. Later special-KD guard/damage behavior remains to be reconciled.
- test_uppercut_guard_timing.py runs the original Mac script to prove the cue
  offset, then checks no early host reaction and a reaction at offset 35.
  Joe's 2040-update TAS and combo follow-ups pass; rebuilt cartridge combo
  inputs and 1820-cycle scanline checks pass. All 14 resident packages fit.
- Flash 61430 (10 free), static SRAM 3852. No physical-hardware testing.
  Host replay seeds RNG/crowd phase once at entry, not per update; full RNG
  parity and cycle-exact AVR TAS playback are not claimed.
Evidence: default/playable/kaiser-uppercut-cue-release-validation.json.


Packed gameplay RAM assembly (2026-10-26):
- Replace PO_PackedRead/Write address translation with AVR inline assembly.
  Retain the C implementations for host diagnostics. Mapping remains $000..FF,
  $300..3FF and $4D0..5FF; holes read zero and discard writes.
- Keep precise memory operands for the 816-byte RAM object. This allows LTO
  to retain caller register/alias information without a broad memory clobber.
  No call-saved registers or r1 are modified; no interrupt masking is added.
- Exhaustive linked-instruction interpretation compares all 65536 addresses
  at three base pointers, both prior write variants, returned read values,
  actual memory access addresses, invalid-address behavior and AVR ABI.
  589824 comparisons pass. The original ELF is archived in the workspace
  assembly-ram/before.elf; tools/test_packed_ram_assembly.py accepts its path.
- Helper body cycles including RET, excluding the caller's outer CALL:
  zero-page read 34..35 -> 15; page3 41 -> 18; workspace 49 -> 23..26.
  Writes: zero-page 13..14 or 39..40 -> 13; page3 20 or 46 -> 16;
  workspace 30 or 54 -> 21..24. No total-frame speedup estimate claimed.
- Flash 61434 -> 61346, 88 bytes saved, 94 free below bootloader. Static SRAM
  remains 3852. All 14 resident fighter packages pass (minimum SPI free 214).
  Cartridge combo, get-up pattern/clock and pending-star regressions pass;
  raster remains 1820 cycles. No physical-hardware verification.
Evidence: default/playable/packed-ram-assembly-release-validation.json.


Opponent pose decoder assembly (2026-10-26):
- Move the three-plane literal/back-reference expansion and delta restoration
  from prepare() into PlayablePose.s / PO_DecodePose. It writes only SPI
  descriptor fields 0..2 of each six-byte command; Mac executable fields
  3..5 remain untouched. Caller retries after a changed po_epoch.
- Read token headers before checking epoch, so a video IRQ clearing po_lines
  cannot turn a latched zero-length literal into an out-of-bounds copy. An
  IRQ during a copy leaves a bounded partial result; the next check aborts.
  Overlapping references and modulo-256 deltas retain their original behavior.
- PO_DecodePose saves Y and preserves call-saved registers and r1. The new
  routine needs no additional static SRAM or interrupt masking.
- Linked-instruction tests pass 458 resident poses, 18 boundary cases, and
  818 instruction-boundary IRQ injections including epoch wraparound. Invalid
  access or modification of executable fields fails the test. This check now
  runs before cartridge publication; --compare-c builds the preserved C
  fixture for a reproducible isolated cycle comparison.
- Across those poses: C 6437448 cycles, assembly 4457334, a 30.76% reduction
  for the isolated decoder function (includes prologue/epilogue/RET, excludes
  caller CALL and SPI reads). This is not a whole-frame speedup measurement.
- Flash 61346 -> 61248, saving 98 bytes; 192 free below bootloader. SRAM 3852.
  Combined with the packed-RAM helpers, 186 bytes saved from 61434.
- All 14 fighters pass live input/animation, no-fight-SD-read and 1820-cycle
  raster checks. All resident packages fit; no physical-hardware testing.
Evidence: default/playable/pose-assembly-release-validation.json.


Opponent command publication assembly (2026-10-26):
- Move top clipping and backwards command placement from prepare() into
  PlayablePublish.s / PO_PublishOpponent. Clip raw rows upward first so that
  backwards placement cannot overwrite an unread source when top < 81.
- Compute the source row pointer once and walk it by six bytes. Retain the
  original blank descriptor, signed X addition, and packed SPI bank bit.
  Write only opponent fields 0..2; preserve executable fields 3..5 throughout.
  No interrupt masking or static SRAM is added; Y/r16/r17/r1 obey the AVR ABI.
- 3295 linked-instruction placement cases pass, covering 458 real poses at
  multiple top positions, all 152 height values (including zero as an edge
  case), signed screen bounds, packed X/bank flags, and randomized descriptors.
  An independent snapshot-based reference checks in-place overlap behavior;
  the preserved C implementation agrees on 194 benchmark samples.
- Sampled isolated cycles: C 1713907, assembly 864447 (49.56% fewer).
  This includes each isolated function's entry/exit and excludes outer CALL;
  it is not a total-frame speedup measurement. The placement regression is
  now mandatory before publishing a cartridge.
- Flash 61248 -> 61190, saving 58 bytes; 250 free below bootloader. SRAM 3852.
  Combined with the prior RAM/decoder passes, 244 bytes saved from 61434.
- Decoder IRQ/pose checks and all 14 resident packages still pass. Live tests
  cover each fighter's animation/input, no SD reads during fighting, 1820-cycle
  scanlines and stack watermark. Reuse the real pause/title flow between
  fighters with --reuse-title to avoid replaying the opening for every test.
  No physical hardware verification.
Evidence: default/playable/publish-assembly-release-validation.json.


Inline audio decoding assembly (2026-10-26):
- Replace the crowd PCM nibble loop and 14-field sparse music update with
  AVR inline assembly in PlayableAudio.c. Keep non-AVR C references. Exact
  source/destination memory operands avoid broad clobbers of other audio state.
  Export zero-byte begin/end symbols so tests interpret the actual linked
  inline blocks with the compiler's allocated registers, not a duplicate routine.
- The caller supplies only nonempty 1..30-sample crowd chunks; the odd-nibble
  start, quantization ((nibble&15)<<2)-32, and 76-byte ring wrap are unchanged.
  Sparse control updates consume one byte per selected bit among the first 14;
  upper mask bits remain ignored. Position advancement still uses the final p.
- 5072 linked PCM cases cover every cursor, both nibble starts, every packed
  byte and counts 1..30. All 65536 music masks match an independent reference.
  Source guards, preserved registers, unchanged ring slots and write bounds pass.
  The instruction regression is now required before cartridge publication.
- A C-loop reference compiled -Os takes 88/1082 cycles at counts 2/30;
  the linked inline block takes 40/614. Subtracting the fixed setup costs
  gives 35.5 -> 20.5 cycles per additional PCM sample for this no-wrap case.
  This is not a whole-frame speedup measurement.
- Live count-out/victory playback matches 912 PCM ring bytes and the offline
  music state at 12 checkpoints. Crowd mode, no SD reads during celebration,
  result transition and 1820-cycle scanlines pass. Atomic control publication
  remains 113 cycles; no additional interrupt masking or static SRAM is added.
- Flash 61190 -> 61174, saving 16 bytes; 266 free below bootloader. SRAM 3852.
  Earlier Mac assembly prototypes increased total flash and were discarded;
  playable_runtime.inc remains byte-for-byte identical to the pre-pass version.
  All resident packages and prior pose/placement regressions pass. No hardware test.
Evidence: default/playable/audio-assembly-release-validation.json and workspace
assembly-audio/pcm-reference.c plus pcm-cycle-benchmark.json.

Referee trails, star sound and Honda reaction art (2026-10-26):
- Referee walk poses 54..60 write through buffer column 207, but the rolling
  clear stopped at 199. Extend clearing through 207 by moving sixteen clears
  into the next-row preparation slots. Border output uses r11 directly to
  recover those slots; scanout remains 1519 cycles with six-clock pixels.
  Linked blitter checks cover 75,369 writes, including 1,417 formerly missed.
- Remove the star-count-increase sound fallback. The original pending-star
  animation already requests the sound at update 4; the fallback repeated it
  when the star was credited at update 21. Keep the native request and timing.
- Honda's interpreter continued running while missing atlas selectors retained
  the previous visible pose. Extract original selectors 1A, C8 and CA for the
  final uppercut and pending-star hurt/shimmer sequence. A replay of 2400
  updates for each Honda fight has no missing selectors; the original NES
  interpreter agrees with the first pending-star reaction branch.
- Retain sixteen bytes before the shared Mac row code so existing row pointer
  addresses stay stable. Otherwise compressed pointer planes push Sandman's
  resident package across a history-page boundary. All fourteen resident
  packages fit; minimum SPI headroom remains 214 bytes.
- Flash is 61,278 bytes, leaving 162 below the bootloader; static SRAM is 3852.
  No physical hardware test or additional whole-fight TAS parity is claimed.
Evidence: default/playable/referee-star-honda-release-validation.json.
