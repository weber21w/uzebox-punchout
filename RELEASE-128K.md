# PunchOut — 128 KiB SPI RAM

Distribution: **[dist/128k/PUNCHOUT.UZE](dist/128k/PUNCHOUT.UZE)**
(permanent latest CI-built download:
**[releases/latest/download/PUNCHOUT.UZE](https://github.com/weber21w/uzebox-punchout/releases/latest/download/PUNCHOUT.UZE)**).
Copy that one file to the SD card root and launch it. Keep the filename
`PUNCHOUT.UZE`. All graphics, audio, movies and game data are concatenated
inside the padded cartridge with packrom's `dependency=` support. No runtime
sidecar files are required.

The `triplet-60fps-v8` release builds on the locked-60 FPS 128K Triplet runtime
(`triplet-60fps-v5`), NES scene-flow/training accuracy (`triplet-60fps-v6`),
and NES combat & 1:1 TAS accuracy (`triplet-60fps-v7`), resolving the two
previously documented visual approximations and adding full hardware polish
at 240×192 60 FPS inside the 128 KiB SPI RAM and 61,440-byte flash budgets
(`61,432 / 61,440 B` flash, `8 B` free, `17,478,656 B` cartridge, SHA-256
`ea249bca942a8075a4c86b78474a84a97f34b0c91fe7f258707eb22e82420f7d`):

### Live In-Fight Crowd Animations & Top-of-Ring Clamping (`triplet-60fps-v8`)

- **Balanced Left + Right Whole-Spectator Cheering & NES Starburst Camera Flashes (`src/TripletCrowd60.inc`, `src/TripletPrepare60.inc`)**:
  - Animates 16 whole-spectator column slots interleaved left/right across all 4
    audience tiers (`cols 4..14` on the outer left flank and `cols 66..72` on
    the outer right flank — strictly outside every fighter's combat and
    knockdown horizontal bounds `[18..65]` so `CW_FRONT`/`CW_BACK` never desync
    or gyrate around knocked-down fighters like Super Macho Man) via reversible
    5-row vertical cyclic shifts (`0` extra tile art, `0` SPI RAM, `0` asset
    rebuilds, `0` pixel drift) plus crisp 2-phase NES starburst camera flashes
    (`..WW.. / WWWWWW / ..WW..` → `..WW..` → exact restore) using the verified
    universal `{black, skin, white}` triplet codes (`69`, `147`, `171`) shared
    identically across all 14 fighters and all circuit palette profiles.
  - Uses an action-gated stepper (`(cw_step += 5 + flash) ^ (core.ram[0x18] & 12)`)
    so both spectator bounces and camera flashes strictly alternate across left
    and right flanks and vary across all 4 tiers even with zero player input.
  - Dynamically ramps up activity when the crowd roars (`po_audio_crowd == 1`
    during knockdowns, star hits, and victories: spectator hops speed up 4×
    from every 8 frames to every 2 frames; camera flashes ramp 4× from every 64
    frames to every 16 frames).
  - Runs in idle VBlank slack right before `WaitVsync(1)` only on non-cold
    non-dual-miss frames (`!cw_cold && (opp_hit || mac_hit)`), checks each row's
    live opponent bounding box (`cw_bounds`) before writing `CW_FRONT`/`CW_BACK`
    so overlapping/sliding opponents are never overwritten, automatically
    restores any mid-flash pixels on Round 2/3 `crowd_init()`, and never mutates
    `core.rng` or `core.ram` (preserves 1:1 TAS parity and `0` active-combat
    raster gaps across all 14 fighters on `SLOW` SD).
- **Unconditional Top-of-Crowd Opponent Head Clamp (`src/TripletPrepare60.inc`)**:
  - Applies the visual-only `if (pb0 < pb1 && opp_top + pb0 < 48) opp_top = 48 - pb0; if (opp_top < 0) opp_top = 0;`
    clamp on all active poses (not only `po_down`), preventing head/shoulder
    clipping at the top of the crowd (`y = 48`) during Bald Bull 1/2's 4th Bull
    Charge back-hop (`y = -54..-70`), Piston Honda 1/2's Honda Rush, Great
    Tiger's Tiger Magic, and Mac-KD retreats while preserving Bald Bull's exact
    8-pixel crouching bounce (`pose 18/19`) and `0` active-combat raster gaps.
  - Reclaimed AVR flash cleanly via `#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS`
    guards on write-only diagnostic fields in `src/PunchOut*60.c` overrides
    (`FightContactVM60`, `FramePathVM60`, `FrameCommandVM60`, `Opponents60`,
    `PatternVM60`, `ActionSetVM60`, `RefereeVM60`, `Core60`), keeping
    `61,432 / 61,440 B` flash (`8 B` free), `0` EEPROM symbols, and
    bit-identical standalone builds without `assets/punchout.nes`.
- **Complete 14-Bout Konami TAS Polish (`src/Playable60.c`, `src/TripletMovieUi.inc`, `tools/build_v8_champion_scenes.py`)**:
  - Fixed hands-free Konami TAS mode (`po_demo == 2`) looping indefinitely on
    `scene 25` (*"THE DREAM FIGHT"* shimmer card between Super Macho Man `M12`
    and Mike Tyson `M13`), where opcode `65533` rewound `po_age = 0` every 78
    frames before `tas_go` (`age >= 150`) could trigger.
  - Eliminated the 2–3 frame intro-to-combat handoff glitch in Konami TAS and
    Attract modes (`po_demo != 0`) by switching to `.Lfight_active`
    (`po_scene = po_buffered = 0; SetRenderingParameters(31, 192)`) before
    staging the 512 B TAS tape through isolated `po_triplet_crowd_hash`
    (`0x0400..0x04FF`, avoiding both `.Lmovie`'s live `po_lines` row-pointer
    table and `.Lfight_active`'s `po_ring_lookup` HUD/crowd palette).
  - Aligned Ending `scene 38`'s `y = 160..167` record strip template (`00-00
    00KO`, `build/v8-assets/scenes/scene-38.bin`, `0 B` flash) to
    `scene_record()`'s 6-digit `x = 25` stride using `scene 38`'s exact royal
    blue background, fixing the stray white bar before `-` and clipped `K`.

### Hardware Polish, Attract Mode, Konami TAS & Fast SD (`triplet-60fps-v8`)

- **`.UZE` Boxing Glove Icon (`assets/icon.raw`, `tools/build_triplet_60fps.py`)**:
  - Embedded a `16×16` RGB332 boxing glove icon directly into the `.UZE` header
    (`0x4E..0x14D`, `90/256` non-zero pixels, `8` colors) via `packrom` (`0 B` flash).
- **Instant Title Glove Punch (`tools/build_v8_title_scene.py`, `src/Playable60.c`)**:
  - Merged the Title `START` shimmer, 4-frame glove punch, `"LET'S KEEP IT CLEAN!"`,
    and punch audio (Track 1) directly into Title resource `14` (`0` SD reads /
    `0 ms` load stall on pressing `START`), freeing resource slot `113`.
- **Mac Knockdown Getup Rise Animation (`src/TripletPrepare60.inc`)**:
  - Added the progressive NES bottom-edge rise driven by
    `core.round_flow.referee_vm.getup_health` (`0x43` hidden → `0x3A` → `0x44..0x47`
    → `rh==253` standing at `y=202`) with `"GET UP!"` repositioned to `y=192..199`
    (`0` missed frames across the full getup rise).
- **Multi-Opponent Attract Mode (`src/Playable60.c`, `tools/build_v8_tas_tape.py`)**:
  - Idling on the Title screen for `2,730` fields (`45.5 s`, right after the
    `44.82 s` Title theme ends cleanly) launches automated showcase fights cycling
    across all 14 fighters (`Bald Bull 1 → Glass Joe → Great Tiger → Soda Popinski →
    King Hippo → Mr. Sandman → Piston Honda 1 → Super Macho Man → Von Kaiser →
    Don Flamenco 1 → Mike Tyson → Piston Honda 2 → Don Flamenco 2 → Bald Bull 2`),
    each running up to `1,600` ticks (~`26.7 s`) or early KO, fading cleanly back
    to Title, and returning immediately on any button press (including SNES `A`/`X`/`L`/`R`).
- **Konami Code Hands-Free TAS Playback (`kernel/controllers.s`, `kernel/uzeboxVideoEngineCore.s`, `src/Playable60.c`, `tools/build_v8_tas_tape.py`)**:
  - Added optional 12-bit SNES polling (`-DPO_SNES_12BIT=1`, preserving the frozen
    `default/` 8-bit kernel) so physical SNES `A` works alongside `B`/`Y`.
  - Entering `↑ ↑ ↓ ↓ ← → ← → B A` (or `Y B` / `B Y`) on Title plays hands-free
    Round 1 KO/TKO TAS fights starting from the highlighted opponent (`M00..M13`
    through Ending `27`, `0` damage, `0` active-combat missed frames, `0` late
    movie commits), packed into freed resource slot `113` (`14 × 512 B = 7,168 B`)
    and staged in unused Bank 0 SPI RAM (`24064..24575`). `START` or `SELECT` exits
    to Title with `po_lag_comp` restored.
- **Fast Multi-Sector SD Loading, Controls & Visual/Logic Fixes**:
  - Multi-sector SD reads (`src/TripletMovieSdCalls.s`, `src/TripletMovieSd.c`,
    `src/PlayableBootlib.s`) cut hardware SD load times while maintaining `0`
    late movie commits on `SLOW` SD.
  - Swapped `BTN_Y` (left punch) and `BTN_B` (right punch) to match NES ergonomics,
    aligned entrance/fight ring posts and referee KO/TKO placement, fixed Bald Bull
    ducking height and nighttime jogging staccato/flicker (`src/TrainingRow60.s`),
    fixed `SELECT` hold during between-round coaching, unified `PO_Bank0..5Streams`
    into table-driven `src/PunchOutPatternVM60.c` & `src/PunchOutActionSetVM60.c`,
    and added the authentic NES `$841B` `zero[0xBB] = 0` knockdown reset in
    `src/PunchOutCore60.c` (fixing a Don Flamenco 2 `OPPONENT_COUNT` softlock).

### Authentic Mac Dodge & Opponent Visual Fixes (`triplet-60fps-v8`)

- **Authentic NES Mac lateral dodge animation (`tools/build_v8_mac_assets.py`, `src/Playable60.c`, `src/TripletFast60.s`, `src/TripletPrepare60.inc`)**:
  - Replaces the prior single-pose left/right dodge hold (`po_mac=5, x=-18` /
    `po_mac=6, x=+18`) with the exact NES Bank `$0B` `cmd=5` (left: 34f
    normal / 35f tired / 5f early-return cancel `$53=97`) and `cmd=3` (right:
    35f normal / 36f tired / 7f early-return cancel `$53=96`) multi-pose
    **startup → mid-turn → lean → peak lean (gloves forward) → recovery →
    return hop → landing** sequence with smooth `±1..±23` horizontal glide
    (verified inside `po_lines[0..223]` write guards).
  - Adds the 4 missing NES dodge poses (`108` left-mid, `109` left-peak,
    `110` right-peak, `111` right-recover) plus Mac-layer Mario `"KO!"`
    (`112`, `origin=123, height=79`, 13-row compact speech bubble directly
    above Mario's cap) and 49 new unique compiled Mac rows (`1,133 -> 1,182`
    rows, `19,486 B` flash, every row exact `77` clocks).
  - Reclaims Bank-0 descriptor space without shifting the `11,764` movie
    header by stripping the redundant 22-row Mac-at-rear footer from referee
    count poses `55..78` (`88 -> 66` rows; `PO_TripletReadMac` appends pose
    33's 22-row tail from Bank 0 offset `132` at runtime) and deduplicating
    uppercut-miss poses `99..136` (`38 -> 9` unique poses), fitting all 137
    entries into `3,488 / 3,738` Bank-0 rows (`250` spare).
- **Resolved Joe/Kaiser missing extended-fist report & roster-wide combat/guard restoration (`tools/build_v8_opponent_assets.py`, `src/Playable60.c`, `src/TripletMovieFightLoad.inc`)**:
  - Root-caused the previously unresolved Joe/Kaiser extended-fist report:
    `extract_playable_missing_poses.py` had omitted `a1=26` on Glass Joe
    (`M00 code 21` extended hook/uppercut fist), Von Kaiser (`M01 code 23`
    extended uppercut fist), Don Flamenco 1/2 (`M03/M10`), Piston Honda 2
    (`M07`), and Mr. Sandman (`M11`), plus additional attack poses on Von
    Kaiser (`a1=20, 200`), Don Flamenco 1/2 (`a1=64`), Soda Popinski
    (`a1=62, 72, 208`), and Super Macho Man (`a1=80, 88, 90`), and had
    captured idle-bounce overlays (`192, 194, 196`) during knockdown mode —
    baking the wrong HIGH guard on 8 fighters (including Glass Joe and Von
    Kaiser at Round 1 start) and omitting HIGH guard on 5 fighters.
  - Restores **all 17 of 17** missing in-combat attack finishes across all 14
    fighters (`M00 +a1=26`, `M01 +a1=26,20,200`, `M03/M10 +a1=26,64`,
    `M07 +a1=26`, `M08 +a1=62,72,208`, `M11 a1=26,62`, `M12 +a1=80,88,90`) and
    **100% dual LOW (`base=10`, even `192/194/196`) / HIGH (`base=8`, odd
    `193/195/197`) idle-bounce guard overlays** across all 13 dual-guard
    fighters (`M00..M03`, `M05..M13`; `M04` King Hippo uses a single guard),
    with all 13 updated fight atlases and all 39 rebuilt entrance movies
    (`r1`, `r2`, `r3`) retaining lossless PCR1 crowds, recovery initializers,
    bridged audio continuity, and `late: 0` on SLOW SD.
  - **Lossless Bank-0 chain packing & Mr. Sandman hook pose trade**:
    - Replacing the single-pass scanline overlap packer with a lossless
      `while`-loop chain packer in `tools/build_v8_opponent_assets.py` groups
      scanline chains contiguously without changing `row_pool` length,
      shrinking delta+LZ `pose_descriptors` by ~1.5–1.7 KB on tight fighters
      and unlocking full dual LOW/HIGH guard alongside all 3 added attacks and
      full 2-frame `[58, 204]` victory laughs on both **Soda Popinski (`M08`,
      `40 -> 48`)** and **Super Macho Man (`M12`, `39 -> 47`)** with zero
      runtime C/ASM changes.
    - **Mr. Sandman (`M11`, `41 -> 44`)**: because his 140px baseline atlas
      fills `48,422 / 50,176 B` (`96.5%`) of Bank 1's `row_pool`, adding
      `a1=26` and `a1=62` on top of his 41 poses overflows Bank 1
      (`51,798 B`). Instead, his brief mid-swing passing hook poses (`a1=24`
      in `code 21`, `a1=60` in `code 28`—used nowhere else in Sandman's
      scripts) are replaced by the held extended hook follow-throughs
      (`a1=26`, `a1=62`), with `sel[24]=sel[22]` and `sel[60]=sel[64]` so the
      crouch windup telegraph holds unchanged up to contact while the final
      extended follow-through displays cleanly; likewise, his two 2-frame
      (`33 ms`) `code 17`/`18` head-counter-stun poses (`34 -> 36`, `30 ->
      32`, matching `code 19`/`20`) free ~4.6 KiB in Bank-1 `row_pool` to
      house his full 2-frame `[58, 204]` crouching victory laugh (all
      Dreamland Express uppercut poses `68/70/72/74`, full dual LOW/HIGH
      guard, and all 5 static crowd seeds preserved; `po_missed = 0`).
- **Full-speed Title START shimmer & glove-punch animation (`tools/build_v8_opening_scene.py`, Scene `113`)**:
  - Replaced RGB-keyed triplet palette re-allocation with NES PPU
    palette-slot triplet indexing (`219 / 256` fixed slots, with virtual
    palette slots `32..37` vanishing the two menu cursor gloves at `t=79` in
    zero pixel writes) and fixed the `$A48B..$A4B5` WaitVBlank-before-`$BC1F`
    order (eliminating the bogus 1-frame cyan+cursor-glove glitch).
  - Eliminated all 5-frame shimmer stalls (`3,286..3,381 B -> 0 B` SPI pixel
    writes on all 15 shimmer frames) and the 18-frame black→cyan flash stall
    (`17,712 B -> 4 B`), restoring the full 4-frame glove punch (`pose
    12/14/16/18`) cleanly without skipped poses while shrinking Scene `113`
    from `43,008 B` to `25,600 B` with zero runtime C/ASM changes.
- **1-frame input-lag elimination & VSYNC exit HSYNC skew fix (`src/Playable60.c`, `src/TripletMovieUi.inc`, `kernel/uzeboxVideoEngineCore.s`, `tools/build_triplet_60fps.py`)**:
  - Built with `-DCONTROLLERS_VSYNC_READ=0` so `main()` calls PunchOut's
    8-bit `ReadControllers()` (~290 cycles, atomic `PORTA` `sbi`/`cbi`) right
    after `WaitVsync(1)` / frame publish and immediately before `ReadJoypad(0)`
    (plus once per `po_epoch` during entrance movies for `SELECT` abort &
    soft-reset). Eliminates the stock Uzebox 1-frame-stale controller poll:
    A/B framebuffer tests in `cuzebox-ex` confirmed **`-1` full frame**
    (-16.7 ms) on both Title/menus (`3 -> 2`) and active combat (`2 -> 1`).
  - Replaced the VSYNC exit fallthrough into `sync_end:` in
    `kernel/uzeboxVideoEngineCore.s` with `pop ZL; ori ZL,0x80; out SREG,ZL;
    pop ZH; pop ZL; pop r1; pop r0; ret`, closing the 13-cycle `I=0` window
    before `reti` that can skew HSYNC on heavy frames.
- **Continuous-head entrance HUD compositing across all 42 entrance movies (`tools/build_v8_entrance_frames.py`, `tools/build_v8_opponent_assets.py`)**:
  - Fixed the opponent head/neck vertical slice during all 14 Round-1 entrances
    (`M00`–`M13`, including King Hippo `M04`) and headless walk-outs during all
    28 Round-2/3 returns (`M00`–`M13`).
  - Previously, `compact_hud.crop_rgb()` mapped NES rows `20..35` into Uzebox
    rows `0..15`, painted the compact HUD border across rows `12..15`, and
    dropped NES rows `36..47` (12 full rows through the opponent's face/neck),
    while Round 2/3 overwrote rows `0..15` with the static HUD template.
  - Separating NES BG and OAM layers keeps a pure BG compact HUD (with exact
    native palette fades and live `0:00` timer) and composites OAM sprite
    pixels from NES rows `32..47` continuously onto Uzebox rows `0..15`
    (`y_uze = y_nes - 32`), aligning pixel-for-pixel with row `16` (`y_nes =
    48`, top of crowd) across all 42 movies (`max 202/256` consecutive-frame
    triplets, `late: 0` on all 28 Normal/SLOW Round-1 entrances, `violations:
    []` on all 56 Normal/SLOW Round-2/3 returns, zero flash delta).
- **Clean Title screen & `0..4` lag compensation (`tools/build_v8_title_scene.py`, `src/Playable60.c`, `src/PunchOutMacActionVM60.c`)**:
  - Removed the `UP DOWN ADJUST LAG` helper line from Title screen Scene `14`
    (rows `192..199`) and capped `po_lag_comp` to `0..4` frames (`UP`/`DOWN`
    wrap `0..4` + VM windup clamp at `4`).
- **Playtest polish, authentic per-fighter HUD/crowd palettes, horizontal scanline centering, music buffering & combat/kernel fixes (`src/PlayableMode60/`, `src/2a03_inline60.s`, `src/PlayableAudio60.c`, `src/Playable60.c`, `src/TripletMovieUi.inc`, `src/PunchOutCore60.c`, `kernel/uzeboxVideoEngineCore.s`, `tools/build_v8_opponent_assets.py`, `tools/build_v8_entrance_frames.py`, `tools/build_flow_assets_60fps.py`, `tools/build_triplet_60fps.py`, `tools/triplet_movie.py`, `tools/triplet_movie_dynamic.py`)**:
  - **Authentic per-fighter NES HUD & crowd palettes (`0 B` flash)**: remapped
    each fighter's `PCR1` crowd profile palette across Minor/Major/World/Dream
    circuits (yellow/blue, lavender/green, mint/teal, ice-blue/mint-green HUDs
    plus warm-orange vs peach crowd skins) while keeping every flash
    `po_ring_codes`/`po_ring_inverse` glyph index 1:1, eliminating the
    entrance-to-fight ring/HUD/crowd color snap across all 14 bouts.
  - **Edge-to-edge horizontal scanline centering (`x = 0..1439`, exact `1820`
    clocks)**: shifted `.Ltop`, `.Lscene`, `.Lmovie`, and `.Lbody` active video
    start to exact cycle `301` (overlapping `.Lbody` SPI setup with HSYNC audio
    synthesis and moving `po_mac_row` into the back porch), bringing the
    previously clipped left turnbuckle and Star box border into view and
    eliminating the 26-clock right black bar across Title, Doc screens,
    Training, Movies, and Live Fights (`0` non-1820 scanlines).
  - **Continuous music across Victory/Loss/Ending screen loads + 10× faster
    scene loads**: added 768-byte SRAM audio buffering (`PO_AudioBuffer()`
    reusing idle `po_palette`) with `PO_AudioService()` across SD loops,
    extended resident fight Track 3/4 Victory/Loss prefixes (`85f`/`82f`),
    packed scenes `15..18` at sectors `122..290`, and cached the 14-byte FAT
    partition header after boot `FS_Init()` (cutting ~77 s of loading across a
    full SLOW-SD campaign).
  - **Entrance movie audio collision fix**: forbade placing movie audio streams
    in `PO_T3_COMMAND_BACK` (`122880..130688`), `PO_T3_CROWD_CACHE`, or
    `PO_T3_RING` (`0 / 42` collisions), fixing broken starting fight music on
    Great Tiger (`M05`), Bald Bull 1/2 (`M06`/`M09`), and Mike Tyson (`M13`).
  - **Combo-end stun-lock fix (`src/PunchOutCore60.c`)**: matched NES Bank
    `$07 $820A/$8550` paired-wait order on combo termination and opponent KO,
    eliminating stun-lock deadlocks on Don Flamenco 1 (`M03`), Great Tiger
    (`M05`), and Bald Bull 1 (`M06`) while keeping 1:1 TAS exactness.
  - **Lock-free atomic `GetVsyncCounter()` (`kernel/uzeboxVideoEngineCore.s`)**:
    eliminates 16-bit VSYNC rollover tears during tight movie/wait polling
    without masking interrupts (`0` HSYNC jitter).
  - **UI & presentation fixes**: extended Title Bout cards (`110..112`) from
    `2 s` to `6 s` (`360` frames, `60` rainbow steps) to match the fanfare;
    omitted cramped `"PUSH STRT"` / `"PUSH START"` from Doc pre-fight profiles
    (`39..52`) and Round 2/3 corner screens (`53..80`); regenerated all 28
    Round 2/3 entrance HUD strips from pure NES BG (filled white stamina bars +
    real hearts); centered Little Mac's `"GET UP!"` knockdown text (`raw_x =
    69`, dead-center `119.5 / 240 px`).
  - **End-of-round blinking timer, crowd fade-out, Honda star pose & live
    between-round typing (`src/Playable60.c`, `tools/build_v8_opponent_assets.py`,
    `tools/build_flow_assets_60fps.py`)**:
    - Populated HUD glyph slots `45` (solid panel background `0x55`) and `46`
      (panel colon `:`) inside the unused `7120..7151` ring buffer padding so
      end-of-round `3:00` blinks all 4 cells cleanly to the circuit HUD panel
      color instead of black squares.
    - Eliminated vertical stripes across the HUD and crowd during fight
      `fade_out()` by placing the temporary 320-byte fade inverse map in
      dead fight-only `po_triplet_crowd_hash` (`0x0400..0x053F`) and deleting
      `fade_swap()`, which previously overwrote live `po_ring_lookup` HUD/crowd
      palettes (`0x0B40..0x0C77`) with `core.ram`.
    - Cleared baked-left-only 1-sprite star-overlay selectors `0xC8`/`0xCA` to
      `255` on Piston Honda 1 (`M02`) and Piston Honda 2 (`M07`), matching
      Bank 3/4/5 peers (`M06/08/09/11/12/13`) so star hits from right-head or
      body punches hold Honda's hit pose cleanly without snapping/mirroring.
    - Rebuilt all 28 between-round corner scenes (`53..80`) from exact NES
      `$A88A` execution: empty speech boxes → Doc Louis multi-page typewriter
      with authentic NES Bank-8 2A03 `$0A` voice SFX → 32-frame pause →
      Opponent taunt typewriter with lower-pitched `$0B` voice SFX →
      `65529` loop-point opcode into the steady-state portrait animation loop
      (stopping typing SFX cleanly if `START` is pressed mid-sentence).
  - **NES-exact knockdown, count, get-up & return-to-fight timing, music, crowd
    & SFX (`src/Playable60.c`, `src/PunchOutRoundFlow60.c`,
    `src/PunchOutRefereeVM60.c`, `src/TripletPrepare60.inc`)**:
    - Audited against NES Bank `$0B` (`$9C50..$9FB0`) and fixed all knockdown
      music, crowd, SFX, and referee/walk-in timing discrepancies while
      preserving 1:1 TAS gameplay parity (`first_diffs: {}`):
      - **Fight music restart & `"FIGHT!"` SFX**: Track 0 fight music now
        restarts immediately at the shared `$9D30` `"FIGHT!"` beat
        (`hold_frames == 254`: `+477` opp get-up / `+263` Mac get-up, ~1.6–1.9 s
        earlier than before) accompanied by Mario's `"FIGHT!"` voice chirp
        (`SFX #13`, 1 frame later) and raised-hand pose (`po_mac = 68`).
      - **Knockdown music & fall SFX onset**: fight music stays playing until
        NES `$9DE0` (`+56` opp KD → Track 1) and `$9E58` (`+77` Mac KD → Track
        2); removed the spurious frame-0 dual-channel whistle (opponents' native
        Bank 0..5 scripts already emit `$F1 = 2` / `$F1 = 1` on channel 1), and
        added exact Mac fall whistle (`SFX #2` ch0 at `+11`) and canvas thud
        (`SFX #1` ch0 at `+76`).
      - **Crowd cheer PCM (`po_audio_crowd`)**: added missing crowd cheer on
        Mac knockdown (`+60`), and stopped crowd cheer at NES `$9EFA` (22 frames
        after `"FIGHT!"`, right before the walk-in) on both Opponent and Mac
        get-ups instead of lingering through the entire walk-in.
      - **Referee count, `GET UP!` flash & walk-in sync**: synced Mac KD
        referee walk-in (`+112..+152`), `GET UP!` flash onset (`+190`), count
        beeps (`SFX #16`), and count poses (`69..78`, capped at 10) to the
        authentic NES `decision_score_hi`/`getup_gesture_timer` cadence (fixing
        the 1-full-count display/audio lag); synced Opponent KD referee walk-in
        and count beeps (`rf_t == 15`) to `$BB == 1` (eliminating the spurious
        `"1"` beep on 3KD TKO and holding Mario's count pose only while
        `$BB == 3`); and unified Opponent get-up walk-in with the exact NES
        46-frame `$9D16` Mac walk-in (`rf_t` `46 -> 0`).
  - **Audio channel, visual continuity, scoring, bicycle skyline & Mac KO /
    opponent victory fixes (`src/PlayableAudio60.c`, `src/Playable60.c`,
    `src/TripletPrepare60.inc`, `src/PunchOutCore60.c`,
    `src/PunchOutRoundFlow60.c`, `src/PunchOutGameplayRam60.c`,
    `src/PlayableMode60/videoMode.s`, `src/TrainingRow60.s`,
    `src/TripletMovieUi.inc`, `tools/build_v8_opponent_assets.py`,
    `tools/build_v8_entrance_frames.py`, `tools/build_flow_assets_60fps.py`)**:
    - **2A03 noise channel, crowd PCM & opponent punch SFX**: fixed
      `PlayableAudio60.c` `publish()` inline ASM (which previously overwrote
      `ApuNoiseReload8` with `mode` and never wrote `ApuNoiseAmp`, silencing
      the entire 2A03 noise channel and breaking crowd PCM) and swapped the
      inverted `core.sound_id` (`0x48 -> 128` stop whoosh, `0x49 -> 3`
      opponent punch hit) plus Star Punch swing `#5` at `mt == 44`.
    - **Get-up head HUD-occlusion clamp (`src/TripletPrepare60.inc`)**: added a
      visual-only `opp_top` clamp keeping every opponent's top opaque row at
      `>= 48` (below the compact HUD) during get-ups and high jumps (zero
      gameplay/TAS/RNG impact); also audited Glass Joe across all 42 poses and
      251 live KD/get-up frames confirming `0` interior transparent crowd-bleed
      rows.
    - **Seamless entrance-to-fight handoff**: fixed `.Lmovie` pixel-239 width
      (`1437 -> 1440` clocks in `videoMode.s`), stripped the bottom 5 rows of
      turnbuckle posts (`y = 48..52`) from all 42 entrance movies using each
      frame's live floor shade so nothing disappears at fight start, aligned
      entrance HUD health-bar row 4 to live `hud()`, and moved `movie_clock()`
      in `movie_prime()` to eliminate the 1-frame `0:01 -> 0:00` clock glitch.
    - **True 1-pixel smooth bicycle skyline at locked 15 Hz**: added a
      cycle-exact `.Lscene_row` split at row 78 (`po_scene_split`) in
      `videoMode.s` (separating 2 Bank-1 sky buffers from 2 active buffers)
      plus 3 pre-shifted 1-px sky phases (`TrainingRow60.s` +
      `build_flow_assets_60fps.py`), upgrading both Res `22` (Minor Day) and
      Res `23` (Major Night) to exact NES **1 px / 8 frames (`7.50 px/s`)**
      while keeping `[4, 4, ...]` locked 15.0 Hz cadence, `1820`-cycle
      scanlines across all 160 rows, and `0` SD reads.
    - **Don Flamenco 1 (`M03`) glove uniformity**: unified `M03`'s split blue
      glove palette (`236 -> 227`) across all poses (matching `M10`'s uniform
      gloves and freeing ~3 KiB in Bank 1).
    - **Clean end-of-round & Round 2/3 audio**: silenced music during
      `PO_ROUND_FLOW_PHASE_BETWEEN_ROUNDS` (`track = 255`) and re-captured all
      28 Round 2/3 entrance movies with Bank 8 audio RAM zeroed so every
      return starts cleanly on the Round 2/3 bell with zero leftover Round 1
      fight notes.
    - **NES-accurate decision scoring (`src/PunchOutCore60.c`,
      `src/PunchOutGameplayRam60.c`)**: matched NES Bank `$07` point values
      (`+10` normal punch instead of `+100`, `+500` star punch, `+100` star
      award, `+1000` opponent knockdown including trade KD).
    - **Great Tiger (`M05`) Tiger Magic leg & guard stability**: rebuilt
      `a1=128` (`pose 30`) on high-guard `base=8`, added `a1=203` (`base=8 +
      ov=202`, redirected from `202` when `hi == 1`) so pre-Magic turban
      flashes differ by only the 4-pixel gem with `0.0%` leg/glove flicker,
      and rebuilt post-Magic dizzy `a1=204` (`pose 12`) in-place on tucked-leg
      `base=10`.
    - **Mac count-out `"10"` → `"KO!"`, unclipped opponent victories (14/14
      fighters) & corner `SELECT` typing sync**: Mac count-out (`count >= 10`)
      enters `PO_ROUND_FLOW_PHASE_VICTORY` (`winner = OPPONENT`), holding
      Mario's `"10"` bubble for 20f → Mario `"KO!"` (`$F0 = 14`, rendered on
      the independent Mac layer as slot `112` so opponent-layer rows `81..232`
      are 100% untouched with zero waist/leg/foot clipping on any fighter) at
      `age = 45` → `$BB = 255` at `age = 46` → `$F0 = 21` at `age = 71` → Loss
      screen at `age = 373`. **All 14 of 14 fighters** now run full authentic
      NES opponent victory animations (`M00`–`M13`), including full 2-frame
      `[58, 204]` laughs/flexes on **Soda Popinski (`M08`, `40 -> 48`,
      `seed_keys = []`, `tm_batch = 32`)**, **Mr. Sandman (`M11`, `41 -> 44`,
      `34 -> 36` / `30 -> 32` swap preserving all 5 static crowd seeds)**, and
      **Super Macho Man (`M12`, `39 -> 47`, `seed_keys = []`, `tm_batch =
      32`)** with `late: 0` on SLOW SD. On between-round corner screens
      (`53..80`), pressing or holding `SELECT` arms Doc's heal (`$03D8 = 0x81`)
      immediately while keeping Doc/opponent typewriter text at 1× speed synced
      to the 2A03 `$0A`/`$0B` SFX until opcode `65529` sets `po_corner_loop =
      1`, after which the steady-state portrait loop speeds up 3×.
    - **Authentic NES DPCM laugh playback (`$F3 = 2..7`) & Super Macho Man
      60 FPS entrance pec vibration (`src/2a03_inline60.s`,
      `src/PlayableAudio60.c`, `src/PlayableAudio.h`, `src/Playable60.c`,
      `tools/build_triplet_60fps.py`, `tools/build_v8_entrance_frames.py`,
      `tools/build_v8_opponent_assets.py`)**:
      - Decoded NES DMC laugh samples `$F3 = 2..7` directly from
        `assets/punchout.nes` PRG `$EC00..$F3B0` (matching NES Bank 8's exact
        5-frame `$4015 = 15` gate on `2/3/5` and natural lengths on `4/6/7`,
        downsampled to `1/6 HSYNC` = `2,622 Hz`, `94%–99%` spectral energy)
        and packed them plus a 6-entry directory and 15 B of `0x88` silence
        into the three unused 250-byte Bank-0 Mac descriptor plane tails
        (`4036..4285`, `7774..8023`, `11512..11761`) — preserved across all
        14 fights and 42 movies with zero extra SPI RAM.
      - Added `po_pcm_reload` (`6` for DMC laughs, `8` for crowd cheer) to the
        inline 2A03 mixer (`src/2a03_inline60.s`) at **exact 0-cycle delta**
        (`0` non-1820 scanlines during active DPCM laughs) and wired NES Bank 8
        `$8025` 14-frame `2 -> 3 -> 4 -> 5 -> 6` chaining + `7` + `0x80` stop
        in `PlayableAudio60.c` / `Playable60.c`, restoring authentic live
        combat/victory DPCM laughs for **Bald Bull 1/2 (`M06`/`M09`)**, **Soda
        Popinski (`M08`)**, **Mr. Sandman (`M11`)**, and **Super Macho Man
        (`M12`)**.
      - Captured every 2–3 frame (`12 Hz`) `a1 = 58 <-> 204` rapid chest
        vibration toggle during Super Macho Man's (`M12`) Round-1 entrance
        (`t = 214..302` & `670..758`) into `m12-r1.hud.bin` (`peak_pair =
        122/256`) and enabled `tm_batch = 32` (`fifo_bytes = 2048, seed_slack =
        256`), delivering all **210 / 210** commits (including all 40 rapid
        60 FPS pec-vibration toggles) at `late: 0` on SLOW SD.
    - **V8 combat SFX overhaul, between-round knockdown bruises, tear-free
      3-buffer bicycle skyline & ATmega644 SPI `WCOL`-free scanline engine
      (`tools/build_triplet_60fps.py`, `tools/build_flow_assets_60fps.py`,
      `src/PunchOutCore60.c`, `src/Playable60.c`,
      `src/PlayableMode60/videoMode.s`)**:
      - **NES-accurate combat SFX (`build_v8_sfx()`, `5,985 / 6,184 B` inside
        Bank-0 `12288..18471`, preserving all 42 movies' `>= 18472` payload)**:
        scaled 2A03 Noise to `volume * 2` (`0..30`, fixing `-7.2 dB` weak
        Block `$F0=4`, Whoosh `$F0=6/7`, Dodge `$F0=17`, and Title Boom
        `$F0=24` against the nonlinear NES mixer); restored `f00`
        hardware-envelope attack (`env = 15` on trigger start across 11 SFX
        including Mac head hit `$F0=8`, Duck `$F0=23`, and opponent attack cues
        `$F1=6/8/11/12/13/19/21`); pre-conditioned fight-music `sweep_div = 7`
        phase on `$F0=3/4/8/19` & `$F1=7` (restoring the meatier `98 -> 112 ->
        146 Hz` bass punch sweep on `$F0=3`) and muted `step >= 32768` Nyquist
        wrap-around aliasing. In `PunchOutCore60.c` / `Playable60.c`, removed
        the duplicate contact-frame `$F0=4` (letting all 14 fighters' native
        ROM block scripts emit one clean full-volume `$F0=4` without
        double-triggering), moved Mac's punch whoosh (`$F0=6`), dodge
        (`$F0=17`), duck (`$F0=23`), and star startup (`$F0=22`) onto a compact
        10-byte `PROGMEM` table at action start (`PO_MACACTION_RESULT_STARTED`)
        with `core.sound_id` applied last so `$F0=3` is never clobbered on
        trades, and added `ApplyOpponentHitFx()` on fatal blocks.
      - **Between-round knockdown bruises (`53..80`)**: decoded exact NES Bank
        13 `$A85E`/`$BBC3`/`$BD20` bruise rules directly from `punchout.nes`
        into two `result_patch()` patch slots per corner scene (header bytes
        `272..275`, `0` extra SPI RAM, `0` extra SD sectors, `0` portrait
        animation overlap across all 14 fighters): `core.mac_knockdowns >= 1`
        draws Little Mac's 1 black eye in Round 2 (`$04`) and 2 black eyes +
        bruised face in Round 3 (`$34`); `core.opponent_knockdowns >= 2` draws
        each fighter's authentic bruised portrait (e.g., Glass Joe swollen eye,
        Piston Honda 1/2 cheek bandaid, Don Flamenco 1/2 missing toupee, Great
        Tiger, Bald Bull 1/2, Soda Popinski).
      - **Tear-free 3-buffer bicycle skyline (`Res 22` & `Res 23`)**: upgraded
        `finalize_training_v6()` from 2 to 3 Bank-1 sky buffers (`0`, `6240`,
        `0x8000`, `cur_sky = cyc % 3`, `off_sky = (cyc + 1) % 3`), eliminating
        the live-buffer overwrite on even jobs (`22/36 -> 0/60` tear frames on
        Res `22`, `0/48` on Res `23`, exact monotonic `+1 px` every 8 frames).
      - **ATmega644 silicon-accurate SPI timing (`videoMode.s`)**: raised every
        `OUT SPDR -> OUT SPDR` gap in `.Lfight_active`, hidden prefetch,
        `.Lcrowd_switch`, `.Lscene_seek`, and `.Lmovie` to `>= 17` gap cycles
        (`18` clocks write-to-write) using a shared 17-cycle `.Lw17_top` helper
        with exact 0-cycle scanline compensation (`0` hardware `WCOL` across
        Title, Fight, Corner, Entrance Movie, and Training; exact `1820`-cycle
        scanlines; eliminates top-edge scene seek artifacts and entrance movie
        `WCOL`s while saving flash).
- **Mac hitstun pose height, HUD left border symmetry, and NES-exact punch SFX timing (`src/Playable60.c`, `assets/hud/fight-hud.png`, `tools/compact_hud.py`, `tools/build_v8_opponent_assets.py`, `tools/build_v8_entrance_frames.py`)**:
  - **Authentic NES Mac hitstun (`PO_MAC_HITSTUN`)**: Replaced the misplaced
    mid-air Star Punch descent poses `8`/`9` (ROM `43`/`44`, `y = 123`/`131`,
    31 px above the ring floor) with the exact NES Bank `$0B` `$9C50`/`$9C7A`
    hitstun sequence using compiled poses `14` (ROM `47`, `y = 153`, 6f) ->
    `15` (ROM `48`, `y = 161`, 3f) -> `16` (ROM `51`, `y = 170`, 30f), plus
    heavy/uppercut knockback `po_mac_y = -32/-16` for `r >= 18` and exact
    hit-frame `previous_mac` preservation (`r & 128`).
  - **Symmetric HUD left stamina-panel border**: Fixed the off-by-one
    `range(72, 192)` -> `range(73, 192)` wipe in `compact_hud.py` /
    `fight-hud.png` and restored `x = 72` (`tx = 24`, triplet `79`) black
    pixels on rows `12`, `13`, and `15` across all 14 fights and all 42
    entrance movies, matching the right border at `x = 192` (`16/16` rows).
  - **NES-exact Mac punch `$F0=6` timing**: Moved `$F0=6` out of punch
    frame-0 windup (`mt = 21..23`) to exact NES Bank `$0B` `$9A27`/`$9A67`/
    `$9AAA`/`$9B4A` timing (`mt == 15` with `!punch_connected`, 3 frames before
    contact), keeping windup silent and cutting off `$F0=6` before the swoosh
    peak on landed (`$F0=8`) and blocked (`$F0=4`) punches while preserving
    the full whiff swoosh on misses.
  - **Circuit Champion full boots (`tools/build_v8_champion_scenes.py`,
    `build/v8-assets/scenes/scene-{19,20,21}.bin`)**: Restored the bottom
    8 px (`y = 208..215, x = 0..71`) of Mac's boots directly from the real NES
    `$B957` render across all three Circuit Champion screens (Minor `19`,
    Major `20`, World `21`; `80/93/99` of `256` triplets, `0 B` flash, `0`
    extra sectors), which `build_playable_scenes.py` had previously wiped when
    clearing `x = 0..240` for the `00-00 00KO` strip at `x = 75..165`.
- **Flash reclamation (`src/PlayableStorage60.h`, `src/PlayableStorage60.c`, `src/Playable60.c`, `src/PlayableAudio60.c`, `src/TripletPrepare60.inc`, `src/TripletMovieUi.inc`, `src/TripletMovieFightLoad.inc`, `src/TripletMovieDecode.inc`, `src/PunchOutCore60.c`, `src/PunchOutRoundFlow60.c`, `src/PunchOutGameplayRam60.c`, `tools/build_triplet_60fps.py`)**:
  - Deduplicated `PO_PackedReadDyn`/`PO_PackedWriteDyn` to single `extern`
    definitions, inlined constant-address `PO_PackedRead`/`PO_PackedWrite`
    and `PO_RamRead8`/`PO_RamWrite8` calls, nibble-packed `po_mac_star_miss`,
    unified the left/right dodge curves into one 42-byte PROGMEM table,
    replaced `po_ring_digits`/`po_ring_bars` table reads with direct index
    arithmetic and narrowed `ring_tile`/`ring_digit` to `uint8_t col`,
    removed `fade_swap()` and unused mirror fields, replaced 16-bit
    score/clock/wrap divisions (eliminating libgcc `__divmodhi4` /
    `__udivmodhi4`), unified victory pose branches and cached volatile
    `po_mac`/`po_mac_x`/`po_opponent`/`po_age`/`po_pose`/`po_x`, had
    `PO_AudioInit()` reuse `PO_AudioStop()`, removed redundant pack-time
    header checks, hoisted `HandleGetup()` to a single call site, narrowed
    `hud()` stamina math to `int8_t` and controller `held`/`pressed`/`old` +
    `buttons()` to 8-bit bit-reversal, matched corner scenes via `po_next == 8`,
    and shared `.Lw17_top` in `videoMode.s` — keeping total flash at **61,402 B**
    (**38 B free**) with all fixes linked.

### NES Combat & TAS Accuracy (`triplet-60fps-v7`)

- **Authentic Round 1 starting hearts (`$05A6`) for all 14 fighters (`src/TripletCrowd60.inc`, `src/PunchOutRoundFlow60.c`, `src/PunchOutCore60.c`)**:
  - Replaces the previous hardcoded `20` Round 1 hearts across all 14 fighters
    with each opponent's exact NES `HeartTable[0]` (`$05A6`) value
    (`[20, 20, 50, 10, 9, 77, 15, 20, 8, 15, 15, 40, 15, 15]`) and authentic
    `HeartRecover` digits (`$05A7..$05A8 -> $032D..$0330`).
- **Special knockdown flag `$03CB` (`src/PunchOutRefereeVM60.c`)**:
  - Clears `$03CB` on opponent knockdown (`$8481`) and writes `$03CB = 1`, `7`,
    or `9` from the refill high nibble (`$B385`), restoring Von Kaiser's KD #1
    instant Star-KO vulnerability (`$03CB = 1`), forced star-guard windows
    (`$03CB = 7`), and Bald Bull 2's normal-punch KO immunity (`$03CB = 9`).
- **Bald Bull 2 (`$03CB == 9`) normal-punch KO immunity**, **Mac low-HP
  `Boost(0)` (`$852B`)**, **Mac getup flags (`$03C5` & `$03CB = 1`)**, and
  **deterministic fight-entry alignment + 3-frame TAS-safe `SELECT` pause**
  all remain intact.

### 60 FPS Combat Runtime (`triplet-60fps-v5` / `v6` / `v7` / `v8`)

- **Cycle-counted AVR ASM hot path (`src/TripletFast60.s`)**: fuses opponent
  row streaming + on-the-fly X-shift (`PO_TripletStreamWrite`), direct 3-plane
  bank-0 Mac reads with X offset and automatic 22-row referee tail append
  (`PO_TripletReadMac`), ASM LZ/delta pose decode (`PO_TripletDecode`), and
  fused SPI crowd decode, blend, and encode kernels at strict >=17-clock SPI
  spacing.
- **Per-buffer command caching & single-pass crowd compositing
  (`src/TripletPrepare60.inc`, `src/TripletCrowd60.inc`)**: reuses the live
  front buffer with zero SPI writes on unchanged frames, hoists crowd overlap
  checks, writes merged dirty spans in one pass, and defers bank-0 crowd cache
  writes off cold frames onto the next idle same-pose frame.

### NES Scene-Flow, Between-Round & Training Accuracy (`triplet-60fps-v6`)

- **Between-round corner flow**: once-per-bout `SELECT` health recovery on Doc
  Louis's corner screen (`53..80`) with 3× corner animation feedback and real
  NES `SelRefill`, Rounds 2/3 NES `HeartTable` minimums and `HeartRecover`
  reloads, flashing `3:00` bell + ring `fade_out()`, and distinct authentic
  NES Round 2 (`53..66`) and Round 3 (`67..80`) corner advice/taunts for all
  14 fighters.
- **Locked-15 Hz 4-buffer bicycle/training animation (`src/TrainingRow60.s`,
  `tools/build_flow_assets_60fps.py`)**: both training scenes (`22`, `23`) run
  at locked **15.0 Hz** (`4` VSyncs/job, `0` SD reads, `1820`-cycle scanlines)
  with exact NES **12:1** parallax, 13-row Hudson River water perspective,
  exact 25.6 s skyline halt + `"PUSH START!"` sky box, and exit `fade_out()`.
- **Broader campaign accuracy**: authentic NES `$A10D`/`$AE28` loss demotion
  table (including Mike Tyson 1-loss Game Over), exit fades across campaign
  cards, and authentic `$ADDA` rainbow shimmer on Dream Fight (`25`) and Title
  Bout cards (`110..112`).

Prior December 9 fixes retained in this cartridge:

- Mac's exhaustion recovery refills hearts using the original opponent profile.
- Entrance music continues into the fight at its existing position without
  resetting song or oscillator state.
- Mac's raised-arm victory pose retains the outer foot pixels left by the
  preceding pose, matching the original persistent tile update.

The cartridge includes all 14 opponents, all three rounds, the original menus,
championship transitions, both training scenes, results and endings. EEPROM
code is absent from the executable.

Runtime SPI RAM is **131,072 bytes**. The program occupies **61,432 bytes** of
the 61,440-byte application area, leaving **8 bytes** free. The complete
cartridge occupies **17,478,656 bytes** on the SD card; the RAM limit does not
limit its embedded asset payload.

SHA-256:

```text
ea249bca942a8075a4c86b78474a84a97f34b0c91fe7f258707eb22e82420f7d
```

(Prior releases preserved for rollback: `v7` at
`build/triplet-60fps-v7/PUNCHOUT.UZE`, SHA-256
`11afcfe8cf59046398c234b830ae3a80050114312ff87edd6b549004b1bb907d`; `v6` at
`build/triplet-60fps-v6/PUNCHOUT.UZE`, SHA-256
`ab4d9b5ade4b005aced17a35ebbae20f18be4ac5e0c96321b843ee32f967a258`; `v5` at
`build/triplet-60fps-v5/PUNCHOUT.UZE`, SHA-256
`386ee5fe6da0e9f5b6edeea1279d409f63fa234c3a36a32bfd1cee94a72a4a4f`; original
December 9 ROM at `build/triplet-60fps-baseline/dist-128k-dec09-PUNCHOUT.UZE`,
SHA-256 `d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea`.)

The [v8 release summary](build/triplet-60fps-v8/release_summary.json) binds
this cartridge, program, independent bit-for-bit source rebuild, and fresh
runtime verification across both normal and SLOW SD timing:

- **v8 visual & dodge/punch accuracy** (`test_visual_v8_accuracy.py`, SLOW SD):
  - Exact frame-by-frame `(po_mac, po_mac_x)` match vs NES Bank `$0B` for
    Left Dodge (34f), Right Dodge (35f), Left Early-Cancel (`$53=97`, 5f),
    and Right Early-Cancel (`$53=96`, 7f) with `po_missed = 0`.
  - Live Glass Joe (`M00`) Round-1 LOW guard (`pose 39` vs HIGH `pose 29`) and
    `code 21` extended hook/uppercut fist (`a1=26 -> pose 38`).
  - Live Von Kaiser (`M01`) Round-1 LOW guard (`pose 35`), `code 22` HIGH-guard
    transition (`pose 23`) + jab (`a1=14 -> pose 12`), and `code 23` whiffed
    extended uppercut (`a1=26 -> pose 32`) while Mac dodges left at peak lean.
  - Live Glass Joe knockdown referee count (`po_mac = 69`) verifying clean
    88-row reconstruction (`66` stored + `22` appended pose-33 tail).
  - Structural cartridge audit verifying all 14 fights (all 17/17 extended
    combat finishes including `M11` `a1=26, 62` and all 13/13 dual-guard
    fighters) and all 42 entrance movies, plus manual pixel-by-pixel
    inspection of the rendered
    [v8 visual contact sheet](build/triplet-60fps-v8/visual_shots/v8_visual_contact_sheet.png).
- **Real-cartridge `cuzebox` TAS replay & v7 combat accuracy**
  (`test_tas_v7_cartridge.py`, SLOW SD, one-time fight-entry RNG/clock seed,
  raw unfiltered `.bk2` controller inputs, zero mid-fight RAM injection):
  - **Glass Joe (`M00`, BizHawk NesHawk)**: **2,040 / 2,040 ticks 1:1 exact**
    (`first_diffs: {}`), KO on exact tick `898` through `FIGHT_OVER`, **0
    raster gaps**, **0 `po_missed`**.
  - **Von Kaiser (`M01`, BizHawk NesHawk)**: **1,631 / 1,631 ticks 1:1 exact**
    (`first_diffs: {}`), KD #1 on exact tick `404`, Star-KO #2 on exact tick
    `1,088`, **0 active-combat raster gaps** (`2` KD-fall gaps).
  - All 5 v7 combat mechanics verified live (14/14 R1 hearts + `HeartRecover`,
    Bald Bull 2 `$03CB = 9` KO immunity + 0-HP Star KO, Mac `Boost(0)`, Mac
    `$03C5` dodge clear + fragile KD + M10 KD #2 `$03CB = 1`).
- **v6 scene-flow & training accuracy** (`test_flow_v6_accuracy.py`, SLOW SD):
  all checks passed (`Training 22` & `23` locked `[4, 4, ...]`, `max_interval = 4`,
  `avg_interval = 4.0`, `0` SD reads, `1820`-cycle scanlines; corner `SELECT`
  recovery + 1× typing synced to 2A03 SFX → 3× portrait-loop speedup after
  opcode `65529`; `M06`/`M13` `HeartTable`; loss demotion & Tyson 1-loss Game
  Over; Dream Fight / Title Bout rainbow shimmer).
- **14-fighter active-combat stress** (`test_triplet_60fps_stress.py`,
  14,112 frames in SLOW SD): **0 raster gaps**
  (`max_delta = 1`), `total_po_missed = 18` (`M04: 2`, `M08: 5`, `M12: 6`,
  `M13: 5`; `0` missed on `M00..M03`, `M05..M07`, `M09..M11`; zero visible
  display gaps), `min_stack_free = 56 B`.
- **Complete campaign suites in both normal and SLOW SD**: all 14 Round 1
  entrances (`late: 0`, including `M12` `210` commits with 60 FPS rapid pec
  vibration), all 28 Round 2/3 returns (`pacing: [1, 1, 1]`,
  `violations: []`), all 14 full controller bouts (`17,912` updates, `0` gaps),
  and complete campaign routing (14 fights, training scenes 22 & 23, all result
  types, 12 ending scenes, title return).
- **Live V8 SFX, between-round bruises, tear-free biking skyline & hardware
  `WCOL` verification (`cuzebox-ex`)**:
  - Hardware `DIAGNOSTICS` + `SCANLINE_PROFILE`: **0 `spi_write_collision`
    (`WCOL`)** and exact **1820-cycle** scanlines across Title, Fight, Corner,
    Entrance Movie (down from `264,251` warnings to `0`), and Training `22`.
  - Biking skyline: **`0 / 60`** tear frames on Res `22` and **`0 / 48`** on
    Res `23`, `0` backwards jumps, exact monotonic `+1 px` every 8 frames.
  - Between-round bruises visually inspected on `M02` R2 (Mac 1 black eye +
    Piston Honda cheek bandaid), `M03` R3 (Mac 2 black eyes + Don Flamenco
    missing toupee), and `M00` R2 (clean unbruised).
  - Live combat SFX confirmed: V8 SPI table `12288..18471` bit-identical after
    full `M00` entrance movie, punch windup `$F0=6` (`NS = 2..30`), duck
    `$F0=23`, single clean enemy block `$F0=4` (`3` frames, `P1=20, NS=20`),
    and opponent punch hit `$F0=3` (`sweep_div = 7` bass sweep `408 -> 466 ->
    610 -> 798`, `0` Nyquist aliasing).
- **Live DPCM laugh & visual verification** (`M06` Bald Bull 1, `M08` Soda
  Popinski, `M11` Mr. Sandman, `M12` Super Macho Man R1 entrance): verified
  `dmc_seen = [2, 3, 4, 5, 6]`, `po_pcm_reload = 6`, `pcm_peak = 24`, **`0`
  non-1820 scanlines**, full `[58, 204]` victory laughs on `M08`/`M11`, and
  `48` commits (`dt = 2, 3`) during `M12`'s R1 rapid pec-vibration window.
- **Timing & regression gates**: all **1,182** linked Mac row blitters (`77`
  cycles exact, `0` reads, write guards verified), controller-only entrance
  music handoff on SLOW SD, and pre-render palette-window cycle bound
  (`15,108 / 16,380` cycles, `1,272` spare cycles).

The earlier December 9
[release validation report](build/triplet-campaign-recovery-music-feet/release-validation.json),
`v5` [60 FPS release summary](build/triplet-60fps-v5/release_summary.json),
`v6` [flow accuracy release summary](build/triplet-60fps-v6/release_summary.json),
and `v7` [TAS accuracy release summary](build/triplet-60fps-v7/release_summary.json)
remain archived alongside their build directories for historical reference.

Defense behavior is checked against executed original-ROM code: 110 host
cases spanning 8,730 updates, plus 11 controller-only cartridge traces matched
on every update for script state, input history, guard release, defense flags,
contact and health. The added six-update diagonal grace was removed. The
original binary's input qualification and direction priority are authoritative:
Down+side from neutral selects the lateral dodge; Down arriving first may
select guard. No new grace or timing rules are added.

Round-return tests use between-round core checkpoints. Campaign routing tests
inject win outcomes and advance result ages, then exercise the real result,
training, ending and title-return handlers. Targeted exhaustion and opponent
extension tests also inject core checkpoints. SPI RAM and ROM are loaded
by each cartridge. These checks do not claim controller-only campaign wins
or physical-console testing.

Rebuild in this workspace:

```sh
python3 tools/build_triplet_60fps.py \
  --out build/triplet-60fps-v8-repro
```

Rebuilding from source reproduces the exact `dist/128k/PUNCHOUT.UZE` cartridge
SHA-256 (`ea249bca942a8075a4c86b78474a84a97f34b0c91fe7f258707eb22e82420f7d`).
To run the v8 visual accuracy, real-cartridge TAS & combat accuracy,
scene-flow accuracy, and 14-fighter active-combat stress suites:

```sh
python3 tools/test_visual_v8_accuracy.py \
  --build build/triplet-60fps-v8-repro
python3 tools/test_tas_v7_cartridge.py \
  --base build/triplet-60fps-v8-repro
python3 tools/test_flow_v6_accuracy.py \
  --base build/triplet-60fps-v8-repro
python3 tools/test_triplet_60fps_stress.py \
  --base build/triplet-60fps-v8-repro \
  --out build/triplet-60fps-v8-repro/stress-slow \
  --slow
```
