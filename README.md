# PunchOutUze

See the [development handoff](HANDOFF.md) for the Linux build and validation workflow.



Uzebox gameplay conversion of *Mike Tyson's Punch-Out!!*, with SPI RAM graphics
and the Zelda3 2A03 mixer.



This is not an emulator and does not include the ROM. The playable conversion
has video and audio; its gameplay and presentation are still being compared
with the NES original. See [current status and remaining work](docs/current_status.txt).



## Playable fight integration

`make` or `make -C default` stages `default/training-runtime/PUNCHOUT.UZE`.
Use `make -C default playable-rebuild` when the base gameplay cache needs rebuilding.
The published cartridge is `default/PUNCHOUT.UZE`. Copy only that file to the SD
card and keep its filename. The build uses packrom to attach the sector directory
and assets after the padded 60 KiB application area.

The port has controller-driven fights against all 14 opponents, a live HUD,
knockdowns/getups, rounds and results.
The playable build now uses 256 KiB SPI RAM and draws opponents over the lower
crowd band (lines 48-79), using their resident fight atlas. Little Mac remains
in the lower ring renderer. The older 128 KiB build remains available for comparison.
SPI RAM holds the active opponent's graphics, fight tables and three in-bout music
streams. Zelda3's 2A03 mixer supplies audio; note/envelope processing runs offline.
The current build includes native KO/TKO/decision-win/loss result cards,
round-two/round-three coaching, scrolling round cards and ring entrances for
all 14 fighters, plus the timed 12-page ending. Non-fight scenes share SPI RAM
workspace while the fight is paused. The exact published flash/SRAM totals and cartridge hashes
are in [the release budget](default/crowd-playable/budget.json). All original
uppercut poses are included. The fight and entrance HUD is 16 pixels tall;
the editable source is [fight-hud.png](assets/hud/fight-hud.png).
First-round fight resources are prepared before the entrance plays, so the
256 KiB first-round path does not decompress the fight at the handoff.
Later-round entrances also retain the fight in SPI RAM and make no SD reads
during playback or at the final handoff. Crowd tables also remain resident;
their display buffers are prepared during the entrance so fighting resumes
at the native deadline without an extra hold or blank handoff field.
Captured entrances are still
included; replacing them with native animation is a separate next step.
Cold crowd compositions can take several fields; the preceding completed
image stays visible until a new strip is ready.
Body descriptor updates start at a fresh vertical blank even when crowd
composition spans fields. Crowd palette profiles preserve the referee's
KO/TKO and GET UP! colors, including both packed-pixel lookup orders.

The playable builders now use the game-local [kernel](kernel/README.md).
Its assembly controller reader clocks only the first eight SNES bits, on both
ports. **B keeps its punch; Y replaces A for the other punch.** Start, Select,
and D-pad controls are unchanged. B+Y+Select+Start retains the reset shortcut.
The normal read takes 311 cycles instead of 679, with the stock latch/clock
waits preserved. The complete change saves 70 flash bytes and one SRAM byte;
SPI allocation is unchanged. All 65,536 pairs of eight-bit pad states and 512
cached reads pass the linked assembly test. Stock kernel files used by other
games are untouched; the fork's source hashes are recorded locally.

Mac's fatal-hit entry now retains the native punch-specific reaction, including
when a blocked punch drains his remaining health. The opponent completes its
current strike before requesting the original retreat script, instead of
immediately switching to idle. The round clock is held during the count;
hearts and stars reset on the update after the fatal contact, and exhaustion
is cleared. The shared hit path keeps this change to 50 additional flash bytes,
with no additional static SRAM or SPI allocation.

`tools/test_mac_fatal_entry.py` compares neutral and held-guard one-health
entries across all 14 fights. Twenty-six cases match through 96 updates after
the fatal hit. Two Don Flamenco I cases encounter unchanged AI differences
before contact and do not count as verified fatal sequences. Supply a frozen
host build with `--baseline` to audit these pre-contact failures. Get-up timing
and Mac's side-specific fall artwork still need further work; this is not a
claim of complete knockdown parity.

The fatal-entry pass's 420-case regression sweep has no earlier divergence: 34 cases extend their
matching prefixes, adding 15,816 verified gameplay updates. Of the 420 bounded
replays, 124 complete and 296 still reach a known discrepancy. The normal AVR
cartridge also matches the 536-update Kaiser fatal-entry replay and the
256-update uppercut/clock regression. Reports are under `build/mac-fatal/` and
`build/state-fuzz/mac-fatal/`.

Get-up presses now use the original two-poll button latches, retaining the
held-button bit across count updates. A short tap is ignored and a held button
counts once; it must be released for two polls before it can count again.
This corrects the early refill at Kaiser update 537: the refill request now
occurs at update 538 in both copies. `tools/test_mac_getup_input.py` compares
seven bounded tap/hold/alternation cases against the ROM. The normal AVR
cartridge at that stage matched the saved Kaiser replay through update 569;
the stand-up handoff at update 570 is addressed below. Meter decay and
earlier referee/input sequencing remain provisional. Reports are under
`build/mac-getup/` and `build/state-fuzz/mac-getup/`. This change adds 28 flash
bytes, with static SRAM and SPI allocation unchanged.
Its 420-case regression sweep has no earlier mismatch; 13 cases extend their
matching prefixes by 347 updates in total. There are still 296 divergent cases.

Mac now stays locked through the completed count gesture, health restoration,
opponent approach and walk-in before control returns. The recovery timer waits
for the opponent's actual retreat handshake; the earlier refill/count policy is
preserved rather than changing its unresolved behavior. Kaiser health returns
at update 612 and the scripts hand back control at 732, matching the ROM.
The normal AVR cartridge matches 768 updates, including the sampled walk poses;
a focused host replay matches 900. Three other mash offsets encounter unchanged
pre-recovery differences, explicitly recorded rather than counted as matches.
The 420-case sweep has no earlier mismatch: ten cases extend by 572 updates,
126 bounded replays finish, and 294 still encounter a discrepancy. Resolving
constant RAM addresses at compile time saves enough flash to include the new
sequence and finish 52 bytes below the previous build. Static SRAM and SPI
allocation are unchanged. Reports: `build/mac-standup/` and
`build/state-fuzz/mac-handoff/`.

Mac recovery now follows the original pending-pose input handling, progress
decay and native-count refill selection. Four Kaiser streams with different
mash start times match all 900 updates, fixing the previous differences at
430, 546 and 586. Three formerly failing streams also pass in the normal AVR
cartridge, alongside Kaiser/Hippo recovery and uppercut checks. The compact
input routine matches 23,296 ROM boundary cases and 3,600 full-NMI samples.
All 420 saved regression prefixes are preserved; nine extend by 1,796 updates,
with 134 bounded-complete cases and 286 still divergent. Fixed-address referee
RAM accesses recover 144 flash bytes from the initial implementation, leaving
a net cost of six bytes and no increase in SRAM or SPI allocation. Count/referee
art and count-out timing remain separate work. Reports: `build/getup-input/`
and `build/state-fuzz/getup-input-final/`.

The recovery polling boundary now follows both original fall scripts: the
first opponent-retreat check occurs at fall age 78, and the stand-up timer
tracks the first native count 116 updates after that check succeeds. This replaces the previous fixed
120-update delay after retreat. Eighteen direct-ROM script cases cover both
fall directions around that boundary. Hippo, Flamenco II, Super Macho Man and
Tyson now complete their saved 768-update recovery replays; Tiger advances to
686 and Honda II to 765 before the next difference. All 420 regression cases
retain their prior matching prefixes; six extend by 947 updates, bringing the
bounded-complete total to 130, with 290 still divergent. Normal AVR replays
verify Hippo and Kaiser for 768 updates each and the 256-update uppercut case.
The fix saves another 10 flash bytes, with SRAM and SPI allocation unchanged.
Reports: `build/mac-poll/` and `build/state-fuzz/mac-poll/`. The early-mashing trace in `build/mac-mash/queue-follow-up.txt` informed the
subsequent input fix described above.

Nonfatal blocks now use the original six-update recoil pose and four-update
return, followed by the paired recovery handoff. Contact uses the live guard
defense, including its last frame, and the last-heart block applies the original
exhausted damage. Clean incoming hits queue star loss for the next update.
`tools/test_block_recovery.py` compares 28 normal-damage cases (3,820 updates)
against the ROM. `tools/test_block_art.py` verifies the composed recoil return
pixels, preserves all 98 existing poses, and checks descriptors in all 14 fight
packages. The return pose adds no pixel-row code or SPI allocation; its extra
descriptors use existing padding. Shipping fight packages include it separately
so the tightly packed captured intro resources retain their original layout.

Day/night training now composites Doc and Mac over independently scrolling
scenery and pavement. Its 160-line viewport retains every character pixel and
individual pose, runs at about 10 fps, and needs an 89 KiB SPI address span.
The two scene assets use 62.5/59 KiB, saving 59.5 KiB of SD data in total. Water
scrolling accelerates toward the viewer while the posts retain foreground speed. See
[runtime scene design and validation](docs/training_runtime.md).

Attack fuzzing runs identical NES-button streams through original-ROM gameplay
and a host build of the port. It acknowledges incoming hits as misses before
damage/reaction in both test copies, aligns entry state once, and saves the
first divergent update plus a replay prefix under `build/attack-fuzz`.
`python -B tools/fuzz_fight_reactions.py --forever --frames 512` cycles all
14 opponents until interrupted. Use `--matches 0 --seeds 1 --seed 0x504f0000`
for a bounded reproduction. The reference runner is checked against recorded
NesHawk updates by `tools/test_nes_fight_reference.py`; it models gameplay,
not NES PPU/APU cycle timing. State mismatches remain visible in campaign JSON.

For actual AVR/API replays, build the separate invincible diagnostic cartridge
with `python -B tools/build_crowd_playable.py --stage-fuzz --invincible-test --legacy-training`,
then run `python -B tools/fuzz_fight_reactions_avr.py --match 0 --frames 194`.
Its breakpoints advance one input per logical update, excluding SD/intro stalls.
This test cartridge is confined to `default/attack-fuzz-playable` and cannot
be published as the normal release. The normal build keeps damage and hit stun.
The first campaign found a held follow-up discarded during recovery; normal
play now preserves that press through the neutral handoff. Guard requests now
use the original next-update consumption order, fixing Joe's update-21 pose.
Blocked/missed normal punches use their original recovery durations rather than
the shorter landed-punch return. Idle guard-height changes also restore the
original head/body defense rows, so Joe blocks the body punch at update 203.
`tools/test_idle_guard.py` checks both C and SPI implementations against 512 ROM
guard-loader cases. `tools/test_guard_recovery.py` checks four Joe/Kaiser
prefixes totaling 3,072 updates. Both Joe and Kaiser seeds match through the
768-update test limit.
A glove block now clears the old guard-delay timer and pending
star animation, matching ROM `$829B/$829E`. This prevents Kaiser's attack from
being incorrectly replaced by a guard at update 195. `tools/test_guard_delay.py`
checks all guard timing fields and the pending-star timer through 276 updates.
The combo contact path now latches when Mac starts his punch, matching the
original `$5B` flag. An opening created during windup retains normal first-hit
damage and does not consume a follow-up hit. This fixes Kaiser's update-277
damage difference; `tools/test_combo_contact_latch.py` checks the timer/count
prefix through 277 and damage through 401. A later timer difference after a
blocked punch remains in the diagnostic trace.
Mac's recovery now returns after posting the neutral script, preserving the
following initialization update before accepting a buffered punch. This fixes
Kaiser's update-402 mismatch without discarding the held follow-up. The focused
`tools/test_recovery_handoff.py` checks the original 402/403/404 handoff.
The `$B564/$B575` handoff now distinguishes opponent `$91=$82` (release Mac
alone) from `$83` (release both fighters), waiting for Mac's own `$51=$83` in
either case. Normal non-combo hits and glove blocks restore both `$8550` wait
flags so a stale opponent completion cannot release Mac early. This fixes
Flamenco's update-37 block recovery. `tools/test_mac_only_handoff.py` checks
2,016 original-ROM updates across both Flamenco seeds and Kaiser, including
the still-active opponent stream and Kaiser's paired wait at updates 638–647.
The Mac-only handoff extended five roster cases without earlier primary
divergences. Flamenco's exhaustion handoffs at updates 497/753 now select
`$82` and initialize state two. `$BC` retains its original "has hearts" meaning
through punches; the adapter's `last_can_punch` field owns animation readiness.
Losing the final heart queues opponent pattern four (`$8488`) instead of leaving
the old idle pattern. Both Flamenco seeds now match through the 1,024-update
test limit. `tools/test_exhausted_neutral.py` checks 2,048 updates, including
the exhaustion flag, final-heart request, and opponent response.
Caching the neutral/recovery zero-page accesses and removing obsolete pending
input stores saves 30 flash bytes overall despite the added exhaustion logic.
The updated AVR replay matches Flamenco through all 1,024 updates, including
eleven incoming contacts suppressed in each test copy. Normal builds retain
damage and hit reactions. The roster comparison has no earlier divergences.
The diagnostic AVR replay matches the 496-update Flamenco prefix, with five
incoming contacts suppressed in each copy. AVR entry alignment seeds both
current and queued heart digits, matching the host harness for ten-heart bouts.
The `$8288` insufficient-strength result now preserves hearts when a positive
non-glove defense absorbs a punch. Glove blocks and evasions still cost a heart.
`tools/test_armored_miss.py` checks Kaiser's update 150 (strength five against
defense six, retaining eighteen hearts) and its 768-update combat prefix.
The second-seed AVR replay also matches 768 updates, with four incoming contacts
suppressed in each copy. Roster replays use a separate entry snapshot per case
so concurrent host checks cannot replace another fighter's starting state.
Punch buttons now use the original `$B001` polling groups as well as the D-pad.
A consumed button requires two released polls before another press can arm it.
This rejects Joe's one-update release/repress at updates 500/502 while retaining
pending held punches through recovery. `tools/test_button_polls.py` compares
18,432 group transitions with the ROM; `tools/test_punch_release.py` checks the
768-update combat prefix and the live B-button history around the handoff.
The second-seed Joe AVR replay also matches all 768 updates. Polling accesses
zero-page bytes directly, whose offsets are identical in the packed layout.
Remaining guard/pose and damage
differences are saved in campaign JSON, not waived. Heart comparisons use the
queued target while preserving the native one-update HUD lag in detailed traces.
The SPI-enabled AVR replay also matches Joe through 512 updates. Its 900-update
idle Kaiser replay matches the NES with nine incoming contacts suppressed in
each test copy, with no damage or hit reactions.
The updated Kaiser attack replay matches 768 logical AVR/NES updates, with two
incoming contacts suppressed in each copy. The 28-case roster comparison has
no earlier primary divergences, and also extends Sandman's second seed to the
384-update test limit.
The release now enables the SPI frame-gate interpreter by default, retaining C
as the differential reference. `--native-fight-vm` selects the comparison build;
both implementations are checked across 400,000 randomized transitions.
Clean asset builds also retain Honda 2's pending-star reaction poses `$C8/$CA`.
Resident match metadata contains the active selection and Joe fallback; debug
cycling is absent from the cartridge and its table is omitted from fight RAM.
Startup scan prefixes, active scheduler rows and active frame bindings retain
their original bytes; unused tails are omitted. Shared animation streams remain
complete. This also keeps Sandman's captured entrance within its RAM boundary.

State-oriented fuzzing is available through `tools/fuzz_fight_states.py`.
The 420-case baseline covers all fourteen fighters with two seeds, mortal and
invulnerable test modes, held/tapped defenses, mixed punches, uppercuts,
exhaustion, low health, and near-bell entry. It compared 58,499 logical updates;
398 cases reached a first difference and 22 reached their bounded test limit.
These failures share common paths and are not 398 independent bugs. Each case
saves its initial state, exact inputs, hashes, and first divergent update without
resynchronizing. See `build/state-fuzz/summary.json` for the current triage.
Mac get-up and next-round transitions remain unverified because earlier
differences stop those comparisons. This is a gameplay comparison against the
original ROM, not a visual/audio or cycle-exact validation.

Run a fresh matrix with `python -B tools/fuzz_fight_states.py --output
build/state-fuzz/new-run --workers 4 --seeds 2 --frames 768` (on one line).
Use `--resume` to continue matching saved cases. Replay a saved case with
`--replay build/state-fuzz/broad-baseline/<case>.json --output
build/state-fuzz/recheck`; keep the baseline directory intact.
Simultaneous pending punches now select A before B, matching the ROM while
preserving the pending B press. Of 84 affected mixed-input replays, 21 now match
longer and none fail earlier; all still eventually encounter other differences.
The corrected AVR build also matches the previously failing 208-update Joe
mixed-input prefix. Held-defense recovery, incoming-hit heart loss/reactions,
uppercut responses, and knockdown handoffs remain priorities.

The incoming-hit path now removes three hearts, retains the ROM's low-heart
decimal underflow until the next update, and selects the ordinary side-specific
hurt request with its 39-update paired recovery instead of a generic 24-update
reaction. A landed opponent punch also restores four HP below its profile cap.
The updated 420-case campaign extends 71 matching prefixes by 9,899 updates
without an earlier divergence. Kaiser matches all 768 updates with normal
damage enabled, including eight hits and exhaustion, in both host and AVR
replays. This does not verify every special hurt branch or Mac's fatal-hit
handoff. That checkpoint retained held-defense, block-recoil, uppercut and
later-transition failures. `tools/test_incoming_hearts.py` checks decimal heart loss
against the ROM in both native and packed RAM layouts; the new
`tools/fuzz_fight_states_avr.py --case <saved-case.json> --frames 768
--expect-match` replays fresh mortal cases through the normal cartridge.
The normal build still passes the original 2,040-update TAS regression.
Gameplay mirror reads now translate the contiguous RAM page once, and match
selection is published at initialization; these changes recovered 226 flash
bytes. Randomized native/packed mirror checks and roster metadata checks cover
that optimization.

Normal lateral dodges now retain the NES's asymmetric return timing (34/35
updates after dispatch, plus one when exhausted), qualified opposite/Up return
branches, and vulnerable startup/tail intervals. Guard waits for two neutral
D-pad polls, discards pending punch buttons, and permits a second Down only
after its script has observed release. Sixty focused input streams compare
4,730 updates of Mac state, script lock, guard mode, both incoming defenses,
and input histories against the ROM. These checks suppress incoming damage in
both test copies; the separate normal AVR replay can include the same fields
with `--defense-fields`. The roster campaign retains remaining discrepancies.
Constant gameplay RAM accesses now fold to direct mapped loads/stores, saving
660 bytes versus the same defense build with general address translation.
`tools/test_gameplay_accessors.py` checks 1,310,720 address/size combinations
across native and packed layouts, including invalid regions and buffer bounds.
Campaigns record their compiled source hash and reject source changes during
replay. Rendered Mac artwork and special recovery branches still require
separate verification.

The subsequent block/recovery pass extends 41 of the same 420 cases by 9,776
matching updates without an earlier divergence. It totals 135,180 matching
updates: 104 cases reach the 768-update limit, while 316 retain a first mismatch.
All 35 observed block-contact cases now include a matching block prefix.
The normal cartridge passes 768-update Kaiser guard and Joe defense replays,
the original TAS regression, and nine artifact checks. An older player test
still fails because it taps punch during entry initialization; the saved prior
core fails identically. Current input-driven combo tests pass. See
`build/state-fuzz/summary.json` for the remaining discrepancies and evidence.

Head punches now retain the native `$6B` latch so a held direction can start
when recovery ends, including Joe's former update-608 discrepancy. Ready input
dispatch checks A, B, and usable Start before directions; exhausted Mac consumes
the first pending punch event, while Start without stars remains pending and
allows a direction. The dispatcher matches 8,192 ROM cases in both native and
packed RAM layouts. Forty-eight full input/recovery scenarios match for 120
updates each; four additional star scenarios retain opponent-response failures.
These are recorded by `tools/test_input_handoff.py`, not waived as passes.
Across the same 420 roster cases, this pass extends 24 matching prefixes by
6,886 updates without an earlier divergence. There are 142,066 matching updates;
111 cases reach the 768-update limit and 309 retain a first mismatch. Normal AVR
replays match all 768 updates for Joe's counter stream and Kaiser's held guard,
including the latch, script lock, input histories, and incoming defense bytes.

Uppercuts now use the ROM's response budget and special-knockdown branches.
Each bout initializes that budget from the original fighter profile, after the
profile is loaded. All 14 host initializers and packaged SPI initializers are
checked against native bout-entry RAM without preloading the expected budget.
Reaching three stars refills an empty budget from the opponent profile; each
uppercut spends one use. Contact uses strength 15 plus the profile damage bonus,
the appropriate special knockout, the uppercut reaction script, and a paired
recovery wait. `tools/test_uppercut_rules.py` compares 2,144 helper cases with
the original ROM. All 52 input/recovery sequences now pass (6,240 updates),
including the four former uppercut failures. Joe's repeated-uppercut stream
also matches 768 updates in the normal AVR cartridge, including the budget.
The replay harness checks the real initial budget before applying controlled
star scenarios; fresh fights retain their production initialization. Replaying
the 28 previous uppercut cases with corrected alignment alone left their
failures unchanged. The full 420-case campaign now has 150,447 matching updates,
117 complete bounded passes, and 303 remaining divergent cases. Compared with
the prior input fix, 26 cases extend their matching prefix by 8,381 updates in
total, with no earlier mismatch. The later initialization-only correction was
checked against all 420 frozen host replays, byte for byte through all 322,560
requested updates; the original ROM comparison and that equivalence check are
saved separately under `build/state-fuzz/uppercut-final` and
`build/state-fuzz/uppercut-initialized`. These are gameplay checks, not complete
visual/audio equivalence.
Uppercuts met by a full evasion now retain the paired recovery wait and use the ROM's
37-update return after contact, rather than ending three updates early.
`tools/test_uppercut_sequences.py` passes all eight budget probes (1,024 updates),
including the former zero/last-use failures. `tools/test_uppercut_followups.py`
passes another 24 buffered-input cases (3,072 updates). Full evasions now also
use their distinct descent, sideways drift, and partial-tile return animation.
The 38 return entries reuse existing pixel rows and descriptor runs, consuming
152 bytes within the reserved SPI descriptor space without enlarging it.
The connected-uppercut timing table is run-length encoded with unchanged pose
durations; its final stance also covers a zero-timer paired wait safely.
`tools/test_uppercut_art.py` checks 76 native return frames across Joe and Kaiser
and 272 selector states. The separate `$80` miss now uses the same 37-update
return and clears stale contact defenses while preserving both script locks;
it does not impose the paired wait used by `$81..$FF`. Eighteen controlled
contact probes compare 2,304 updates across Joe/Kaiser and buffered follow-up
punches. Before this fix both `$80` probes returned three updates early.
These probes replace one defense byte at contact in both test copies, rather
than claiming naturally occurring input sequences. The normal AVR replay
supports the same explicit boundary check with `--evasion-defense 128`.
`tools/recheck_state_fuzz.py` checks every saved host stream and reuses a native
result only when all 2,048 RAM bytes match through its complete sampled prefix,
including its first divergent row; changed prefixes trigger a fresh ROM replay.
All 420 prior prefixes remained identical for the nonpaired-evasion change;
`build/state-fuzz/uppercut-nonpaired` records that historical check.

Landed uppercuts now pause the bout clock for the original 31 recovery updates.
Previously the clock kept advancing, making Kaiser start his next timed attack
early at update 179. Both Joe and Kaiser now match their complete 768-update
repeated-uppercut streams, including fractional clock state and normalized time.
`tools/test_uppercut_clock.py` covers eight cases and 2,304 matching updates;
the existing 32 uppercut probes add 4,096 matching updates. Contact cleanup uses
a compact AVR assembly block that saves 18 bytes; `tools/test_contact_cleanup.py`
checks the linked implementation across 1,024 cases, including exact writes and
preserved registers. SPI allocation is unchanged.
The latest 420-case campaign, `build/state-fuzz/uppercut-clock`, reuses 396
unchanged native prefixes and replays 24 changed prefixes against the ROM.
Three cases now complete their bounded runs, adding 1,535 matching updates with
no earlier mismatches. There are still 300 divergent cases; later behavior beyond
each first mismatch remains unverified.

Attack streams now restart and finish correctly, signed movement follows the
ROM commands, dodge outcomes select the original recovery branch, and animation
randomness updates every frame. Incoming damage requires the animation contact marker. Missing
uppercut contact artwork is included. Player punches now use live script defenses,
head/body punches have distinct artwork, successful hits conserve hearts, and dodges
restore exhausted hearts. Neutral alignment and accumulated hit-reaction drift are fixed. Enemy hits now
select the original hand/height reaction scripts, and Mac has 14 original poses
covering punches, windups, dodges, ducking, hurt and down states. Glove blocks now
play the original hand/height reactions, and ROM profile counters award usable stars. Timed ROM profiles now enable the signature attack sequences, including Honda rushes, Tiger teleports, Bull charges and Macho spins. Hippo uses the mouth-hit/shorts-drop/belly-hit sequence. A sprite discard-pointer repair prevents the renderer from corrupting music state. Opponent windups now trigger profile-driven guards and Don's block counter. Hurt/block scripts finish before recovery; Hippo closes his belly opening and stays down after his first knockdown. The build still uses the provisional fight core and simplified
presentation. See [controls, memory budget, limitations and validation](docs/playable_fight.md).
The previous real-time gallery remains available through `make -C default realtime`.

## Real-time SPI opponent gallery

Build the gallery with `make -C default realtime`. Copy **only `default/PUNCHOUT.UZE`** to the SD
root, keeping that filename. All fourteen opponents' resources are embedded
in the file and loaded into 128 KiB SPI RAM at matchup transitions.

The output is 240 x 232, showing original side graphics and each matchup's
background palette. Enemies bounce within the current floor renderer's full
safe range; Mac travels 107 pixels horizontally and 71 vertically. Movement
up to life-bar height remains unfinished because sprites currently render
only below the upper 80 background lines. Start pauses; Select returns to Joe.

The single-file demo is 1,352,192 bytes. See
[controls, renderer limits and validation](docs/realtime_demo.md).

## Previous SD / SPI opponent gallery



Run `make -C default gallery` to build `default/PUNCHOUT-GALLERY.UZE`, the opponent animation test. One UZE program

loads a whole opponent's extracted poses from SD into 128 KiB SPI RAM and cycles through 14

matchups. The enemy slides in both axes and demonstrates a rise/fall motion;

the ring stays fixed and Little Mac continually animates. Positioning currently

supports single-pixel steps in both axes. This bitmap renderer is a correctness

demo, not a gameplay-speed renderer (about 1.3 completed updates/sec in a King

Hippo sample); real-time rendering still requires the scanline/span path. Shared tiles

and two screen buffers fit in at most 114 KiB; loading briefly blanks the screen

only between opponents. Attacks, dodges and hit reactions are included;

the requested all-frame extraction is unfinished. See [setup, controls and extraction limits](docs/sd_spi_gallery.md).



## v110 animated Little Mac and Glass Joe demo



Run `make mac-demo` inside `default/` (or `make -C default mac-demo`) to build a standalone Uzebox

demo from `assets/punchout.nes`. Load `default/PunchOutDemo.uze` in an

emulator or Uzebox bootloader. Both fighters animate; Mac throws left/right

punches. Start pauses/resumes and Select restarts the loop.



The demo uses stock Mode 1 and fits in 27,596 bytes of flash and 1,877 bytes of

static RAM. Emulator tests verify complete frame maps, controls, and 1,820-cycle

scanlines. It is a scripted visual demo; combat and the custom SPI renderer

remain separate work. See [build and validation details](docs/animation_demo_v110.md).



The shared DAC converter now uses the actual Uzebox **BBGGGRRR** port layout.

Rebuild old local pixel assets or run `tools/upgrade_spi_dac_layout.py` once.



## Previous milestone: v109 ROM-backed boxer assets and previews



`make spi-fight-pixels` now builds King Hippo's real graphics from

`assets/punchout.nes`, including a ring/HUD setup background, pixel-bearing SPI

span files, flash-ready background tiles and PNG previews in

`build/fight-assets/king-hippo`. Run `make spi-fight-assets-test` to verify them.

See `docs/spi_video_mode_v109.md` for the asset formats and supported opponents.

The main gameplay scaffold still uses the debug renderer; the standalone v110

animation demo has its own build. The custom video kernel is open.



**Extraction correction:** v109 found that the earlier OAM traces omitted

`$AA6E` geometry initialization, collapsing sprite positions and tile stepping.

It also confirms that six profiles use 8x8 NES sprites, rather than 8x16.

The new builder re-executes the ROM with correct initialization and does not use

the old OAM CSVs as pixel assets. Their 489-state corpus and associated sizing

reports remain historical fixtures, not current full-game graphics proofs.



## Previous experiment: v108 mixed-source SPI instruction harness



v108 adds an experimental generator and instruction test for switching between

flash background pixels and SRAM literal spans at six clocks per pixel while

receiving SPI data. Span positions are specialized at build time; this is not

yet a compact runtime span dispatcher or an installed video mode. The test

covers all single-span positions/lengths up to 64 pixels and every recovered

multi-span shape. See `docs/spi_video_mode_v108.md` and run `make spi-span-test`.



## Previous milestone: v107 tiled-background SPI instruction harness



v107 adds a concrete AVR assembly timing harness for 240 tiled-background

pixels while receiving the v106 worst-case 67-byte SPI scanline. Instruction

simulation checks six-clock pixel spacing, tile-pointer changes, exact SPI

bytes, and immediate blanking across 224 synthetic rows. It leaves 232 clocks

for the remaining line wrapper. Literal-span output and kernel integration are

still open; the executable continues to use the debug display. See

`docs/spi_video_mode_v107.md` and run `make spi-raster-test`.



## Previous design milestone: v103



v103 keeps the v102 fight-core shell and extracted graphics bridge intact, and adds a concrete custom-video feasibility pass. The proposed renderer keeps the ring/HUD as local flash tiles while compiling persistent NES OAM/CHR states into SPI-resident first-eight scanline sprite records; `tools/analyze_spi_video_mode.py` audits all 489 extracted OAM states and the 240x224/6-clock raster budget.



This version still boots directly into the fight-core shell. v102 traces the `$C890` ownership of MMC2 low-pattern FE shadow `$A9` and carries it as persistent runtime graphics state. On the negative-`$A0` renderer path, 397 of the 556 valid selectors explicitly set a bank and 159 keep the previous bank; positive nonzero `$A0` bypasses the record CHR-command stage and always keeps it. Across the v101 ordered corpus, the 939 validated calls resolve to 435 sets and 504 keeps, covering 25 resulting banks (`$05` and `$08-$1F`). High-pattern FE shadow `$69` remains `$1D`. Common Mac/referee/effect composition, elapsed-frame delay expansion, low-pattern CHR asset conversion, ring/HUD reconstruction, and the final Uzebox renderer remain open.



Recent graphics/contact/reward-state passes:



- v102 adds persistent low-pattern FE CHR-bank state to the generated graphics bridge, proves the negative/positive `$A0` path split, and validates 435 set plus 504 keep actions across 939 mapped ordered renderer calls.

- v101 exports 1,412 ordered command dispatches and 489 exact OAM images including reset, validates 939 renderer calls against the complete selector maps, and labels three baseline-state-dependent stream stops without guessing combat RAM.

- v100 extracts all 563 candidate live selector slots, validates 556 through the original `$C890` renderer, compacts 15 profiles into 11 shared maps, and resolves the complete valid selector corpus at runtime while rejecting seven explicit holes.

- v99 generates a 68-entry live selector table and applies it after later graphics-writing commands in an active `$C550` stream, preserving the last proven pose when a selector is unresolved.

- v98 generates and integrates a compact live-fight graphics lookup, distinguishes all 77 proven no-write cases from unknown codes, preserves the prior pose across those dispatches, and exposes the exact state to the runtime/debug renderer.

- v97 bridges 167 proven fight frame bindings through the original `$C550 -> $C890` path, resolves 90 graphics-writing states and 44 unique pose records, and documents the persistent-OAM composition requirement for complete live-fight poses.

- v96 executes the profile `+$00` command tables through the original `$C105` PPU interpreter, exports 942 ordered writes, and composites 11 canonical portrait backgrounds with the v95 OAM overlays.

- v95 expands the presentation profile `+$02` pose tables through the original `$C85C -> $C978/$CC8B/$D176` OAM interpreters, exports 32 pose manifests plus 382 per-sprite rows, and proves these records are OAM overlays that must be combined with the profile background command lists.

- v94 traces `$AC22 -> $AF5B -> $BED9 -> $AF0B`, extracts 15 exact full fight palettes plus both presentation patch variants, and confirms a maximum of 12 distinct fight colors after NES palette masking.

- v93 resolves `$AB90` to the live-fight `05/05/00/1D` MMC2 quartet, verifies 12 fixed setup rows/10 unique quartets, extracts 16 opponent-presentation records with 11 unique asset groups, and documents NMI `$A9/$69` dynamic bank ownership.

- v92 adds mapper-9-aware raw CHR extraction, per-bank PNG sheets, a 32-bank montage, a duplicate/blank tile manifest, and the first MMC2 CHR-register/helper audit; scene labels, palettes, metasprites, and the runtime graphics renderer remain open.

- v91 preserves exact consumed contact request codes, recognizes the confirmed `$43-$49` range during stale-latch cleanup, and forwards the consumed code to the core `sound_id` bridge.

- v90 translates the fixed-bank `$B4FB-$B524` side entry, exposes `PO_ContactVM_FrameB4FB()`, emits staged `$47-$43` requests, and reuses the v89 deferred-latch path when `$60` is busy.

- v89 preserves a busy `$60/$61/$70` latch, stores the new Mac-hit `$48` code in a one-byte deferred sidecar, retries it through `$03C3` bit 7, and services that retry during contact freeze.

- v88 clears VM-owned queued `$B457` state when a nonzero countdown remains but both active-side `$D5/$D7` high bits are missing; RAM-only `$B4FB` state remains available for later exact translation.

- v87 clears live queued/high-bit-gated `$B457` state when `$03C3` is zero, preserves the abandoned tuple in `last_drop_*`, and leaves completed-contact `$CF/$C1/$03C1` residue untouched.

- v86 clears live queued/countdown `$B457` state when `$CF` is missing, preserves the abandoned tuple in `last_drop_*`, and leaves completed-contact `$C1/$03C1` residue untouched.

- v85 rejects internally inconsistent queued `$B457` metadata at completion, preserves the malformed tuple in `last_drop_*`, and clears the arm state before it can write `$0322`, `$36`, or `$60/$61/$70`.

- v84 treats queued `$B457` VM sidecar state as malformed if `$03C3` and the `$D5/$D7` high-bit gates are idle; queue-time cleanup now drops the incoming request into `last_drop_*` and explicit pending cleanup reports `PO_CONTACT_RESULT_B457_ORPHAN_PAYLOAD_CLEAR`.

- v83 reuses the stale selector-bridge ownership drop for `$B457` malformed-payload clears and explicit pending clears, preserving live opponent bridges but preventing cancelled/incomplete Mac-hit state from carrying an obsolete bridge owner forward.

- v82 drops stale `selector_bridge_owned/selector_bridge_flags36` at final `$B457` completion before writing `$36=$02`, while preserving live bridges through the existing selector-busy hold.

- v81 preserves `selector_bridge_owned/selector_bridge_flags36` when a Mac-hit `$B457` request queues while a live opponent whiff/hit bridge is still pending in `$36`; stale bridge ownership is still dropped.

- v80 prevents opponent whiff/hit bridge queueing from overwriting non-owned low-bit `$36` selector requests.

- v79 holds `$B457` completion while another low-bit `$36` selector request is pending.

- v78 drops a second valid `PO_ContactVM_QueueOpponentInteraction()` bridge request while the first contact-owned opponent bridge is still pending, preserving the active `$36/$39/$90` bytes and recording the dropped control reason.

- v77 rejects unsupported `PO_ContactVM_QueueOpponentInteraction()` control reasons without writing `$36/$39/$90`, and records the rejected reason in the drop sidecar.

- v76 rejects unsupported `PO_ContactVM_QueueMacHit()` hit-kind values instead of treating them as body hits.

- v75 guards `$B457` completion against unsupported nonzero queued contact bytes, clearing malformed payload state instead of producing a fake hit.

- v74 guards `$B457` completion against missing queued payload state, clearing malformed contact arm bytes instead of producing a fake hit.

- v73 preserves completed-contact debug fields during residue-only `$B457` round-lock cleanup.

- v72 makes completed `$B457` residue the lowest-priority aggregate round-lock cleanup result when other active contact state is also cleared.

- v71 splits true queued/in-flight `$B457` cleanup from completed-contact residue cleanup.

- v70 adds `PO_ContactVM_ClearRoundLockState()` and `dbg_contact_round_lock_clear` for aggregate round-lock cleanup reporting.

- v69 preserves the `$B457` busy-drop `last_drop_*` sidecar through `ClearPending()` round-lock cleanup; it is still cleared at the next `PO_ContactVM_BeginFrame()`.

- v68 splits `$B457` busy-drop debug into `last_drop_*` sidecar fields so `last_contact_byte/last_hit_kind/last_control_reason` stay tied to the active queued/completed payload.

- v67 splits `$B457` queued payload from busy-drop debug state so dropped second hits cannot change the pending contact byte.

- v66 adds a `$B457` Mac-hit queue busy guard so a second contact request cannot rearm the first pending contact request before completion.

- v65 classifies `PO_ContactVM_ClearFx()` cleanup as normal valid-FX clear versus stale/malformed latch clear.

- v64 records the actual dropped FX kind in `dbg_contact_fx_drop` instead of only repeating the generic busy-drop marker.

- v63 adds a separate contact-FX drop debug latch so busy-dropped FX requests remain visible after same-frame FX consumption.

- v62 tightens `PO_ContactVM_ClearFx()` for round-lock cleanup, preserving non-FX `$70` debug values while clearing any malformed `$60/$61` latch or orphan known FX sidecar; busy FX requests now mark `PO_CONTACT_FX_BUSY_DROP` at the request site.

- v61 preserves idle non-FX `$70` wait/debug codes such as `$3A/$47` through contact-FX consumption, but still clears orphan FX sidecars `$48/$49`.

- v60 preserves `$70` while `$60` is busy, preventing `$B457` wait/debug writes from corrupting armed contact FX latches.

- v59 requires `$61==$70` before consuming an armed contact FX latch; mismatches clear as stale state.

- v58 clears malformed/orphan contact FX latch state when `$60` is not armed or `$61` is missing.

- v57 prevents new contact FX requests from overwriting `$70` while `$60/$61` are already busy, keeping the FX latch coherent.

- v56 runs selector-bridge ownership release after every action-set VM attempt, preventing stale ownership when `$36` was locked or replaced before selection.

- v55 releases opponent selector-bridge ownership as soon as `$36` is consumed or replaced, preventing later cleanup from treating unrelated scheduler state as bridge-owned.

- v54 clears pending selector-bridge sidecar bytes `$37/$39/$90` during round-lock cleanup, but only when they still match the bridge seed values.

- v53 removes the remaining Bank 1 reward-sentinel reset so the core is the only no-override sentinel owner.

- v52 makes `ApplyMacPunchHit()` own the no-override reward sentinels before bank hooks run.

- v51 refreshes `$03C5/$03CB` on every completed Mac-hit contact byte, preventing stale counter flags.

- v50 clears stale internal/pending `$B457` contact arm state when round flow is locked outside the active fight phase.

- v49 clears stale low-bit `$36` contact selector requests during round-lock/count phases.

- v48 clears `$70` during normal contact-FX consume and fixes the `NextRng()` build regression.

- v47 clears stale `$60/$61/$70` contact FX when round flow is locked outside the active fight phase.

- v46 clears stale `$0322/$0321` contact freeze when round flow locks into count/non-fight states.

- v45 fixed visual FX timer ordering so newly queued flash/shake renders at full length.

- v44 moved hit visuals onto the contact FX bridge.

- v43 made `$0322` hold the round clock.

- v42 moved opponent-hit FX onto the contact bridge.

- v41 moved Mac-hit FX onto the contact bridge.

- v40 made `$0322` hit-stop active for fight logic.

- v39 routed opponent whiff/hit selector requests through `PunchOutContactVM`.

- v38 added bank-specific Mac-hit reward hooks for banks 2-5.

- v37 routed Mac body/head/counter/star hits through one centralized `$B457` contact-byte bridge.



Included now:



- NES-style 2 KB RAM image

- known fight RAM aliases

- RAM-backed gameplay helper module in `src/PunchOutGameplayRam.c/.h`

- raw RAM-map match-select layer in `src/PunchOutMatchSelect.c/.h`

- opponent selection table

- 60 Hz frame function

- input latch/pressed/released handling

- isolated Mac action/input layer in `src/PunchOutMacActionVM.c/.h`

- isolated fight-contact classifier in `src/PunchOutFightContactVM.c/.h`

- bank-1 King Hippo scheduler/stream data in `src/PunchOutBank1Scheduler.c/.h` and `src/PunchOutBank1Streams.c/.h`

- bank-1 King Hippo window/contact rules in `src/PunchOutBank1WindowVM.c/.h` and `src/PunchOutBank1ContactVM.c/.h`

- bank-2 frame-window classifier in `src/PunchOutBank2WindowVM.c/.h`

- bank-2 contact-rule layer in `src/PunchOutBank2ContactVM.c/.h`, now including Mac-hit reward override hooks

- bank-3 Bald Bull / Mr. Sandman scheduler, streams, frame-command binding, window classifier, and contact-rule layer in `src/PunchOutBank3*.c/.h`, now including Mac-hit reward override hooks

- bank-4 Soda Popinski / Super Macho Man scheduler, streams, frame-command binding, window classifier, and contact-rule layer in `src/PunchOutBank4*.c/.h`, now including Mac-hit reward override hooks

- bank-5 Piston Honda / Mike Tyson scheduler, streams, frame-command binding, window classifier, and contact-rule layer in `src/PunchOutBank5*.c/.h`, now including Mac-hit reward override hooks

- one-hit-per-Mac-punch latch now owned by the Mac action VM

- one-hit-per-opponent-attack latch

- simple body/head/counter-star hit-window flags

- per-opponent dispatch based on original `(body_bank, matchup)`

- ROM-fact opponent header table in `src/PunchOutRomFacts.c`, now looked up by `(body_bank, matchup)`

- generated bank-0 `ptr3` probe groups in `src/PunchOutBank0Generated.c`

- isolated `PO_Bank0DecodeCommand()` layer for provisional byte interpretation

- direct C transliteration of fixed-bank `$B069` profile loader in `src/PunchOutScriptVM.c`

- ROM-derived bank-0 `$0500` scheduler rows in `src/PunchOutBank0Scheduler.c`

- `$B10A/$B139` action-set selector in `src/PunchOutActionSetVM.c`

- `$B196` pattern-stream VM in `src/PunchOutPatternVM.c`, now using named handler families and a per-frame `$39` decrement path

- bank-0 control-state bridge in `src/PunchOutControlVM.c`, mapping current C contact events into selector requests through `$36/$37`

- `$B457` contact VM in `src/PunchOutContactVM.c`, routing Mac body/head/counter/star hits through the confirmed `$B4D1` `$36=$02` write with centralized provisional contact bytes, owning separate queued-payload and busy-drop debug sidecars, owning opponent whiff/hit selector bridge writes and unconditional ownership release checks, consuming `$0322` as a frame-level hit-freeze gate, holding the round clock during active fight contact freeze, clearing stale contact freeze and FX when round flow locks, and owning Mac-hit plus opponent-hit `$60/$61/$70` contact FX including sound and visual timers

- `$C291/$C4E7` frame-path VM in `src/PunchOutFramePathVM.c`, modeling the `$90/$92/$04FD/$04FE/$04FF` gates used after contact

- normalized bank-0 `$C550` frame-command binding in `src/PunchOutBank0FrameCommands.c`, with proven-code masks, `$B196` emission evidence, and unproven-code diagnostics

- generated live-fight graphics runtime bridge in `src/PunchOutFightGraphics.c/.h`, with exact first-dispatch state for 90 graphics-writing bindings, 556 renderer-valid live `$A1` selectors across 11 shared maps, seven explicit invalid slots, persistent low-pattern FE CHR-bank selection, and persistence-aware coverage of all 167 proven bindings

- ordered live-fight stream/OAM/CHR-state manifests covering 1,412 `$C550` dispatches, 940 `$C890` calls, 164 complete baseline control cycles, three explicit state-dependent stops, and 489 exact committed OAM/bank states including reset

- RAM-backed Mac/opponent health, hearts, stars, score, knockdown, and clock updates

- isolated reward/scoring layer in `src/PunchOutRewardVM.c/.h`

- isolated referee/getup/decision layer in `src/PunchOutRefereeVM.c/.h`

- debug renderer showing raw/canonical match, action state/timer, VM results, contact/control state, reward/referee state, frame-command state, bank-specific contact/window state, and key RAM bytes

- ROM tools for inspection, opponent headers, PRG banking, mapper-9 CHR contact-sheet extraction, 6502 disassembly, generated C data, scheduler previews, and VM/contact/window traces



The boxer behavior is still not frame-accurate. The current improvement is structural: the pattern VM, selector VM, contact VM, frame-path VM, `$C550` frame-command VM, round flow, referee/getup VM, and bank-specific contact/reward hooks are connected through ROM-shaped state bytes. Some mappings remain provisional, especially upstream contact-byte selection, damage/score values, and exact opponent windows.





## v62 contact FX clear guard



v61 fixed normal contact-FX consumption so idle non-FX `$70` wait/debug values are preserved. The round-lock cleanup path still had a looser condition in `PO_ContactVM_ClearFx()`: malformed states with `$60` or `$61` nonzero could survive if `$70` was zero, while debug-only `$70=$3A/$47` values were cleared even though they were not FX sidecars.



v62 makes `ClearFx` use the same ownership split as the consumer:



```text

$60/$61 nonzero      -> clear as malformed FX latch

$70=$48/$49 orphan   -> clear as known FX sidecar

$70=$3A/$47 only     -> preserve as contact wait/debug state

```



It also adds `PO_CONTACT_FX_BUSY_DROP` so a second FX request ignored while `$60` is busy can be identified in immediate VM debug/traces without changing the one-shot latch behavior.



Generated traces: `docs/contact_fx_clear_guard_trace.csv` and `docs/contact_fx_busy_drop_trace.csv`.





## v61 contact `$70` debug preserve



v60 guarded valid armed FX latches from wait-path `$70` writes, but the consumer still cleared any idle `$70`-only value as stale. That erased the translated `$B457` wait/debug byte before final render/debug capture:



```text

$60=$00,$61=$00,$70=$3A  -> v60 stale clear

$60=$00,$61=$00,$70=$47  -> v60 stale clear

```



v61 narrows stale cleanup. `PO_ContactVM_ConsumeFx()` now preserves non-FX `$70` debug values when `$60/$61` are idle, while still clearing malformed one-shot FX state such as `$70=$48/$49` or any nonzero `$60/$61` partial latch.



Generated trace: `docs/contact_fx_debug70_preserve_trace.csv`.





## v59 contact FX sidecar-match cleanup



v58 handled orphan or incomplete `$60/$61/$70` states, but an armed latch with a mismatched event/sidecar pair could still emit an effect from `$61` while `$70` described a different stale event:



```text

$60=$81,$61=$48,$70=$49  -> v58 emitted Mac-hit FX

$60=$81,$61=$49,$70=$48  -> v58 emitted opponent-hit FX

```



v59 makes the consumer require `$61==$70` before emitting contact FX. If they disagree, `PO_ContactVM_ConsumeFx()` clears `$60/$61/$70`, emits no sound or visual effect, and reports `PO_CONTACT_RESULT_FX_STALE_CLEAR`. Valid `$48/$48` and `$49/$49` latches still consume normally and report `PO_CONTACT_RESULT_FX_CLEAR`.



Generated trace: `docs/contact_fx_mismatch_latch_trace.csv`.





## v57 contact FX busy-latch coherence



v48 made contact FX consumption clear `$60/$61/$70` as one latch, but the queue side still updated `$70` before checking whether `$60/$61` were busy. That could produce a mismatched state where `$61` still held the consumable event but `$70` showed a newer request.



v57 changes `QueueFxRequest()` so a new FX request is accepted only when `$60` is idle. When the latch is busy, `$60/$61/$70` are preserved unchanged. Generated trace: `docs/contact_fx_busy_latch_trace.csv`.



## v56 unconditional selector-bridge release



v55 released opponent selector-bridge ownership only from the successful action-set selection path. That covered the normal case where `$36=$02` or `$36=$08` was consumed and `$36` became locked as `$80`. v56 moves the release check outside that success-only branch. `PO_ContactVM_ReleaseSelectorBridgeIfConsumed()` now runs after every `PO_ActionSetVM_TrySelect()` result.



This matters when another path changes `$36` before the selector VM consumes the bridge. Examples:



```text

$36=$80 -> already locked before TrySelect() observes it

$36=$04 -> replaced by another selector request

$36=$00 -> pending request cleared elsewhere

```



In those cases the bridge request is no longer pending, so contact ownership must be dropped even though the selector VM did not return `SELECTED`. v56 preserves the pending case: if `$36` still exactly matches the bridge-seeded request, ownership remains. Generated trace: `docs/contact_selector_bridge_unconditional_release_trace.csv`.



## v55 selector-bridge ownership release



v54 introduced `selector_bridge_owned` so round-lock cleanup could clear opponent whiff/hit bridge sidecar bytes `$39/$90` only while the original bridge request was still pending. v55 adds the missing active-fight release path. When `$B10A/$B139` action-set selection consumes the bridge request and locks `$36`, `PO_ContactVM_ReleaseSelectorBridgeIfConsumed()` clears contact ownership immediately.



The bridge now remembers the exact `$36` request it seeded:



```text

opponent hit:   $36=$02

opponent whiff: $36=$08

```



Round-lock cleanup only treats sidecar bytes as bridge-owned if `$36` still exactly matches that seeded request. If another selector source overwrites `$36`, cleanup may still clear pending low-bit `$36`, but it will not clear `$39/$90` as bridge sidecar. Generated trace: `docs/contact_selector_bridge_release_trace.csv`.



## v53 core-only reward sentinel ownership



v52 moved reward default initialization into `ApplyMacPunchHit()`, but `PO_Bank1ContactVM_OnMacHit()` still reset `*damage_override` and `*score_override` at the top of the hook. That meant the ownership was still mixed: the core seeded the defaults, but Bank 1 could still wipe a prior override if the bank hook order changed or a direct ROM hook was inserted ahead of it.



v53 removes those Bank 1 resets. The Mac-hit reward chain now has one owner for the no-override sentinels:



```text

ApplyMacPunchHit(): damage_override=$FF, score_override=$FFFF

bank hooks:         only set overrides when their active rule applies

RewardVM:           uses custom path only when damage_override != $FF

```



This does not change current damage or score values. It makes the existing provisional hook chain safer to reorder, narrow, or replace with ROM-derived reward/contact routines. Generated trace: `docs/reward_hook_sentinel_owner_trace.csv`.



## v52 reward override sentinel ownership



Before v52, `ApplyMacPunchHit()` declared `damage_override` and `score_override`, then immediately passed them into `PO_Bank1ContactVM_OnMacHit()`. Bank 1 happened to initialize both sentinels, but that meant core correctness depended on the first bank hook always being present and always being called first.



Current behavior:



```text

damage_override = $FF

score_override  = $FFFF

then bank-specific Mac-hit hooks may replace them

```



This does not change current damage numbers. It makes the reward pipeline safer for later ROM-derived replacement of bank hooks. Generated trace: `docs/reward_override_sentinels_trace.csv`.



## v50 contact pending round-lock clear



Before v50, round-lock cleanup covered contact freeze, contact FX, and pending selector requests, but it did not clear the contact VM's internal `$B457` pending/armed state. A canceled queued Mac-hit could therefore retain `$CF/$D5/$D7/$03C3/$03C4/$05D2` state until the fight phase returned.



Current cleanup behavior during count/non-fight phases:



```text

$CF/$D5/$D7/$C1/$03C1/$03C3/$03C4/$05D2 -> $00

contact_vm.pending -> 0

contact byte / hit-kind / control reason -> idle

```



Generated trace: `docs/contact_pending_round_lock_trace.csv`.



## v48 contact-FX full-latch consume



Before v48, normal contact-FX consumption cleared `$60/$61` but left `$70` carrying the last effect code. That meant a cleanly consumed Mac-hit or opponent-hit event could still leave stale `$70` state visible until another contact path overwrote it or round-lock cleanup cleared it.



Current one-shot behavior:



```text

$60=$81,$61=$48,$70=$48 -> PO_CONTACT_FX_MAC_HIT      -> $60=$00,$61=$00,$70=$00

$60=$81,$61=$49,$70=$49 -> PO_CONTACT_FX_OPPONENT_HIT -> $60=$00,$61=$00,$70=$00

```



Generated trace: `docs/contact_fx_latch_clear_trace.csv`.



## v74 `$B457` missing payload guard



`PO_ContactVM_FrameB457()` now verifies that a queued contact byte exists before the completion path decodes freeze length, contact flags, selector `$36`, and contact FX. This protects against malformed translated state where `$CF/$D5/$D7/$03C3` are armed but `queued_contact_byte` has already been cleared or was never initialized.



Before v74, that malformed state decoded `$00` as if it were a real contact byte:



```text

queued_contact_byte=$00 -> $0322=01, $03C5=00, $03CB=00, $36=02

```



Current behavior clears the `$B457` arm bytes and reports `PO_CONTACT_RESULT_B457_MISSING_PAYLOAD_CLEAR` without creating hit-stop, selector, or FX state. Valid queued contact bytes are unchanged. Generated trace: `docs/contact_b457_missing_payload_trace.csv`.



## Command class and family IDs



The debug renderer prints `CLS` beside the raw command bytes:



```text

0 unknown/family mismatch

1 attack/action marker $8F

2 tell/counter marker $36

3 recovery/open marker $08

4 other open-window fallback

```



The debug renderer also prints `FAM`, the `$B196` handler family:



```text

0 none

1 0N frame-code/timer

2 1N conditional branch

3 2N random frame-code

4 80 immediate delay

5 81 random delay

6 8N nibble delay

7 9E absolute write

8 F0 action-set reselect

9 F1 clear $36 bit7

10 F2 compare/branch

11 F3 loop set

12 F4 loop branch

13 unknown

```



For now, `CLS` still maps frame/action codes to provisional gameplay classes. `FAM` is the lower-level decoded command family.



## What this project is trying to preserve



The important boundary is:



```text

input -> PO_Frame() -> deterministic fight state -> render state

```



The renderer should never decide gameplay. It only consumes `PunchOutRenderState`.



## Build layout



```text

PunchOutUze/

	Makefile

	src/

		main.c

		PunchOutCore.c

		PunchOutCore.h

		PunchOutTables.c

		PunchOutTables.h

		PunchOutMatchSelect.c

		PunchOutMatchSelect.h

		PunchOutMacActionVM.c

		PunchOutMacActionVM.h

		PunchOutRomFacts.c

		PunchOutRomFacts.h

		PunchOutBank0Generated.c

		PunchOutBank0Generated.h

		PunchOutScriptVM.c

		PunchOutScriptVM.h

		PunchOutOpponents.c

		PunchOutOpponents.h

		PunchOutRenderStub.c

		PunchOutRenderStub.h

	tools/

		inspect_punchout_rom.py

		find_opponent_select_table.py

		extract_opponent_headers.py

		disasm_6502.py

		dump_prg_banks.py

		extract_chr_graphics.py

		audit_mmc2_chr_writes.py

		trace_mmc2_scene_setups.py

		extract_opponent_presentation_profiles.py

		extract_palette_profiles.py

		mini6502.py

		extract_presentation_oam_poses.py

		analyze_bank0_tables.py

		generate_bank0_data.py

		preview_bank0_scheduler.py

		trace_bank0_commands.py

		trace_bank0_profile_vm.py

		trace_bank0_pattern_streams.py

		disasm_b196_handlers.py

		trace_b196_vm.py

		trace_bank0_frame_vm.py

		find_bank0_control_writes.py

		trace_bank0_control_vm.py

		trace_b457_contact_vm.py

		trace_c291_c4e7_framepath_vm.py

		trace_gameplay_ram.py

		trace_match_select.py

		trace_mac_action_vm.py

	docs/

		conversion_notes.md

		opponent_headers.md

		bank0_table_analysis.md

		bank0_generated_data.md

		bank0_command_trace.md

		fixed_bank_scheduler_notes.md

		bank0_profile_vm_trace.md

		bank0_pattern_stream_trace.md

		bank0_actionset_scheduler_data.md

		b10a_b139_selector_notes.md

		b196_command_handlers.md

		b196_pattern_vm_trace.md

		b196_pattern_vm_trace_don1.md

		per_frame_vm_notes.md

		bank0_per_frame_trace_glass.md

		bank0_per_frame_trace_don1.md

		bank0_per_frame_trace_don2.md

		bank0_control_write_sites.md

		bank0_control_vm_notes.md

		bank0_control_vm_trace.csv

		match_select_notes.md

		match_select_trace.csv

		mac_action_vm_notes.md

		mac_action_vm_trace.csv

```



## Building in the Uzebox tree



Put this directory somewhere like:



```text

uzebox-master/demos/PunchOutUze/default/

```



Then run:



```sh

make

```



The Makefile assumes the usual Uzebox relative layout:



```text

../../../kernel

../../../bin

```



Adjust `KERNEL_DIR` and `UZEBIN_DIR` if needed.



## ROM tools



The tools expect your legally-owned `.nes` file as input. Example:



```sh

python3 tools/inspect_punchout_rom.py "Mike Tyson's Punch-Out!! (USA) (Rev-A).nes"

python3 tools/find_opponent_select_table.py "Mike Tyson's Punch-Out!! (USA) (Rev-A).nes"

python3 tools/extract_opponent_headers.py "Mike Tyson's Punch-Out!! (USA) (Rev-A).nes"

python3 tools/extract_opponent_headers.py "Mike Tyson's Punch-Out!! (USA) (Rev-A).nes" --c

python3 tools/extract_chr_graphics.py "Mike Tyson's Punch-Out!! (USA) (Rev-A).nes" build/chr_extract

python3 tools/trace_mmc2_scene_setups.py "Mike Tyson's Punch-Out!! (USA) (Rev-A).nes" --csv docs/mmc2_scene_setups.csv --summary docs/mmc2_scene_setups_summary.txt

python3 tools/extract_opponent_presentation_profiles.py "Mike Tyson's Punch-Out!! (USA) (Rev-A).nes" --csv docs/opponent_presentation_graphics_profiles.csv --summary docs/opponent_presentation_graphics_profiles_summary.txt

python3 tools/extract_palette_profiles.py "Mike Tyson's Punch-Out!! (USA) (Rev-A).nes" --fight-csv docs/fight_palette_profiles.csv --presentation-csv docs/opponent_presentation_palette_patches.csv --summary docs/palette_profiles_summary.txt

python3 tools/extract_presentation_oam_poses.py "Mike Tyson's Punch-Out!! (USA) (Rev-A).nes" --pose-csv docs/presentation_oam_poses.csv --sprite-csv docs/presentation_oam_sprites.csv --summary docs/presentation_oam_poses_summary.txt

python3 tools/extract_presentation_backgrounds.py "Mike Tyson's Punch-Out!! (USA) (Rev-A).nes" --profiles-csv docs/presentation_background_profiles.csv --writes-csv docs/presentation_background_ppu_writes.csv --summary docs/presentation_backgrounds_summary.txt

python3 tools/extract_live_fight_graphics_states.py "Mike Tyson's Punch-Out!! (USA) (Rev-A).nes" --project-root . --headers-csv docs/live_fight_graphics_headers.csv --states-csv docs/live_fight_frame_graphics_states.csv --sprites-csv docs/live_fight_reset_baseline_oam_sprites.csv --summary docs/live_fight_graphics_states_summary.txt

python3 tools/disasm_6502.py "Mike Tyson's Punch-Out!! (USA) (Rev-A).nes" --bank 13 --addr A000 --count 128 --fixed

python3 tools/dump_prg_banks.py "Mike Tyson's Punch-Out!! (USA) (Rev-A).nes" out/prg

python3 tools/analyze_bank0_tables.py "Mike Tyson's Punch-Out!! (USA) (Rev-A).nes" --markdown > docs/bank0_table_analysis.md

python3 tools/generate_bank0_data.py "Mike Tyson's Punch-Out!! (USA) (Rev-A).nes" --src-dir src --doc-dir docs

python3 tools/preview_bank0_scheduler.py "Mike Tyson's Punch-Out!! (USA) (Rev-A).nes"

python3 tools/trace_bank0_commands.py "Mike Tyson's Punch-Out!! (USA) (Rev-A).nes"

python3 tools/trace_bank0_commands.py "Mike Tyson's Punch-Out!! (USA) (Rev-A).nes" --csv > bank0_trace.csv

python3 tools/trace_bank0_profile_vm.py "Mike Tyson's Punch-Out!! (USA) (Rev-A).nes" > docs/bank0_profile_vm_trace.md

PYTHONPATH=tools python3 tools/trace_bank0_pattern_streams.py "Mike Tyson's Punch-Out!! (USA) (Rev-A).nes" > docs/bank0_pattern_stream_trace.md

python3 tools/generate_bank0_scheduler_data.py "Mike Tyson's Punch-Out!! (USA) (Rev-A).nes" --docs > docs/bank0_actionset_scheduler_data.md

python3 tools/disasm_b196_handlers.py "Mike Tyson's Punch-Out!! (USA) (Rev-A).nes" --markdown > docs/b196_command_handlers.md

python3 tools/trace_b196_vm.py "Mike Tyson's Punch-Out!! (USA) (Rev-A).nes" --match glass --events 48 > docs/b196_pattern_vm_trace.md

python3 tools/trace_bank0_frame_vm.py "Mike Tyson's Punch-Out!! (USA) (Rev-A).nes" --match glass --frames 900 > docs/bank0_per_frame_trace_glass.md

python3 tools/find_bank0_control_writes.py "Mike Tyson's Punch-Out!! (USA) (Rev-A).nes" --markdown > docs/bank0_control_write_sites.md

python3 tools/trace_bank0_control_vm.py > docs/bank0_control_vm_trace.csv

python3 tools/trace_b457_contact_vm.py > docs/b457_contact_vm_trace.csv

python3 tools/trace_c291_c4e7_framepath_vm.py > docs/c291_c4e7_framepath_vm_trace.csv

python3 tools/generate_bank0_framecmd_data.py "Mike Tyson's Punch-Out!! (USA) (Rev-A).nes"

python3 tools/trace_bank0_framecmd_binding.py "Mike Tyson's Punch-Out!! (USA) (Rev-A).nes" --csv > docs/bank0_frame_command_binding_trace.csv

python3 tools/audit_bank0_framecmd_tables.py "Mike Tyson's Punch-Out!! (USA) (Rev-A).nes" --csv > docs/bank0_frame_command_table_audit.csv

```



Do not commit dumped PRG/CHR banks unless you are only using them privately.



## Next development step



Recommended next target:



1. Compose the v101 persistent opponent OAM sequences with the common Mac, referee, latch, and effect builders in the fixed-bank NMI order, then expand recorded `$92` delays into display-frame timing where live state is known.

2. Trace live-fight `$A9/$69` CHR-bank changes by opponent and animation stream so each pose uses the correct MMC2 latch banks.

3. Reconstruct the ring/HUD nametable and attribute data, then bind the extracted 32-byte fight palettes to converted Uzebox assets.

4. Decode the common presentation frame/text commands around `$BAE3-$BB9E` when full intro-screen parity becomes the priority.

5. Continue replacing provisional hit/contact mappings with ROM-derived writes into the RAM image and validate Glass Joe frame-by-frame.



## Current completion estimate



This is approximately 65-70% complete for the fight-logic porting layer, approximately 50% complete for graphics extraction/reconstruction, and approximately 45% complete as a full playable Uzebox port. The difference is intentional: this tree is focused on deterministic game logic and ROM-shaped state first, while final graphics, audio, menu flow, exact animation parity, and whole-game polish are still major remaining work.



See `docs/porting_completion_estimate.md` for the breakdown.





## v18 update



Added `PunchOutGameplayRam.c/.h`. Damage, stars, hearts, score, knockdown counters, and clock digits are now written through the RAM map first, then mirrored into `PunchOutCore` and `PunchOutRenderState`. The debug screen now shows score and both knockdown counters.





## v6 update



This version adds `PunchOutPatternVM.c/.h` and `PunchOutBank0Streams.c/.h`. Bank-0 opponents now use a `$B196`-style pattern stream VM fed by ROM-derived initial `$0500` streams instead of the older `ptr3` probe rows. The old generated command rows are still present as diagnostics/fallback data.



New tools:



```sh

python3 tools/generate_bank0_stream_data.py rom.nes

python3 tools/trace_b196_vm.py rom.nes --match glass --events 32

python3 tools/trace_b196_vm.py rom.nes --match don1 --events 32

python3 tools/trace_b196_vm.py rom.nes --match don2 --events 32

```



Important: `$B196` is now modeled, but `$B10A/$B139` action-set selection is still incomplete. Some initial stream loops are therefore expected. The next step is translating `$B10A/$B139` so `$0584` and the active stream pointer are selected by the same gates as the NES game.



## v7: action-set selector VM



- Added `PunchOutActionSetVM.c/.h`, modeling fixed-bank `$B10A/$B139`.

- Added `PunchOutBank0Scheduler.c/.h`, with ROM-derived initial `$0500` scheduler rows for Glass Joe and Don Flamenco.

- Expanded bank-0 stream coverage to every stream pointer selected by those rows: `$9473`, `$9496`, `$949A`, `$94B9`, `$9782`, `$978F`, `$9798`, `$97A2`, `$97BC`, `$97CB`.

- Stopped clobbering `$39/$3A/$3B` with scaffold debug state, because those bytes are now live pattern-VM state.

- Debug display now shows `ASET` and `STR` for the selected action set and selected stream pointer.



Important: v7 is structurally closer to the NES engine, but `$B196` low-opcode decoding is still provisional. The next pass should focus on the jump-table families under `$B196`, especially low commands and branch behavior.



## v8: `$B196` command handler pass



- Added named pattern VM families for `0N`, `1N`, `2N`, `$80/$81/$8N`, `$90-$EF`, and `$F0-$F4`.

- Fixed the old one-frame mistake for commands that write `$39=0`; the VM now treats timer zero as an 8-bit wrap wait and exposes it as `255` in the one-byte scaffold duration.

- Replaced the rough `$1N` predicate with the decoded `$AEAB` carry behavior: branch when the low-nibble mask is `$0F` or greater than `($18 & $0F)`, with equality explicitly skipping.

- Fixed `$F4` loop behavior to wrap like an 8-bit decrement instead of saturating at zero.

- Added `tools/disasm_b196_handlers.py` and `docs/b196_command_handlers.md`.

- Updated `tools/trace_b196_vm.py` to emit named v8 handler families.

- Debug display now shows `FAM`, the current `$B196` command family.



Important: this is a VM accuracy pass, not full boxer parity. The next blocker is modeling when the selector/action-set logic is evaluated relative to each frame and how `$36/$37/$0580-$058D` are changed by Mac/opponent interaction code.





## v9: per-frame bank-0 VM pass



- Added `PO_PatternVM_Frame()`, which decrements `$39` once per frame and dispatches `$B196` only when the decrement reaches zero.

- Changed bank-0 opponents so `$B10A/$B139/$B196` run every frame instead of being gated by the scaffold's coarse `opponent_action_timer`.

- Preserved hitstun/knockdown as temporary suppressors of normal opponent script output.

- Added debug visibility for `$35/$36/$37/$39/$3A/$90/$92/$3D` and `$0580-$0587`.

- Added `tools/trace_bank0_frame_vm.py`.

- Added `docs/per_frame_vm_notes.md` and per-frame traces for Glass Joe, Don Flamenco 1, and Don Flamenco 2.



Important: this improves cadence, not full boxer parity. The next blocker is still decoding who writes `$36/$37/$0580-$058D` during fight interactions and replacing the provisional `$90` class mapping with real hit/animation tables.



## v10: bank-0 control-state bridge



V10 adds a small `PunchOutControlVM` layer. It is a bridge between the current C contact rules and the ROM-style selector bytes consumed by `$B10A/$B139`.



New files:



```text

src/PunchOutControlVM.c

src/PunchOutControlVM.h

tools/find_bank0_control_writes.py

tools/trace_bank0_control_vm.py

		trace_b457_contact_vm.py

		trace_c291_c4e7_framepath_vm.py

		trace_gameplay_ram.py

		trace_match_select.py

		trace_mac_action_vm.py

docs/bank0_control_write_sites.md

docs/bank0_control_vm_notes.md

docs/bank0_control_vm_trace.csv

```



The confirmed anchor is the fixed-bank write at `$B4D1`:



```asm

B4CF: A9 02    LDA #$02

B4D1: 85 36    STA $36

```



Since `$B10A` maps `$36` bit 1 to selected action-set `$07`, V10 maps Mac body-hit/contact into `$36=$02`. Other contact reasons are still explicitly provisional but visible in the debug UI as `CTL R F Q S`.





## V11 update - `$B457` contact VM



V11 adds `PunchOutContactVM.c/.h`, a narrow translation of the fixed-bank `$B457-$B530` contact/control path. Mac body hits now arm the translated `$B457` path and let it perform the confirmed `$B4D1` write of `$36=$02`, instead of writing `$36` directly through the v10 reason bridge.



New files:



- `src/PunchOutContactVM.c`

- `src/PunchOutContactVM.h`

- `tools/trace_b457_contact_vm.py`

- `docs/b457_contact_vm_notes.md`

- `docs/b457_contact_vm_trace.csv`



The head/counter/whiff mappings remain provisional until `$C291/$C3D9/$C4E7/$B530` are translated further.



## V12 update - `$C291/$C4E7` frame-path VM



V12 adds `PunchOutFramePathVM.c/.h`, a narrow model of the fixed-bank frame-path gates around `$C291` and `$C4E7`.



New files:



- `src/PunchOutFramePathVM.c`

- `src/PunchOutFramePathVM.h`

- `tools/trace_c291_c4e7_framepath_vm.py`

- `docs/c291_c4e7_framepath_vm_notes.md`

- `docs/c291_c4e7_framepath_vm_trace.csv`



When `PunchOutContactVM` reaches the translated `$B4D1` body-contact write of `$36=$02`, v12 now arms the frame-path bytes like this:



```text

$90   = $01

$92   = $01

$04FD = $00

$04FE = $00

$04FF |= $80

```



Then the modeled `$C4E7` gate decrements `$92`, clears the high bit of `$04FF`, and exposes `$A0/$A1` in debug. This is still not full contact parity, but it removes the v11 temporary direct `$39/$90` bridge and gives the next pass better state to compare against the original engine.





## V13 update - `$C550` frame-command VM



This version adds a narrow executable model of the fixed-bank `$C550` frame-command dispatcher. It is exposed in the debug renderer as `C550 R C H X PC` and documented in `docs/c550_frame_command_vm_notes.md`. The VM is intentionally dormant until generated original stream data is bound to `$94/$95/$93`.



New files:



- `src/PunchOutFrameCommandVM.c`

- `src/PunchOutFrameCommandVM.h`

- `tools/disasm_c550_framecmd.py`

- `tools/trace_c550_framecmd_vm.py`

- `docs/c550_frame_command_vm_notes.md`

- `docs/c550_frame_command_vm_trace.csv`





## V14 update - bank-0 `$C550` stream binding



This version binds the `$C550` frame-command VM to bank-0 data through the fixed-bank initializer at `$C4B3-$C4BD`.



New files:



- `src/PunchOutBank0FrameCommands.c/.h`

- `tools/generate_bank0_framecmd_data.py`

- `tools/trace_bank0_framecmd_binding.py`

- `docs/c4b3_framecmd_initializer_notes.md`

- `docs/bank0_frame_command_streams.md`

- `docs/bank0_frame_command_binding_trace.csv`



The core now calls `$C550` only when the modeled `$C4E7` timing gate fires. Initial stream selection follows the ROM path: `$90 < $40` uses opponent-record `ptr1`, while `$90 >= $40` uses `ptr2` with `$40` subtracted from the index. This replaces the v13 dormant VM with a real bank-0 binding.



Still provisional: the generated stream windows are candidate windows. Some `$F1` call-like stream switches are resolved, but unknown targets are reported rather than guessed.



## v15 - conservative `$C550` stream whitelist



v15 tightens the v14 frame-command binding. The generator still preserves the raw 64-entry pointer tables for research, but only emits runtime byte-stream windows for proven frame codes:



```text

01 02 10 19 40 41

```



Those codes are currently proven for bank-0 Glass Joe / Don Flamenco frame-command binding. Other `$90` values are reported as `PO_FRAMECMD_RESULT_UNPROVEN_CODE` instead of binding whatever 16-bit value happens to exist in the table slot. This prevents bad behavior caused by reading past the real pointer-table area into normal code/data.



New/changed pieces:



- `PO_Bank0FrameCommandsIsProvenCode()`

- `PO_Bank0FrameCommandsPointerStatus()`

- `PO_FrameCommandVM_MarkUnproven()`

- regenerated `docs/bank0_frame_command_streams.md`

- regenerated `docs/bank0_frame_command_binding_trace.csv` with a `status` column

- new `tools/audit_bank0_framecmd_tables.py` and `docs/bank0_frame_command_table_audit.csv` for table-slot classification



Remaining issue: expand the proven-code set by tracing real `$90` emissions from `$B196` and by decoding the upstream animation/contact paths that feed `$C4B3`. Do not blindly re-enable the full 64-entry tables until those entries are proven.



## v16 - normalized `$B196->$C550` frame-code binding



v16 expands the v15 conservative whitelist using real bank-0 `$B196` pattern-stream emissions. The key correction is that `$B196` writes visual codes such as `$95/$96/$97/$98/$99` to `$90`, but `$C4E7` first clears bit7 and returns. `$C550` dispatches on the next gate with normalized codes `$15-$19`.



Current proven bank-0 frame-command bindings:



```text

Glass Joe:       01 02 10 15 16 19 40 41

Don Flamenco 1:  01 02 10 15 16 17 18 19 40 41

Don Flamenco 2:  01 02 10 15 16 17 18 19 40 41

```



New/changed pieces:



- `tools/collect_bank0_b196_frame_codes.py`

- `docs/bank0_b196_frame_code_emissions.csv`

- regenerated `src/PunchOutBank0FrameCommands.c/.h`

- regenerated `docs/bank0_frame_command_streams.md`

- regenerated `docs/bank0_frame_command_binding_trace.csv`

- regenerated `docs/bank0_frame_command_table_audit.csv`



Audit result after v16:



```text

proven:              28

plausible_unproven: 134

invalid_ptr:         222

```



Remaining issue: the `$C550` handler implementations are still narrow. The binding is now less blind, but exact visual/contact side effects still require translating more of the `$C550` subdispatch families and the upstream state around `$AC/$50/$D2/$05B8-$05BC`.





## v17 update



- Added `src/PunchOutRamMap.h` from the supplied RAM map.

- Added `docs/ram_map_reference.md`.

- Corrected `$C550` `$B?-$E?` and `$F?` subdispatch modeling.

- `$F?` low-nibble meanings now match the actual `$C724` table instead of the shifted v16 interpretation.

- Added side effects for `$10/$4A/$52/$53/$5A/$80/$91/$96/$97/$98/$9D` capture in the frame-command VM.



## v19 - RAM-backed round/knockdown flow



v19 adds `src/PunchOutRoundFlow.c/.h`, a dedicated fight phase controller. Clock ticking, knockdown counts, between-round transitions, and fight-over placeholders now run through RAM-backed state instead of being represented as long stun timers.



New pieces:



- `src/PunchOutRoundFlow.c/.h`

- `tools/trace_round_flow.py`

- `docs/round_flow_vm_notes.md`

- `docs/round_flow_trace.csv`



Debug now shows a round-flow row:



```text

RF P R C T W

```



Where `P` is phase, `R` is last result, `C` is referee/count value, `T` is local phase timer, and `W` is winner/result owner.



Still provisional: exact referee count, Mac getup strength, TKO/decision scoring, and between-round cutscene logic are not translated yet. v19 adds the correct structural home for that logic.





## v20 update



Added `PunchOutRefereeVM.c/.h`. Knockdown count, getup target, Mac mash meter, KO/TKO result, and provisional round-3 decision now live in an isolated referee VM instead of being hardcoded inside `PunchOutRoundFlow`. Debug output now shows referee result/rule/owner/count target plus getup meter/needed/health.



## v21 notes: raw match-select layer



`PunchOutMatchSelect.c/.h` now maps the original RAM `$0001` match IDs to the body bank, matchup part, password hint, Another World flag, and compact canonical opponent identity used by the current scaffold.



Supported direct debug/start IDs:



```text

$00-$0D normal game order

$13     Bald Bull demo/attract

$14-$1C Another World Circuit entries, with $013E set nonzero

```



The old debug hotkey now cycles this raw-ID list instead of only `0..13`.  `PunchOutRomFacts` also binds ROM headers by `(body_bank, matchup)`, which lets `$13` use the bank-3, record-$00 Bald Bull demo header instead of being clamped to Glass Joe.



The next major logic target remains exact referee/score/star/heart routines.  v21 was worth doing first because it prevents later translated routines from being tied to the wrong match identity.



## v24 progress



Added `PunchOutFightContactVM.c/.h`, a dedicated frame-level contact classifier.  The old direct hit-rule decision tree in `PunchOutCore.c` now routes through this VM before applying damage, control requests, hitstun, knockdowns, and whiffs.



Debug now shows:



```text

HIT E R F K C O

```



A useful bug was also fixed: the Mac-action VM's mirrored opponent open-window flags were stale.  Body/head punch-window checks now match the actual opponent flag bits from `PunchOutOpponents.h`.



Trace: `docs/fight_contact_vm_trace.csv` generated by `tools/trace_fight_contact_vm.py`.



## v25 update



Added the all-bank opponent profile framework and trace tool.



## V26 bank-2 scheduler VM pass



- Added ROM-derived scheduler rows and candidate `$B196` stream windows for opponent bank 2.

- Von Kaiser and Great Tiger now use the fixed-bank `$B069 -> $0500 -> $B10A/$B139 -> $B196` path instead of explicit scaffold scripts.

- The shared Pattern VM now carries `body_bank`, so bank-0 and bank-2 stream readers can coexist without lying about the source bank.

- Bank-2 frame-code classification is still conservative; this pass proves the scheduler path, not exact Kaiser/Tiger attack semantics.



## V27 bank-2 frame-command binding pass



- Added conservative `$C550` frame-command bindings for bank 2.

- Von Kaiser and Great Tiger now route `$C4E7` frame-code triggers through bank-2 pointer tables instead of the bank-0 table set.

- Added normalized bank-2 `$B196` frame-code emission tracing:

  - Von Kaiser emits normalized `$16/$17` through the modeled `$C4E7` path.

  - Great Tiger emits normalized `$16/$17/$18/$19`.

- Added runtime bindings for common contact codes plus those proven normalized codes:

  - Von Kaiser: `$01 $02 $10 $16 $17 $40 $41`

  - Great Tiger: `$01 $02 $10 $16 $17 $18 $19 $40 $41`

- Added `src/PunchOutBank2FrameCommands.c/.h`.

- Added `tools/generate_bank2_framecmd_data.py`.

- Added `tools/collect_bank2_b196_frame_codes.py`.

- Added `tools/trace_bank2_framecmd_binding.py`.

- Added `docs/bank2_frame_command_bindings.md`.

- Added `docs/bank2_b196_frame_code_emissions.csv`.

- Added `docs/bank2_frame_command_binding_trace.csv`.

- Added `docs/bank2_frame_command_table_audit.csv`.



This is still not exact Kaiser/Tiger parity. The improvement is that their animation/contact frame-command VM now uses their own ROM-derived frame-command tables and proven code set instead of falling back to the bank-0 bindings.



## v28 - bank-2 window classifier



- Added `PunchOutBank2WindowVM.c/.h`.

- Bank-2 `$C550` side effects now feed a contact-window classifier for Von Kaiser / Great Tiger.

- Bank-2 frame order now runs `$C550` before fight contact resolution, so open/attack windows can affect the same modeled frame.

- Added debug fields for bank-2 window class/source/effects/frame code.

- Added `tools/trace_bank2_window_vm.py`, `docs/bank2_window_vm_notes.md`, and `docs/bank2_window_vm_trace.csv`.

- This is still conservative: frame codes are now centralized as replaceable window labels, not claimed exact hitboxes.





## v29 bank-2 contact VM



- Added `PunchOutBank2ContactVM.c/.h`.

- Von Kaiser and Great Tiger now have isolated provisional contact rules.

- Opponent-hit damage is no longer always the generic value for bank 2:

  - Von Kaiser jab: 3

  - Von Kaiser hook: 5

  - Great Tiger jab: 4

  - Great Tiger hook: 6

  - Great Tiger special: 8

- Great Tiger special frames now use a bank-2 avoid override: side-dodge avoids, duck does not.

- Added bank-2 contact debug fields in the render stub.

- Added `tools/trace_bank2_contact_vm.py`, `docs/bank2_contact_vm_notes.md`, and `docs/bank2_contact_vm_trace.csv`.



This still is not exact Von Kaiser / Great Tiger parity. The values are intentionally centralized and marked provisional so the original contact/damage routine can replace them later.





## v30 bank-1 King Hippo scheduler VM



King Hippo now uses the same ROM-shaped scheduler path as bank 0 and bank 2:



```text

$B069 profile loader

-> $0500 scheduler rows

-> $B10A/$B139 selector

-> selected $B196 stream

```



New files:



- `src/PunchOutBank1Scheduler.c/.h`

- `src/PunchOutBank1Streams.c/.h`

- `tools/generate_bank1_scheduler_data.py`

- `tools/trace_bank1_scheduler_vm.py`

- `docs/bank1_scheduler_streams.md`

- `docs/bank1_scheduler_trace.csv`



This removes King Hippo from the generic scaffold-script path, but it does not finish Hippo parity yet. The next step is bank-1 frame-code/window/contact decoding, especially the special vulnerability behavior.





## v31 - bank-1 King Hippo window/contact VM



v31 adds Hippo-specific vulnerability/contact behavior on top of the v30 bank-1 scheduler path.



New files:



- `src/PunchOutBank1WindowVM.c`

- `src/PunchOutBank1WindowVM.h`

- `src/PunchOutBank1ContactVM.c`

- `src/PunchOutBank1ContactVM.h`

- `tools/trace_bank1_window_contact_vm.py`

- `docs/bank1_window_contact_vm_notes.md`

- `docs/bank1_window_contact_vm_trace.csv`



Current modeled Hippo rules:



```text

$15 guarded / idle

$16 guarded recover

$17 attack / hook-like

$18 guarded recover

$19 mouth-open tell

$1A special / heavy attack

```



Contact policy:



```text

mouth-open head/star hit -> opens belly timer, no direct health damage

belly-open body hit      -> 6 damage, 300 score

belly-open star hit      -> 8 damage, 500 score

Hippo hook-like attack   -> 5 Mac damage

Hippo uppercut class     -> 6 Mac damage, duckable

Hippo special attack     -> 8 Mac damage, side-dodgeable

```



This is not final Hippo parity yet. It is the first pass where his nonstandard vulnerability rules live in their own module instead of being forced through generic body/head-open logic.





## v32 - bank-1 frame-command binding



v32 adds conservative King Hippo `$C550` frame-command stream bindings. Bank 1 now uses the same modeled path as bank 0 and bank 2: `$B196` emits `$90`, `$C4E7` normalizes/arms the frame path, and the bank-specific frame-command table loads `$94/$95/$93` for the `$C550` VM.



The bound normalized Hippo frame codes are `01 02 10 15 16 17 18 19 1A 40 41`.



## v33 - bank-3 Bald Bull / Mr. Sandman scheduler and frame-command binding



v33 adds the ROM-derived bank-3 opponent pipeline for:



- Bald Bull demo/attract

- Bald Bull 1

- Bald Bull 2

- Mr. Sandman



Bank 3 now uses the same modeled path as the decoded banks:



```text

$B069 profile loader

-> $0500 scheduler rows

-> $B10A/$B139 selector

-> selected $B196 stream

-> $C4E7 frame-path trigger

-> bank-3 $C550 frame-command table

```



New files:



- `src/PunchOutBank3Scheduler.c/.h`

- `src/PunchOutBank3Streams.c/.h`

- `src/PunchOutBank3FrameCommands.c/.h`

- `tools/generate_bank3_scheduler_data.py`

- `tools/generate_bank3_framecmd_data.py`

- `tools/trace_bank3_scheduler_vm.py`

- `tools/trace_bank3_framecmd_binding.py`

- `docs/bank3_scheduler_streams.md`

- `docs/bank3_frame_command_bindings.md`

- `docs/bank3_frame_command_binding_trace.csv`

- `docs/bank3_frame_command_table_audit.csv`

- `docs/bank3_b196_frame_code_emissions.csv`



Bank 3 still uses conservative pattern classes for live contact windows. Exact Bull Charge / Sandman contact, dodge, star, and damage rules are not decoded yet.





## v34 - bank-3 Bald Bull / Mr. Sandman window/contact VM



v34 adds bank-3-specific window/contact behavior on top of the v33 scheduler and frame-command binding.



New files:



- `src/PunchOutBank3WindowVM.c`

- `src/PunchOutBank3WindowVM.h`

- `src/PunchOutBank3ContactVM.c`

- `src/PunchOutBank3ContactVM.h`

- `tools/trace_bank3_window_contact_vm.py`

- `docs/bank3_window_contact_vm_notes.md`

- `docs/bank3_window_contact_vm_trace.csv`



Current modeled bank-3 rules are provisional but no longer generic:



```text

Bald Bull variants:

$10/$12/$40 -> charge tell / counter-star class

$15/$16     -> hooks

$17/$19     -> heavy/uppercut class

$1A/$1C     -> Bull Charge / special attack



Mr. Sandman:

$15/$16     -> jabs

$17/$18     -> hooks

$19         -> uppercut/heavy

$1A-$1D     -> heavy/special flurry class

$1F/$41     -> recover

```



Contact policy is isolated in `PunchOutBank3ContactVM`, with separate provisional damage/avoid rules for Bull Charge and Sandman heavy attacks.



Important caveat: this is still not exact contact parity. The next exactness step is to translate the original bank-3 contact-byte / vulnerability routines and replace these provisional mappings.



## v35 - bank-4 Soda Popinski / Super Macho Man scheduler/frame/window/contact VM



v35 adds the ROM-derived bank-4 pipeline for Soda Popinski and Super Macho Man:



```text

$B069 profile loader

-> $0500 scheduler rows

-> $B10A/$B139 selector

-> selected $B196 stream

-> $C4E7 frame-path trigger

-> bank-4 $C550 frame-command table

-> bank-4 window/contact VM

```



New generated/added files:



- `src/PunchOutBank4Scheduler.c/.h`

- `src/PunchOutBank4Streams.c/.h`

- `src/PunchOutBank4FrameCommands.c/.h`

- `src/PunchOutBank4WindowVM.c/.h`

- `src/PunchOutBank4ContactVM.c/.h`

- `tools/generate_bank4_scheduler_data.py`

- `tools/generate_bank4_framecmd_data.py`

- `tools/trace_bank4_window_contact_vm.py`

- `docs/bank4_scheduler_streams.md`

- `docs/bank4_frame_command_bindings.md`

- `docs/bank4_window_contact_vm_notes.md`

- `docs/bank4_window_contact_vm_trace.csv`



Soda and Macho are no longer scaffold-script opponents. Their live fight path now uses ROM-derived scheduler/stream/frame-command data plus isolated provisional damage/avoid rules.



## v36 - bank-5 Piston Honda / Mike Tyson scheduler/frame/window/contact VM



v36 removes the final opponent bank from the generic scaffold-script path. Bank 5 now has ROM-derived scheduler rows, `$B196` stream windows, conservative `$C550` frame-command bindings, and a bank-specific window/contact VM for:



- Piston Honda 1

- Piston Honda 2

- Mike Tyson / Mr. Dream



New generated/added files:



- `src/PunchOutBank5Scheduler.c/.h`

- `src/PunchOutBank5Streams.c/.h`

- `src/PunchOutBank5FrameCommands.c/.h`

- `src/PunchOutBank5WindowVM.c/.h`

- `src/PunchOutBank5ContactVM.c/.h`

- `tools/generate_bank5_scheduler_data.py`

- `tools/generate_bank5_framecmd_data.py`

- `tools/trace_bank5_window_contact_vm.py`

- `docs/bank5_scheduler_streams.md`

- `docs/bank5_frame_command_bindings.md`

- `docs/bank5_frame_command_table_audit.csv`

- `docs/bank5_b196_frame_code_emissions.csv`

- `docs/bank5_window_contact_vm_notes.md`

- `docs/bank5_window_contact_vm_trace.csv`



Bank 5 now follows the same VM path as banks 0-4:



```text

$B069 profile loader

-> $0500 scheduler rows

-> $B10A/$B139 selector

-> selected $B196 stream

-> $C4E7 frame-path trigger

-> bank-5 $C550 frame-command table

-> bank-5 window/contact VM

```



Bound normalized frame-code sets:



```text

Piston Honda 1/2:       01 02 10 15 16 17 18 19 1A 1B 1C 1D 40 41

Mike Tyson / Mr. Dream: 01 02 10 11 15 16 17 18 19 1A 1B 1C 1D 40 41

```



The damage/avoid rules are still provisional, but Honda/Tyson behavior is now isolated in bank-specific modules instead of using generic attack buckets.



## v37 - centralized `$B457` Mac-hit contact-byte bridge



v37 continues the contact-byte translation work. The old path only queued `PunchOutContactVM` for Mac body hits; Mac head, counter, and star hits still used the older direct `PunchOutControlVM` `$36` bridge. This version adds `PO_ContactVM_QueueMacHit()` and routes all Mac-hit control reasons through the same translated `$B457` downstream path:



```text

MAC_BODY_HIT    -> contact byte $20 -> freeze 6, $03C5=1, $03CB=0

MAC_HEAD_HIT    -> contact byte $10 -> freeze 3, $03C5=0, $03CB=0

MAC_COUNTER_HIT -> contact byte $60 -> freeze 6, $03C5=1, $03CB=1

MAC_STAR_HIT    -> contact byte $30 -> freeze 9, $03C5=1, $03CB=0

```



The byte selection is still provisional. The important cleanup is ownership: `PunchOutContactVM.c` is now the single replacement point for Mac-hit contact bytes, and `PunchOutCore.c` no longer needs separate direct `$36` routing for head/counter/star Mac hits. `$B457` still writes `$36=$02`, so the selected action-set hint follows the actual RAM write while the debug control reason preserves which hit kind queued the contact.



Updated files:



- `src/PunchOutContactVM.c/.h`

- `src/PunchOutCore.c`

- `tools/trace_b457_contact_vm.py`

- `docs/b457_contact_vm_notes.md`

- `docs/b457_contact_vm_trace.csv`



Next exactness target: find the original upstream contact-byte / hitbox selector tables and replace `ContactByteForHitKind()` with ROM-derived bytes.



## v38 - bank-specific Mac-hit reward hooks



v38 keeps the v37 `$B457` contact-byte bridge and adds the missing reward-side symmetry for decoded opponent banks. Before this pass, only King Hippo could override Mac-hit damage/score before `PunchOutRewardVM` applied the result. Banks 2-5 still used the generic scaffold values.



`PunchOutCore.c` now chains bank-specific `OnMacHit` hooks:



```text

PO_Bank1ContactVM_OnMacHit()

PO_Bank2ContactVM_OnMacHit()

PO_Bank3ContactVM_OnMacHit()

PO_Bank4ContactVM_OnMacHit()

PO_Bank5ContactVM_OnMacHit()

```



Only the active matchup bank changes the hit. The inactive banks return the current hit kind and leave the damage/score override untouched.



New/updated files:



- `src/PunchOutCore.c`

- `src/PunchOutBank2ContactVM.c/.h`

- `src/PunchOutBank3ContactVM.c/.h`

- `src/PunchOutBank4ContactVM.c/.h`

- `src/PunchOutBank5ContactVM.c/.h`

- `tools/trace_bank_hit_reward_hooks.py`

- `docs/bank_hit_reward_hooks_trace.csv`

- `docs/conversion_notes.md`



The current numbers are still provisional. The important structural improvement is that counter/special/star damage and score policy for Kaiser/Tiger, Bull/Sandman, Soda/Macho, and Honda/Tyson are no longer hardwired to the generic reward VM.



## v39 - opponent contact-control bridge



v39 removes another old direct-control path. Mac hits were already owned by `PunchOutContactVM`, but opponent whiff and opponent-hit events still called `PO_ControlVM_QueueInteraction()` directly from the fight core. This pass adds `PO_ContactVM_QueueOpponentInteraction()` and routes those two contact outcomes through the contact VM first:



```text

OPPONENT_WHIFF -> contact bridge -> $36=$08 -> selector hint $02

OPPONENT_HIT   -> contact bridge -> $36=$02 -> selector hint $07

```



This is still a narrow bridge, not a full translation of the upstream opponent-hitbox/contact routines. The useful change is ownership: `PunchOutContactVM.c` is now the single replacement point for Mac-hit contact bytes and opponent whiff/hit selector writes. `PunchOutCore.c` synchronizes the existing control debug fields from contact VM state after the bridge writes.



New/updated files:



- `src/PunchOutContactVM.c/.h`

- `src/PunchOutCore.c`

- `tools/trace_contact_control_bridge.py`

- `docs/contact_control_bridge_trace.csv`

- `docs/b457_contact_vm_notes.md`

- `docs/conversion_notes.md`



Next exactness target: replace the remaining provisional selector/contact bytes with ROM-derived upstream hitbox/contact-byte selection, then narrow the opponent-hit bridge into the actual translated routine path.



## v40 - contact-freeze gate



v40 makes the translated `$B457` hit-stop byte operational. Earlier versions decoded the Mac-hit contact byte into `$0322`, but the core only displayed that RAM byte. `PunchOutContactVM` now exposes `PO_ContactVM_FrameFreeze()`, and `PunchOutCore.c` checks it before running normal fight logic.



Runtime behavior:



```text

$0322 == 0 -> run Mac input, opponent scheduler, window classifier, contact rules

$0322 != 0 -> decrement $0322 and skip normal fight logic for this frame

```



Current provisional hit-stop lengths come from the same centralized v37 contact bytes:



```text

body    $20 -> 6 freeze frames

head    $10 -> 3 freeze frames

counter $60 -> 6 freeze frames

star    $30 -> 9 freeze frames

```



New/updated files:



- `src/PunchOutContactVM.c/.h`

- `src/PunchOutCore.c`

- `tools/trace_contact_freeze_gate.py`

- `docs/contact_freeze_gate_trace.csv`

- `docs/b457_contact_vm_notes.md`

- `docs/conversion_notes.md`



This is still not exact NES pause timing, because the upstream contact-byte selector is still provisional and round-clock pause behavior is not yet translated. It is nevertheless a concrete gameplay correction: contact freeze is no longer just a debug byte.



## v41 update - contact-owned `$60/$61/$70` FX bridge



v41 removes another direct side effect from `PunchOutCore.c`. The translated `$B457` Mac-hit path already writes the contact FX bytes `$60=$81`, `$61=$48`, and `$70=$48` when it completes the downstream `$36=$02` selector write. Earlier versions still set `sound_id=1` directly inside `ApplyMacPunchHit()`.



Now `PO_ContactVM_ConsumeFx()` consumes the `$60/$61` contact latch and returns a small contact FX event. The core maps `PO_CONTACT_FX_MAC_HIT` to the current debug/render sound ID, but the ownership is now correct: contact completion writes the effect request, then the contact VM consumes it. A fallback direct sound remains only when the bank-0/contact VM path is disabled.



Generated trace:



```text

kind,contact_byte,freeze_0322,before_60,before_61,before_70,fx,after_60,after_61

body,20,06,81,48,48,01,00,00

head,10,03,81,48,48,01,00,00

counter,60,06,81,48,48,01,00,00

star,30,09,81,48,48,01,00,00

```





## v42 update - opponent-hit contact FX bridge



v42 extends the v41 FX bridge to the opponent-hit side. Opponent whiff/hit selector writes were already routed through `PO_ContactVM_QueueOpponentInteraction()`, but `ApplyOpponentHit()` still assigned `sound_id=2` directly. Now opponent-hit contact queues a contact-side FX request through the same `$60/$61/$70` latch used by the translated `$B457` Mac-hit path.



Current contact FX mapping:



```text

$60=$81,$61=$48,$70=$48 -> PO_CONTACT_FX_MAC_HIT      -> sound_id 1

$60=$81,$61=$49,$70=$49 -> PO_CONTACT_FX_OPPONENT_HIT -> sound_id 2

```



Opponent whiff remains selector-only and does not queue an FX latch. `ApplyOpponentHit()` keeps a fallback direct `sound_id=2` only when the bank-0/contact VM path is disabled.



Generated trace: `docs/contact_fx_bridge_trace.csv`. The trace now includes Mac body/head/counter/star hits, opponent whiff, and opponent hit.



## v43 contact-freeze clock hold



v40 made the translated `$0322` contact-freeze byte suppress normal fight logic, but `PO_Frame()` still called `PO_RoundFlow_Frame()` before the freeze gate. That meant the round clock could continue ticking during contact hit-stop.



v43 adds a pre-RoundFlow contact-freeze peek:



```text

if fight phase and $0322 != 0:

    hold $0301 clock-temp-stop

    skip RoundFlow clock tick for this frame

    then consume/decrement $0322 through the existing contact-freeze gate

else:

    clear $0301 and tick the normal round clock

```



New code:



```text

PO_ContactVM_IsFrameFreezeActive()

PO_RoundFlow_FrameClockHeld()

ContactFreezeShouldHoldClock()

```



New trace: `docs/contact_freeze_clock_hold_trace.csv`. This still depends on the provisional upstream contact-byte table, but the ownership is now correct: the same `$0322` contact state that freezes Mac/opponent logic also freezes the fight clock.



## v44 contact-owned visual FX bridge



v41/v42 moved Mac-hit and opponent-hit sound IDs onto the contact-owned `$60/$61/$70` FX latch. v44 moves the matching visible hit side effects to the same consumed contact event:



```text

$61=$48 -> PO_CONTACT_FX_MAC_HIT      -> sound_id=1, screen_flash >= 3

$61=$49 -> PO_CONTACT_FX_OPPONENT_HIT -> sound_id=2, camera_shake >= 5

```



`ApplyMacPunchHit()` and `ApplyOpponentHit()` no longer assign these visual timers directly when the decoded/contact-VM path is active. They still use the same fallback helpers when the bank-0/contact VM path is disabled. The new trace is `docs/contact_visual_fx_bridge_trace.csv`.





## v45 visual FX timer ordering



v44 routed Mac-hit flash and opponent-hit shake through the contact-owned FX latch, but `PO_Frame()` still decremented `screen_flash` and `camera_shake` after applying newly consumed contact FX. That shortened a fresh 3-frame flash to 2 visible frames and a fresh 5-frame shake to 4 visible frames on the same rendered frame.



v45 moves visual timer decay to the start of the frame:



```text

old active timer -> decay once before logic

new contact FX   -> apply after contact latch consumption

render state     -> sees the full newly requested timer value

```



Resulting hit-frame values:



```text

Mac-hit flash:       3,2,1,0

Opponent-hit shake:  5,4,3,2,1,0

```



New trace: `docs/contact_visual_fx_timer_order_trace.csv`. This does not change contact ownership or damage policy; it fixes the frame ordering around the v44 visual bridge.



## v46 contact-freeze round-lock clear



v46 clears stale `$0322/$0321` contact freeze when round flow leaves the active fight phase, such as when a knockout transitions into a referee count. This prevents hit-stop that was armed on the knockout frame from being applied after get-up.



Generated trace: `docs/contact_freeze_round_lock_trace.csv`.



## v47 contact-FX round-lock clear



v47 extends the same round-lock cleanup to the contact FX latch. If normal fight logic is locked and `$60/$61/$70` still contain a pending contact sound/visual request, the core clears that latch through `PO_ContactVM_ClearFx()` instead of allowing it to survive into the next active fight segment.



Runtime cleanup now covers:



```text

$0322/$0321 -> contact freeze / hit-stop

$60/$61/$70 -> contact FX latch / last FX code

```



This matters for count/get-up transitions. A stale `$60=$81,$61=$48,$70=$48` Mac-hit FX request or `$60=$81,$61=$49,$70=$49` opponent-hit FX request can no longer fire after round flow returns to the fight phase.



Generated trace: `docs/contact_fx_round_lock_trace.csv`.



## v48 contact-FX full-latch consume



v48 fixes normal active-fight contact FX consumption so `$60/$61/$70` are cleared as one latch after a Mac-hit or opponent-hit FX event fires. This prevents `$70` from keeping a stale last-FX code after `$60/$61` have been consumed.



Generated trace: `docs/contact_fx_latch_clear_trace.csv`.



## v49 contact selector round-lock clear



v46/v47 cleared stale contact freeze and contact FX during round-lock states. v49 extends the same cleanup to contact-owned low-bit selector requests in `$36`.



A knockout/contact frame can leave `$36=$02` pending after the translated `$B457` path selects the hit-reaction action set. If that request survives through a referee count, `PO_ActionSetVM_TrySelect()` can consume it after get-up and force an old hit-reaction stream into a fresh fight segment.



New code:



```text

PO_ContactVM_ClearSelectorRequest()

PO_CONTACT_RESULT_SELECTOR_CLEAR

```



`ClearContactStateIfRoundLocked()` now clears, in order:



```text

$60/$61/$70 -> contact FX latch

$0322/$0321 -> contact freeze / hit-stop

$36 low bits -> pending contact selector request

```



The cleanup is conservative: it only clears `$36` when bit 7 is not set and one of the low selector bits is pending. It does not clear a locked/selected action-set state. Generated trace: `docs/contact_selector_round_lock_trace.csv`.





## v51 contact flag refresh



The translated `$B457` completion path now writes both contact flag bytes every time a Mac-hit contact byte completes:



```text

$03C5 = (contact_byte >> 5) & 1

$03CB = (contact_byte >> 6) & 1

```



Before v51, `$03CB` was only written when the new contact byte had bit 6 set. A counter hit (`$60`) set `$03CB=1`, and a later body/head/star hit could inherit that stale counter flag because those contact bytes did not explicitly clear `$03CB`.



Generated trace: `docs/contact_flag_refresh_trace.csv`.





## v58 contact FX orphan-latch cleanup



v57 made the queue side coherent, but the consume side still ignored malformed/orphan latch states. For example, `$60=$00,$61=$48,$70=$48` had no armed FX event, so `PO_ContactVM_ConsumeFx()` returned no FX and left `$61/$70` stale.



v58 treats those states as cleanup-only events: no sound or visual FX is emitted, but `$60/$61/$70` are cleared together and `last_result` reports `PO_CONTACT_RESULT_FX_STALE_CLEAR`. Valid armed FX still consume normally.



Generated trace: `docs/contact_fx_orphan_latch_trace.csv`.





## v60 contact FX `$70` wait-path guard



v60 protects the `$60/$61/$70` contact-FX latch from transient `$B457` wait-path writes to `$70`. `$70` still receives contact animation/debug codes when the FX latch is idle, but if `$60` is already busy, the wait path preserves `$70` so it continues to match `$61`.



This closes the edge introduced by stricter v59 validation: a valid pending FX latch can no longer be turned into a stale/mismatched latch by an unrelated `$B457` wait-frame `$70` write.



Generated trace: `docs/contact_fx_70_wait_guard_trace.csv`.



## v64 contact FX busy-drop kind



v63 made dropped busy-latch FX visible through `last_fx_drop`, but it stored only the generic `PO_CONTACT_FX_BUSY_DROP` marker. That proved a drop happened, but not which effect was lost.



v64 keeps `last_fx=PO_CONTACT_FX_BUSY_DROP` as the immediate queue result and changes `last_fx_drop` / `dbg_contact_fx_drop` to preserve the actual dropped FX kind:



```text

Mac-hit FX drop      -> dbg_contact_fx_drop = 01

opponent-hit FX drop -> dbg_contact_fx_drop = 02

other FX drop        -> dbg_contact_fx_drop = 03

```



The single-latch behavior is unchanged: dropped FX are not queued or replayed. Generated traces: `docs/contact_fx_busy_drop_trace.csv`, `docs/contact_fx_busy_drop_latch_trace.csv`, and `docs/contact_fx_busy_drop_code_trace.csv`.







## v65 contact FX clear-result classification



`PO_ContactVM_ClearFx()` is used by round-lock/count cleanup to discard pending contact-FX latch state without emitting sound or visual effects. v64 cleared the same RAM bytes correctly, but it reported every cleanup as `PO_CONTACT_RESULT_FX_CLEAR`, even when the source state was malformed.



v65 adds a shared `ContactFxLatchIsValid()` helper and reports cleanup more precisely:



```text

valid armed latch:       $60 bit7 set, $61 != 0, $70 == $61 -> FX_CLEAR

stale/malformed latch:   any other cleared $60/$61/$70 FX state       -> FX_STALE_CLEAR

idle non-FX $70 debug:   preserved, no cleanup result

```



This does not change gameplay, queueing, replay, sound, visual timers, or which bytes are cleared. It only makes round-lock cleanup traces and the debug result code distinguish a valid discarded pending FX event from corrupted/orphan latch state. Generated trace: `docs/contact_fx_clear_result_trace.csv`.



## v67 contact `$B457` queued-payload split



v66 added a busy guard for queued Mac-hit contact requests, but the busy-drop path still wrote `last_contact_byte`. The translated `$B457` completion path also decoded from `last_contact_byte`, so a dropped second hit could still change the first in-flight contact's freeze/flag byte.



v67 separates active queued payload from immediate debug/drop state:



```text

queued_contact_byte     -> decoded by $B457 completion

queued_hit_kind         -> active request metadata

queued_control_reason   -> active request metadata

last_contact_byte       -> debug/result capture

```



A dropped second request can still report `PO_CONTACT_RESULT_B457_BUSY_DROP`, but it no longer changes the pending request that will write `$0322`, `$03C5`, `$03CB`, `$36`, and `$60/$61/$70`.



Generated trace: `docs/contact_b457_queue_payload_trace.csv`.



## v70 update - contact round-lock cleanup aggregate reporting



v70 centralizes the round-lock contact cleanup sequence in `PO_ContactVM_ClearRoundLockState()`.



The same state is cleared as before, but the contact VM now records `last_round_lock_clear_mask` / `dbg_contact_round_lock_clear` so a single frame can show whether cleanup cleared:



```text

01 pending $B457 state

02 contact FX latch

04 contact freeze

08 pending contact selector

```



This fixes misleading debug output where a round-lock frame that cleared pending contact state, FX, freeze, and selector state could be reported only as the final selector clear. Gameplay behavior is unchanged. Generated trace: `docs/contact_round_lock_cleanup_trace.csv`.



## v71 round-lock `$B457` residue classification



v70's aggregate round-lock cleanup mask treated every `$B457` contact clear as pending state. That was too broad: after `$B457` has completed, bytes such as `$CF/$C1/$03C1` can remain as completed-contact residue even though there is no queued contact byte left to cancel.



v71 splits those cases:



```text

01 true queued/in-flight $B457 contact cleared

10 completed $B457 residue cleared

```



`PO_ContactVM_ClearPending()` still clears the same RAM bytes, but it now reports `PO_CONTACT_RESULT_PENDING_CLEAR` only when `vm->pending`, a queued payload, `$03C3`, or the high-bit `$D5/$D7` gate state proves there is active contact work. Residue-only cleanup now reports `PO_CONTACT_RESULT_B457_RESIDUE_CLEAR`. Gameplay behavior is unchanged; this only improves debug/trace truthfulness. Generated trace: `docs/contact_round_lock_residue_trace.csv`.



## v72 contact round-lock cleanup priority



v71 split `$B457` round-lock cleanup into true pending contact cancellation versus completed-contact residue. One reporting edge remained: if residue and another active cleanup class were cleared in the same frame, the aggregate final result still reported residue first.



v72 keeps the same cleanup mask and clears the same RAM bytes, but moves residue to the lowest reporting priority:



```text

pending $B457 clear > contact FX clear > contact freeze clear > selector clear > residue-only clear

```



The mask still exposes all cleanup classes. For example, a frame that clears completed `$B457` residue plus a valid pending FX latch still reports mask `12`, but the final result is now `FX_CLEAR` instead of `B457_RESIDUE_CLEAR`. Gameplay behavior is unchanged; this only makes the primary debug result describe the most active state discarded in that frame. Generated trace: `docs/contact_round_lock_priority_trace.csv`.



## v73 contact residue debug preservation



v71/v72 split true `$B457` pending cancellation from completed-contact residue cleanup, but the shared cleanup helper still erased the normal completed-contact debug fields during residue-only cleanup.



v73 keeps the same RAM cleanup behavior, but preserves the completed contact diagnostics when only residue is cleared:



```text

last_contact_byte

last_hit_kind

last_control_reason

```



True queued/in-flight contact cancellation still clears those fields because that contact never completed. This prevents a same-frame knockdown/count transition from hiding the hit byte/kind that actually caused the round-lock cleanup. Generated trace: `docs/contact_round_lock_residue_debug_trace.csv`.



## v75 `$B457` bad payload guard



The `$B457` completion path now validates that a queued nonzero contact byte is one of the currently translated Mac-hit contact bytes before decoding it:



```text

$10 head

$20 body

$30 star/special

$60 counter

```



Before v75, malformed nonzero queued payloads like `$01` or `$FF` passed the v74 missing-payload guard and still decoded into `$0322`, `$03C5/$03CB`, `$36=$02`, and Mac-hit FX. v75 clears the `$B457` arm bytes and reports `PO_CONTACT_RESULT_B457_BAD_PAYLOAD_CLEAR` instead.



Valid `$10/$20/$30/$60` payloads are unchanged and still flow through the same translated `$B4A2-$B4D1` decode. Generated trace: `docs/contact_b457_bad_payload_trace.csv`.





## v76 `$B457` bad hit-kind queue guard



`PO_ContactVM_QueueMacHit()` now validates its `hit_kind` argument before it chooses a provisional contact byte or checks the `$B457` busy state. The accepted values remain:



```text

00 body

01 head

02 counter

03 star/special

```



Before v76, an unsupported value such as `$04` or `$FF` fell through `ContactByteForHitKind()` as a body hit and armed a valid `$20` queued contact payload. v76 refuses that malformed request, reports `PO_CONTACT_RESULT_B457_BAD_HIT_KIND_DROP`, does not arm `$CF/$D5/$D7/$03C3` from an idle state, and records the rejected hit kind in the per-frame drop sidecar.



Valid body/head/counter/star queue behavior is unchanged. Generated trace: `docs/contact_b457_bad_hit_kind_trace.csv`.





## v77 opponent-control queue guard



`PO_ContactVM_QueueOpponentInteraction()` now validates its `control_reason` argument before writing the provisional opponent selector bridge. The accepted control reasons remain:



```text

06 opponent whiff -> $36=$08, $39=$01, $90=$01

07 opponent hit   -> $36=$02, $39=$01, $90=$01

```



Before v77, unsupported values such as `$00` or `$FF` returned the generic `PO_CONTACT_RESULT_BLOCKED` result. That made malformed caller state look like a normal gameplay block and left no explicit record of which control reason was rejected. v77 reports `PO_CONTACT_RESULT_BAD_OPPONENT_CONTROL_DROP`, writes no selector bridge bytes, does not mutate any active bridge ownership, and records the rejected control reason in `last_drop_control_reason`.



Valid opponent whiff/hit bridge behavior is unchanged. Generated trace: `docs/contact_bad_opponent_control_trace.csv`.





## v78 opponent selector-bridge busy guard



`PO_ContactVM_QueueOpponentInteraction()` now treats the provisional opponent whiff/hit selector bridge as a single-entry contact-owned bridge. If `$36` still contains the currently owned low-bit bridge request and `$36` is not locked, a second valid opponent bridge request returns `PO_CONTACT_RESULT_OPPONENT_BRIDGE_BUSY_DROP` instead of overwriting `$36/$37/$39/$90`.



The dropped request is recorded in the existing per-frame drop sidecar:



```text

last_drop_reason         = opponent whiff/hit contact reason

last_drop_control_reason = rejected control reason

last_drop_hit_kind       = FF

last_drop_contact_byte   = 00

```



If the older bridge was already consumed or replaced before the explicit release helper ran, v78 only drops the stale ownership sidecar and allows the new valid bridge write. It does not clear `$39/$90` in that stale-ownership case because those bytes may already belong to the action-set scheduler or another selector owner.



Generated trace: `docs/contact_opponent_bridge_busy_trace.csv`.



## v79 update - `$B457` selector-busy completion hold



The `$B457` Mac-hit completion path now checks for an already-pending low-bit selector request in `$36` before forcing `$36=$02`. If `$36` still contains an unlocked pending selector request, completion reports `PO_CONTACT_RESULT_B457_SELECTOR_BUSY_WAIT` and keeps the queued contact armed for a later late-frame pass.



This closes the remaining selector-overwrite edge after v78: opponent bridge writes are protected from a second opponent bridge request, and now they are also protected from a simultaneous `$B457` completion. Idle `$36=$00` and locked/consumed `$36` states still complete as before. Generated trace: `docs/contact_b457_selector_busy_wait_trace.csv`.



## v80 update - opponent bridge respects non-owned selector requests



Opponent whiff/hit bridge queueing now refuses to overwrite any already-pending low-bit `$36` selector request, not only a selector request owned by the opponent bridge sidecar. This protects pending Mac-hit `$B457` completions and other selector producers from being silently replaced by a later opponent interaction in the same frame. Locked/consumed selector state (`$36` bit 7 set) is still allowed because ownership has moved to the action-set VM. Generated trace: `docs/contact_opponent_selector_busy_trace.csv`.





## v81 update - Mac-hit queue preserves live opponent bridge ownership



`PO_ContactVM_QueueMacHit()` no longer clears `selector_bridge_owned/selector_bridge_flags36` unconditionally when it arms a `$B457` Mac-hit request. If an opponent whiff/hit selector bridge is still live in `$36`, v81 keeps the bridge owner sidecar intact. The existing v79 completion hold then lets `$B10A/$B139` consume the bridge before `$B457` forces its own `$36=$02` request.



Stale bridge ownership is still dropped at Mac-hit queue time when `$36` has already been locked or replaced. This prevents old sidecar state from later clearing unrelated `$39/$90` bytes, while preserving the live-bridge cleanup/release behavior for true pending bridges. Generated trace: `docs/contact_b457_preserve_bridge_owner_trace.csv`.



## v83 update - `$B457` clear-path stale bridge-owner drop



The stale selector-bridge ownership drop from v82 is now centralized and reused by `$B457` clear paths as well as successful completion. This covers two cancellation/error paths that can occur before the normal `$36=$02` completion write:



```text

PO_ContactVM_ClearPending()

ClearB457PayloadAndRam() for malformed/missing queued payloads

```



The rule is deliberately narrow: if `selector_bridge_owned` still points at a live unlocked `$36` opponent bridge, ownership is preserved so the normal release/round-lock cleanup path can clear the bridge-owned sidecar bytes. If `$36` is idle, locked, consumed, or otherwise no longer matches `selector_bridge_flags36`, only the stale ownership sidecar is dropped; `$39/$90` are not cleared because they may already be scheduler-owned.



Generated trace: `docs/contact_b457_clear_stale_bridge_owner_trace.csv`.



## v87 `$B457` missing-countdown recovery



The v86 recovery covered a lost `$CF` entry gate, but the opposite half of the translated gate pair could still deadlock. With `$CF` present and `$03C3=$00`, `PO_ContactVM_FrameB457()` returned idle even when a queued tuple or the `$D5/$D7` high-bit gates still represented live work. Queue-time logic continued to classify that state as busy, so later Mac hits could not replace or advance it.



v87 checks `B457PendingPayloadIsArmed()` before accepting the `$03C3=$00` idle path. Genuine in-flight state is copied into `last_drop_*`, cleared through the common `$B457` cleanup helper, and reported as `PO_CONTACT_RESULT_B457_MISSING_COUNTDOWN_CLEAR` (`$1A`). No freeze, selector, or FX output is emitted.



Completed-contact residue remains intentionally distinct: `$CF/$C1/$03C1` with no queued tuple, countdown, or `$D5/$D7` high-bit gate still returns idle and remains available to the existing residue/round-lock cleanup path. Normal nonzero countdowns are unchanged.



Generated trace: `docs/contact_b457_missing_countdown_trace.csv`.



## v88 `$B457` missing active-side gate recovery



The remaining provisional `$B4FB` side branch could still strand a VM-owned Mac-hit queue when `$CF` and a nonzero `$03C3` survived but both active-side high bits in `$D5/$D7` were lost. For a queued sidecar produced by `ArmB457Inputs()`, that state has no completion route: the side branch can wait or increase `$03C3` toward five, but it cannot restore an active side or reach the final contact-byte decode. A pending low-bit `$36` request could also hide the malformed state behind the selector-busy hold.



v88 detects that combination before the selector hold, preserves the abandoned queued tuple in `last_drop_*`, clears the common `$B457` arm state, and reports `PO_CONTACT_RESULT_B457_MISSING_ACTIVE_GATE_CLEAR` (`$1B`). It emits no freeze, selector, or FX output and does not clear an unrelated existing `$36` request.



The guard requires a dirty VM queued sidecar. RAM-only `$B4FB` state with no queued Mac-hit payload remains unchanged so a later exact upstream ROM translation can continue to model that branch. Normal `$D5`- or `$D7`-active contacts and the high-bit `$03C3` sound-only path are unchanged.



Generated trace: `docs/contact_b457_missing_active_gate_trace.csv`.





## v90 exact `$B4FB-$B524` staged contact-FX side path



The RAM-only side branch previously used a provisional countdown that incremented `$03C3` but did not reproduce the original output requests or terminal gates. v90 translates the confirmed Rev-A bytes:



```asm

B4FB: AD C3 03    LDA $03C3

B4FE: C9 05       CMP #$05

B500: 90 14       BCC $B516

B502: A5 D4       LDA $D4

B504: D0 ED       BNE $B4F3

B506: A5 D6       LDA $D6

B508: D0 E9       BNE $B4F3

B50A: A5 70       LDA $70

B50C: C9 3A       CMP #$3A

B50E: D0 E3       BNE $B4F3

B510: A9 43       LDA #$43

B512: 85 70       STA $70

B514: D0 CE       BNE $B4E4

B516: CE C4 03    DEC $03C4

B519: D0 D8       BNE $B4F3

B51B: AD D2 05    LDA $05D2

B51E: 8D C4 03    STA $03C4

B521: EE C3 03    INC $03C3

B524: D0 B6       BNE $B4DC

```



`PO_ContactVM_FrameB4FB()` now models the direct `$B454 -> $B4FB` entry, including the first `$47` request when `$03C3` advances from zero. The normal `$B457` path calls the same helper when neither `$D5` nor `$D7` has an active high bit.



The translation now:



- decrements `$03C4` with real 8-bit wrap (`$00 -> $FF`) before deciding whether to reload it from `$05D2`;

- increments `$03C3` only when the timer reaches zero;

- emits `$48-$03C3`, producing staged request codes `$47,$46,$45,$44,$43`;

- at stage five, waits for `$D4=$00`, `$D6=$00`, and `$70=$3A` before emitting the final `$43`;

- uses the v89 one-byte deferred sidecar if `$60` already owns an older coherent FX event, rather than corrupting that latch.



Codes `$43-$47` retain the broad `PO_CONTACT_FX_OTHER` category, but v91 now preserves each exact request byte through consumption and forwards it to the core sound bridge. Their final Uzebox waveform/instrument mapping still depends on translating the downstream bank-11 audio data.



Generated trace: `docs/contact_b4fb_side_fx_trace.csv`.





## v91 exact `$43-$49` contact-FX code bridge



The v90 `$B4FB-$B524` translation correctly queued staged request bytes `$47,$46,$45,$44,$43`, but `PO_ContactVM_ConsumeFx()` returned only the broad `PO_CONTACT_FX_OTHER` category. The core therefore had no way to distinguish the staged requests, and `sound_id` remained unused for them.



v91 keeps the broad category for current visual handling while adding exact-code sidecars:



- `last_fx_code` records the consumed `$60/$61/$70` request byte.

- `ContactFxCodeIsKnown()` recognizes the confirmed bank-11 `$8800` table range `$43-$49`, so orphaned staged `$70` values are cleaned like `$48/$49`.

- `Bank0ContactFxFrame()` forwards the exact consumed byte into `sound_id`. `$48` still produces the Mac-hit flash, `$49` still produces opponent-hit shake, and `$43-$47` now survive as distinct sound-driver inputs without inventing their final Uzebox audio mapping.



The Rev-A dispatch is confirmed through `$AA96`, which selects PRG bank `$0B` and calls `$8009 -> $8280`; all seven `$43-$49` indices have non-null pointer entries in the bank-11 `$8800` request table.



Generated trace: `docs/contact_exact_fx_code_bridge_trace.csv`.





## v93 update - MMC2 scene and opponent-presentation profiles



The raw v92 CHR inventory is now connected to confirmed setup paths. `tools/trace_mmc2_scene_setups.py` validates the Rev-A bytes around `$BF55` callers and records final four-register configurations, including post-helper `$B000` overrides. The most important result is the active-fight setup at `$AB90`: `$AF43` leaves A=`$5D`, X is loaded with `$05`, and MMC2 masks A to bank `$1D`, giving `$B000/$C000/$D000/$E000 = 05/05/00/1D`.



The 16-entry bank-9 table copied by `$BCBE` and applied by `$BD03` is now extracted separately as opponent-presentation data. It contains 11 unique pointer/CHR/OAM asset groups plus five setup variants. The exact mapping from those 11 groups to opponent names is intentionally left open until caller, text, palette, or OAM evidence proves it. Generated metadata: `docs/mmc2_scene_setups.csv`, `docs/mmc2_scene_setups_summary.txt`, `docs/opponent_presentation_graphics_profiles.csv`, and `docs/opponent_presentation_graphics_profiles_summary.txt`.





## v97 live-fight graphics state bridge



`tools/extract_live_fight_graphics_states.py` executes the original Rev-A `$C550` frame-command dispatcher for the current proven frame-binding corpus, then resolves the emitted `$A0/$A1/$B0/$B1` state through `$C890` and each opponent header's three graphics-pointer families. The committed manifests cover 15 fight profiles, 167 bindings, 90 graphics-writing first dispatches, 77 valid no-write first dispatches, 44 unique bank-local pose records, and zero emulation errors. Fixed-address signatures at `$C550` and `$C890` are validated before extraction.



The generated reset-baseline OAM images deliberately remain diagnostics. Family-1 and family-2 records transform persistent OAM, and even family-0 records can depend on common setup or other active layers. Complete live-fight pose sheets require the Mac, opponent, referee, effect, and dynamic MMC2 layers to execute in the original frame order. See `docs/live_fight_graphics_state_bridge_notes.md`.



## v98 live-fight graphics runtime bridge



`tools/generate_live_fight_graphics_bridge.py` now converts the exact v97

manifest into `PunchOutFightGraphics.c/.h`. The flash-resident bridge recognizes

all 167 proven first-dispatch bindings, publishes full graphics state for the 90

writing rows, and identifies the 77 no-write rows without storing empty records.



The core applies the bridge only when a new `$C550` stream starts. Updated rows

publish the `$C890` family, pose-record pointer, and `$A0/$A1/$B0/$B1` through

`PunchOutRenderState`; no-write and unknown lookups retain the last valid pose.

The debug screen exposes the exact state for target testing. See

`docs/live_fight_graphics_runtime_bridge_notes.md`.



## v99 live-fight selector resolver



The generated graphics bridge now also contains 68 conflict-free

`(body bank, matchup, $A1)` selectors derived from the 90 exact writing rows.

When an already-active `$C550` stream reaches a command that arms graphics work,

the core resolves the VM's live `$A0/$A1/$B0/$B1` bytes and updates the

persistent `$C890` family and pose-record pointer.



Unresolved profile/selector pairs have their own result code and preserve the

last valid pose, just like proven no-write and unproven first-dispatch events.

The host harness covers all 167 first-dispatch bindings, all 68 selectors, and

the persistence rules. See `docs/live_fight_selector_resolver_notes.md`.



## v100 complete live-fight selector maps



`tools/extract_live_fight_graphics_selector_maps.py` walks the three graphics

pointer families behind all 15 fight profiles and executes the original `$C890`

renderer for every candidate table slot. The resulting corpus contains 563

slots across 11 shared maps: 556 valid selectors and seven renderer-invalid

holes. Valid coverage is 428 family-0, 28 family-1, and 100 family-2 selectors.



The generated runtime stores each shared map once and aliases the 15

`(body bank, matchup)` profiles onto it. Exhaustive host tests cover all 167

proven first dispatches, all 556 unique valid selectors, 769 valid lookups after

profile aliases, every aliased invalid hole, and rejection of odd, out-of-range,

and unknown-profile selectors. Persistent pose state remains unchanged for all

non-update results. See `docs/live_fight_full_selector_maps_notes.md`.



## v101 ordered live-fight stream/OAM sequences



`tools/extract_live_fight_stream_oam_sequences.py` repeatedly executes the

original `$C550` command dispatcher for all 167 proven bindings. Every command

that leaves `$A0` nonzero immediately invokes the original `$C890` renderer,

and the exact 256-byte OAM result persists into the next command. Traces stop

before their first repeated `($94/$95,$93)` command cursor.



The committed result contains 1,412 ordered dispatches, 940 renderer calls, and

489 unique exact OAM images including reset. A total of 164 streams reach a

baseline control cycle. Three shared `$8DAE` paths stop explicitly on branches

that depend on unset live combat RAM; one Mike Tyson `$FA` renderer return is

labeled as an out-of-map baseline artifact, while the other 939 renderer calls

match the v100 selector maps. The ROM-free host test validates sequence

continuity, cycle boundaries, selectors, byte deltas, and every OAM image. See

`docs/live_fight_stream_oam_sequences_notes.md`.



## v102 persistent live-fight MMC2 CHR-bank bridge



`$C890` owns the MMC2 low-pattern FE shadow at `$A9`; the following NMI writes

that value to mapper register `$C000`. The active-fight reset value is `$05`.

The selector extractor now executes every valid record twice with different

incoming `$A9` values on the negative-`$A0` path. This classifies 397 selectors

as explicit sets and 159 as persistent keeps. The selected values are `$00`

and `$08-$1F`. All 556 probes preserve high-pattern FE shadow `$69=$1D`.



The initial `$C890` branch is also significant: positive nonzero `$A0` skips

the record's CHR-command stage. The generated runtime therefore converts every

such call to a keep even when the same `$A1` would set a bank on the negative

path. Across the 939 selector-validated ordered calls this produces 435 actual

sets and 504 keeps, with resulting banks `$05` and `$08-$1F`.



`PO_FightGraphicsState` now retains the current bank across no-write,

unproven, unresolved, overlay-keep, and positive-`$A0` calls. The bank is

published through `PunchOutRenderState` and shown on the v102 debug screen.

ROM-free tests cover all selector actions, both `$A0` paths, ordered before/

after bank continuity, high-bank invariance, generated freshness, and

warning-clean host compilation. See

`docs/live_fight_dynamic_chr_bank_bridge_notes.md`.



## v104 SPI scanline structural proof



The proposed Punch-Out-specific SPI renderer now has an executable structural

asset path rather than only a timing sketch. `tools/compile_spi_fight_scanlines.py`

compiles all 489 recovered persistent fight OAM states into a versioned POSL

scanline stream (`data/spi/fight_scanlines_structural.posl`). Each nonblank line

uses one count byte plus at most eight four-byte records; blank lines use

1..128-line run opcodes.



v104 also corrects a subtle v103 assumption. NES sprite evaluation must scan OAM

0..63 before applying the eight-sprite limit. Punch-Out's MMC2 latch-control

sprites at OAM 0..2 are hardware-only but still consume those slots. Evaluating

from OAM 3 instead changes the visible first-eight result on 2,183 of the

109,536 recovered state/scanline combinations. The new compiler and exhaustive

host test preserve the exact all-64 selection before filtering latch/cropped

records.



The structural stream contains 195,226 emitted records, occupies 815,517 bytes

of compressed scanline data and 823,365 bytes including its state directory.

The worst nonblank line is 33 bytes (`count + 8*4`). The intended raster uses

two 33-byte local buffers: line N renders from one while SPI sequentially

prefetches line N+1 into the other. At the conservative 20-clock SPI cadence,

33 bytes require 660 clocks of serial time inside a 1,440-clock visible line;

the shifter runs concurrently with useful AVR instructions, so the next step is

an assembly timing harness rather than treating those 660 clocks as pure CPU

cost.



The current four-byte records are intentionally structural (`source X`, raw

attribute, tile, vertically-resolved row), because the source package does not

embed original CHR-ROM graphics. A later ROM-backed finalizer can replace the

last two bytes with resolved 2-bpp row planes without changing stream width or

bandwidth. `tools/render_spi_fight_reference.py` supplies a ROM-free structural

coverage compositor for validating stream order, crop behavior, and parser

semantics.



Regenerate and test with:



```

make spi-video-assets

make host-test

make spi-video-reference

```



## v105 MMC2 latch-aware SPI pipeline



v105 replaces the remaining "assume the current CHR bank" shortcut with an

explicit MMC2 fetch model. `tools/compile_spi_fight_latch_candidates.py` emits a

six-byte POSC correctness stream containing both FD/FE bank candidates plus the

post-fetch latch action. Invisible/cropped sprites are retained only when their

pattern fetch changes the mapper latch. The full 489-state candidate corpus is

1,237,596 stream bytes (1,245,444 bytes including its directory), with a

49-byte worst scanline and 98-byte double buffer.



The six-byte form is a fallback/intermediate asset rather than the intended

raster format. Punch-Out intentionally changes MMC2 state with blank `$FD/$FE`

background tiles, including normally off-screen PPU fetches. The new

`resolve_spi_fight_with_bg_latches.py` consumes an exact 34-background-fetch

schedule per scanline and collapses each visible sprite row back to the desired

four-byte `X/flags/p0/p1` form. Thus the final Uzebox raster does not emulate

MMC2 at all; all mapper behavior is settled offline.



The compiler also measures per-bout working sets instead of assuming all 489

states must reside simultaneously. The largest current six-byte set is Mike

Tyson at 68 states / 255,923 stream bytes, while several early opponents are

only about 25-35 KiB. See `docs/spi_video_mode_v105.md` and

`docs/spi_fight_latch_candidate_profiles.csv`.



ROM-free validation now covers exact MMC2 low/high trigger ranges,

read-then-flip ordering, invisible control fetches, all-64 OAM first-eight

selection, all 34 logical background fetches, POSC binary round-trips, a

synthetic dual-bank pixel finalizer, and per-bout state extraction.



## v106 conservative literal-span raster proof



v106 changes the preferred runtime SPI representation from composited 2-bpp

sprite rows to already-composited horizontal literal spans.  The new ROM-free

`compile_spi_fight_literal_spans.py` proof pessimistically marks every pixel

covered by every visible NES first-eight sprite row as literal, even when the

future CHR-backed compositor may prove that pixel transparent.



Across all 489 states the coverage union is bounded at 64 pixels on a scanline

and at most three separate spans.  A direct 8-bit literal stream therefore has

a hard worst case of 67 bytes (`count + x + length + 64 pixels`) and needs only

134 SRAM bytes for two complete line buffers.  At the conservative 20-clock SPI

cadence this is 1,340 clocks: 93.1% of the 1,440-clock visible interval and

73.6% of the full 1,820-clock Uzebox line.  The final scheduler must use porch

slack, but the complete line budget now has a concrete bound.



This representation removes MMC2, transparency, flips, sprite overlap and NES

background-priority decisions from the AVR raster.  `data/spi/fight_scanlines_literal_spans.pols`

is a real byte-sized proof stream with placeholder literal payloads; a later

ROM-backed compositor can replace those bytes with final color tokens without

changing offsets or bandwidth.  See `docs/spi_video_mode_v106.md`.



### v106 raster-schedule proof



The literal-span mode now has an exhaustive relaxed SPI scheduler.  It fetches

60 bytes during active video at one byte per four pixels (24 clocks).  Only 24 of

109,536 recovered state/scanlines need any tail transfer; the 67-byte worst line

needs seven 20-clock tail bytes and still leaves 240 nonvisible clocks.  A

synthetic frame made entirely from worst-case lines proves sustained throughput.

See `docs/spi_literal_raster_schedule.txt` and `docs/spi_video_mode_v106.md`.


Title/result screen sizing preview (2026-10-09)
--------------------------------------------
Build from `default/` with `make screens`; run `default/SCREENS.UZE`.
This separate six-view preview contains ROM-derived title highlights, KO/TKO
win, loss, and championship examples. Start/Right/A advances, Left/B goes back,
and Select returns to title. It does not yet connect password entry or results
to the fight logic. See `docs/screen_budget.txt` for scope and measured budgets.
`make fight-budget` measures the existing logic independently; its current
67,766-byte flash footprint exceeds the 61,440-byte application area even
before video/audio. The screen preview's free flash is not full-game headroom.
The published fight animation demo `default/PUNCHOUT.UZE` is unchanged.

The screen preview opens all 14 bouts from the match list. Up/Down chooses,
Start/A confirms, B returns, and Select goes to the title. Left/Right browses
the result gallery. Selection stops at the fight handoff.


